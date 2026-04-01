from decimal import Decimal
from uuid import uuid4
from django.db import transaction
from django.db.models import F, Sum
from rest_framework import serializers
from .models import Cart, CartItem, Coupon, Order, OrderItem, Product

SHIPPING_FEE = Decimal("80.00")


def get_or_create_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def cart_subtotal(cart):
    aggregate = cart.items.aggregate(
        subtotal=Sum(F("quantity") * F("product__price"))
    )
    return aggregate["subtotal"] or Decimal("0.00")


def cart_items_count(cart):
    aggregate = cart.items.aggregate(total=Sum("quantity"))
    return aggregate["total"] or 0


def get_valid_coupon_or_error(code):
    if not code:
        return None

    normalized = code.strip().upper()
    try:
        coupon = Coupon.objects.get(code=normalized)
    except Coupon.DoesNotExist as exc:
        raise serializers.ValidationError({"coupon_code": "Invalid coupon code."}) from exc

    if not coupon.is_valid_now():
        raise serializers.ValidationError({"coupon_code": "Coupon is expired or inactive."})

    return coupon


def compute_discount(coupon, subtotal):
    if not coupon:
        return Decimal("0.00")

    if subtotal < coupon.min_order_amount:
        raise serializers.ValidationError(
            {
                "coupon_code": (
                    f"Minimum order amount is {coupon.min_order_amount}."
                )
            }
        )

    if coupon.discount_type == Coupon.TYPE_PERCENT:
        discount = (subtotal * coupon.value) / Decimal("100")
    else:
        discount = coupon.value

    if coupon.max_discount_amount:
        discount = min(discount, coupon.max_discount_amount)

    return min(discount, subtotal)


def create_order_from_cart(*, user, validated_data):
    cart = get_or_create_cart(user)
    items = list(
        cart.items.select_related("product", "product__category").order_by("id")
    )
    if not items:
        raise serializers.ValidationError({"cart": "Cart is empty."})

    for item in items:
        if not item.product.is_active:
            raise serializers.ValidationError(
                {"cart": f"Product '{item.product.name}' is not available."}
            )
        if item.quantity > item.product.stock:
            raise serializers.ValidationError(
                {"cart": f"Insufficient stock for '{item.product.name}'."}
            )

    subtotal = sum((item.product.price * item.quantity for item in items), Decimal("0.00"))
    shipping_fee = SHIPPING_FEE
    coupon = get_valid_coupon_or_error(validated_data.get("coupon_code"))
    discount_amount = compute_discount(coupon, subtotal)
    total_amount = max(Decimal("0.00"), subtotal + shipping_fee - discount_amount)

    order_number = f"ORD-{uuid4().hex[:10].upper()}"

    with transaction.atomic():
        order = Order.objects.create(
            order_number=order_number,
            user=user,
            payment_method=validated_data["payment_method"],
            shipping_name=validated_data["shipping_name"],
            shipping_email=validated_data["shipping_email"],
            shipping_phone=validated_data["shipping_phone"],
            shipping_address=validated_data["shipping_address"],
            notes=validated_data.get("notes", ""),
            coupon=coupon,
            subtotal=subtotal,
            shipping_fee=shipping_fee,
            discount_amount=discount_amount,
            total_amount=total_amount,
        )

        order_items = []
        for item in items:
            order_items.append(
                OrderItem(
                    order=order,
                    product=item.product,
                    product_name=item.product.name,
                    product_image_url=item.product.image_url,
                    unit_price=item.product.price,
                    quantity=item.quantity,
                    line_total=item.product.price * item.quantity,
                )
            )

        OrderItem.objects.bulk_create(order_items)

        for item in items:
            Product.objects.filter(pk=item.product_id).update(stock=F("stock") - item.quantity)

        if coupon:
            Coupon.objects.filter(pk=coupon.pk).update(used_count=F("used_count") + 1)

        CartItem.objects.filter(cart=cart).delete()

    return order
