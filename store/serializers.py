from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db.models import Sum
from rest_framework import serializers
from .models import CartItem, Category, Order, OrderItem, Product
from .services import compute_discount, get_valid_coupon_or_error

User = get_user_model()


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug"]


class ProductListSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "category",
            "description",
            "price",
            "compare_at_price",
            "stock",
            "image_url",
            "is_featured",
            "created_at",
        ]


class ProductWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "category",
            "description",
            "price",
            "compare_at_price",
            "stock",
            "image_url",
            "is_active",
            "is_featured",
        ]


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductListSerializer(read_only=True)
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = ["id", "product", "quantity", "line_total", "created_at", "updated_at"]

    def get_line_total(self, obj):
        return obj.product.price * obj.quantity


class AddCartItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, max_value=1000, default=1)

    def validate(self, attrs):
        try:
            product = Product.objects.get(pk=attrs["product_id"], is_active=True)
        except Product.DoesNotExist as exc:
            raise serializers.ValidationError({"product_id": "Product not found."}) from exc

        if attrs["quantity"] > product.stock:
            raise serializers.ValidationError({"quantity": "Not enough stock."})

        attrs["product"] = product
        return attrs


class UpdateCartItemSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, max_value=1000)


class CartSerializer(serializers.Serializer):
    items = CartItemSerializer(many=True)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2)
    item_count = serializers.IntegerField()


class CouponValidateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=40)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.00"))

    def validate(self, attrs):
        coupon = get_valid_coupon_or_error(attrs["code"])
        discount = compute_discount(coupon, attrs["subtotal"])
        attrs["coupon"] = coupon
        attrs["discount"] = discount
        return attrs


class CheckoutSerializer(serializers.Serializer):
    shipping_name = serializers.CharField(max_length=120)
    shipping_email = serializers.EmailField()
    shipping_phone = serializers.CharField(max_length=40)
    shipping_address = serializers.CharField()
    notes = serializers.CharField(required=False, allow_blank=True)
    coupon_code = serializers.CharField(required=False, allow_blank=True, max_length=40)
    payment_method = serializers.ChoiceField(choices=["cash", "card", "mobile-banking"], default="cash")


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = [
            "id",
            "product",
            "product_name",
            "product_image_url",
            "unit_price",
            "quantity",
            "line_total",
        ]


class OrderListSerializer(serializers.ModelSerializer):
    items_count = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "status",
            "payment_method",
            "subtotal",
            "shipping_fee",
            "discount_amount",
            "total_amount",
            "created_at",
            "items_count",
        ]

    def get_items_count(self, obj):
        return obj.items.aggregate(total=Sum("quantity"))["total"] or 0


class OrderDetailSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "status",
            "payment_method",
            "shipping_name",
            "shipping_email",
            "shipping_phone",
            "shipping_address",
            "notes",
            "subtotal",
            "shipping_fee",
            "discount_amount",
            "total_amount",
            "created_at",
            "items",
        ]


class OrderStatusUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ["status"]


class CustomerListSerializer(serializers.ModelSerializer):
    total_orders = serializers.IntegerField(read_only=True)
    total_spend = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "username", "date_joined", "total_orders", "total_spend"]


class DashboardOverviewSerializer(serializers.Serializer):
    total_orders = serializers.IntegerField()
    total_revenue = serializers.DecimalField(max_digits=12, decimal_places=2)
    pending_orders = serializers.IntegerField()
    low_stock_products = serializers.IntegerField()
    total_products = serializers.IntegerField()
    total_customers = serializers.IntegerField()
