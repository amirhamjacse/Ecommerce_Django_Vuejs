from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db.models import Count, Sum, Q
from rest_framework import status, viewsets
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import CartItem, Category, Order, Product
from .permissions import IsStaffOrRoleAdmin
from .serializers import (
	AddCartItemSerializer,
	CartItemSerializer,
	CategorySerializer,
	CheckoutSerializer,
	CouponValidateSerializer,
	CustomerListSerializer,
	DashboardOverviewSerializer,
	OrderDetailSerializer,
	OrderListSerializer,
	OrderStatusUpdateSerializer,
	ProductListSerializer,
	ProductWriteSerializer,
	UpdateCartItemSerializer,
)
from .services import (
	cart_items_count,
	cart_subtotal,
	create_order_from_cart,
	get_or_create_cart,
)

User = get_user_model()


class CategoryListAPIView(ListAPIView):
	permission_classes = [AllowAny]
	serializer_class = CategorySerializer

	def get_queryset(self):
		return Category.objects.filter(is_active=True).order_by("name")


class ProductListAPIView(ListAPIView):
	permission_classes = [AllowAny]
	serializer_class = ProductListSerializer

	def get_queryset(self):
		queryset = Product.objects.select_related("category").filter(is_active=True)

		search = self.request.query_params.get("search", "").strip()
		if search:
			queryset = queryset.filter(
				Q(name__icontains=search)
				| Q(description__icontains=search)
				| Q(category__name__icontains=search)
			)

		category = self.request.query_params.get("category", "").strip()
		if category:
			queryset = queryset.filter(
				Q(category__slug__iexact=category) | Q(category__name__iexact=category)
			)

		featured = self.request.query_params.get("featured", "").lower()
		if featured in {"1", "true", "yes"}:
			queryset = queryset.filter(is_featured=True)

		min_price = self.request.query_params.get("min_price")
		max_price = self.request.query_params.get("max_price")
		if min_price:
			queryset = queryset.filter(price__gte=min_price)
		if max_price:
			queryset = queryset.filter(price__lte=max_price)

		ordering = self.request.query_params.get("ordering", "-created_at")
		allowed = {"price", "-price", "name", "-name", "created_at", "-created_at"}
		if ordering in allowed:
			queryset = queryset.order_by(ordering)

		return queryset


class ProductDetailAPIView(RetrieveAPIView):
	permission_classes = [AllowAny]
	serializer_class = ProductListSerializer
	lookup_field = "slug"

	def get_queryset(self):
		return Product.objects.select_related("category").filter(is_active=True)


class RelatedProductsAPIView(ListAPIView):
	permission_classes = [AllowAny]
	serializer_class = ProductListSerializer

	def get_queryset(self):
		slug = self.kwargs["slug"]
		limit = int(self.request.query_params.get("limit", 8))
		product = Product.objects.select_related("category").filter(slug=slug, is_active=True).first()
		if not product:
			return Product.objects.none()
		return (
			Product.objects.select_related("category")
			.filter(is_active=True, category=product.category)
			.exclude(id=product.id)[: max(1, min(limit, 24))]
		)


class CartAPIView(APIView):
	permission_classes = [IsAuthenticated]

	def get(self, request):
		cart = get_or_create_cart(request.user)
		items = cart.items.select_related("product", "product__category")
		payload = {
			"items": CartItemSerializer(items, many=True).data,
			"subtotal": cart_subtotal(cart),
			"item_count": cart_items_count(cart),
		}
		return Response(payload, status=status.HTTP_200_OK)


class CartItemCreateAPIView(APIView):
	permission_classes = [IsAuthenticated]

	def post(self, request):
		serializer = AddCartItemSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		cart = get_or_create_cart(request.user)
		product = serializer.validated_data["product"]
		quantity = serializer.validated_data["quantity"]

		cart_item, created = CartItem.objects.get_or_create(
			cart=cart,
			product=product,
			defaults={"quantity": quantity},
		)
		if not created:
			next_qty = cart_item.quantity + quantity
			if next_qty > product.stock:
				return Response(
					{"detail": "Requested quantity exceeds stock."},
					status=status.HTTP_400_BAD_REQUEST,
				)
			cart_item.quantity = next_qty
			cart_item.save(update_fields=["quantity", "updated_at"])

		return Response(CartItemSerializer(cart_item).data, status=status.HTTP_201_CREATED)


class CartItemUpdateDeleteAPIView(APIView):
	permission_classes = [IsAuthenticated]

	def patch(self, request, item_id):
		cart = get_or_create_cart(request.user)
		cart_item = cart.items.select_related("product", "product__category").filter(id=item_id).first()
		if not cart_item:
			return Response({"detail": "Cart item not found."}, status=status.HTTP_404_NOT_FOUND)

		serializer = UpdateCartItemSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		quantity = serializer.validated_data["quantity"]
		if quantity > cart_item.product.stock:
			return Response({"detail": "Requested quantity exceeds stock."}, status=status.HTTP_400_BAD_REQUEST)

		cart_item.quantity = quantity
		cart_item.save(update_fields=["quantity", "updated_at"])
		return Response(CartItemSerializer(cart_item).data, status=status.HTTP_200_OK)

	def delete(self, request, item_id):
		cart = get_or_create_cart(request.user)
		deleted, _ = cart.items.filter(id=item_id).delete()
		if not deleted:
			return Response({"detail": "Cart item not found."}, status=status.HTTP_404_NOT_FOUND)
		return Response(status=status.HTTP_204_NO_CONTENT)


class CartClearAPIView(APIView):
	permission_classes = [IsAuthenticated]

	def post(self, request):
		cart = get_or_create_cart(request.user)
		cart.items.all().delete()
		return Response({"message": "Cart cleared."}, status=status.HTTP_200_OK)


class CouponValidateAPIView(APIView):
	permission_classes = [IsAuthenticated]

	def post(self, request):
		serializer = CouponValidateSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		coupon = serializer.validated_data["coupon"]
		discount = serializer.validated_data["discount"]
		subtotal = serializer.validated_data["subtotal"]
		total = max(Decimal("0.00"), subtotal - discount)
		return Response(
			{
				"code": coupon.code,
				"discount": discount,
				"discount_type": coupon.discount_type,
				"total_after_discount": total,
			},
			status=status.HTTP_200_OK,
		)


class CheckoutAPIView(APIView):
	permission_classes = [IsAuthenticated]

	def post(self, request):
		serializer = CheckoutSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		order = create_order_from_cart(user=request.user, validated_data=serializer.validated_data)
		return Response(
			{
				"message": "Order placed successfully.",
				"order": OrderDetailSerializer(order).data,
			},
			status=status.HTTP_201_CREATED,
		)


class UserOrderListAPIView(ListAPIView):
	permission_classes = [IsAuthenticated]
	serializer_class = OrderListSerializer

	def get_queryset(self):
		queryset = Order.objects.filter(user=self.request.user)
		status_filter = self.request.query_params.get("status", "").strip()
		if status_filter:
			queryset = queryset.filter(status=status_filter)
		return queryset


class UserOrderDetailAPIView(RetrieveAPIView):
	permission_classes = [IsAuthenticated]
	serializer_class = OrderDetailSerializer
	lookup_field = "order_number"

	def get_queryset(self):
		return Order.objects.filter(user=self.request.user).prefetch_related("items")


class AdminDashboardOverviewAPIView(APIView):
	permission_classes = [IsAuthenticated, IsStaffOrRoleAdmin]

	def get(self, request):
		total_orders = Order.objects.count()
		total_revenue = Order.objects.aggregate(sum=Sum("total_amount"))["sum"] or Decimal("0.00")
		pending_orders = Order.objects.filter(
			status__in=[Order.STATUS_PENDING, Order.STATUS_PROCESSING]
		).count()
		low_stock_products = Product.objects.filter(stock__lte=10, is_active=True).count()
		total_products = Product.objects.filter(is_active=True).count()
		total_customers = User.objects.filter(is_active=True).count()

		serializer = DashboardOverviewSerializer(
			{
				"total_orders": total_orders,
				"total_revenue": total_revenue,
				"pending_orders": pending_orders,
				"low_stock_products": low_stock_products,
				"total_products": total_products,
				"total_customers": total_customers,
			}
		)
		return Response(serializer.data, status=status.HTTP_200_OK)


class AdminOrderListAPIView(ListAPIView):
	permission_classes = [IsAuthenticated, IsStaffOrRoleAdmin]
	serializer_class = OrderListSerializer
	queryset = Order.objects.all()


class AdminOrderStatusUpdateAPIView(APIView):
	permission_classes = [IsAuthenticated, IsStaffOrRoleAdmin]

	def patch(self, request, order_number):
		order = Order.objects.filter(order_number=order_number).first()
		if not order:
			return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
		serializer = OrderStatusUpdateSerializer(order, data=request.data, partial=True)
		serializer.is_valid(raise_exception=True)
		serializer.save()
		return Response(OrderDetailSerializer(order).data, status=status.HTTP_200_OK)


class AdminProductViewSet(viewsets.ModelViewSet):
	permission_classes = [IsAuthenticated, IsStaffOrRoleAdmin]
	queryset = Product.objects.select_related("category").all()

	def get_serializer_class(self):
		if self.action in {"list", "retrieve"}:
			return ProductListSerializer
		return ProductWriteSerializer


class AdminCustomerListAPIView(ListAPIView):
	permission_classes = [IsAuthenticated, IsStaffOrRoleAdmin]
	serializer_class = CustomerListSerializer

	def get_queryset(self):
		return User.objects.annotate(
			total_orders=Count("orders", distinct=True),
			total_spend=Sum("orders__total_amount"),
		).order_by("-date_joined")
