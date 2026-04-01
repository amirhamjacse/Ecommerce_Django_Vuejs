from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    AdminCustomerListAPIView,
    AdminDashboardOverviewAPIView,
    AdminOrderListAPIView,
    AdminOrderStatusUpdateAPIView,
    AdminProductViewSet,
    CartAPIView,
    CartClearAPIView,
    CartItemCreateAPIView,
    CartItemUpdateDeleteAPIView,
    CategoryListAPIView,
    CheckoutAPIView,
    CouponValidateAPIView,
    ProductDetailAPIView,
    ProductListAPIView,
    RelatedProductsAPIView,
    UserOrderDetailAPIView,
    UserOrderListAPIView,
)

router = DefaultRouter()
router.register("admin/products", AdminProductViewSet, basename="admin-products")

urlpatterns = [
    path("categories/", CategoryListAPIView.as_view(), name="categories-list"),
    path("products/", ProductListAPIView.as_view(), name="products-list"),
    path("products/<slug:slug>/", ProductDetailAPIView.as_view(), name="product-detail"),
    path("products/<slug:slug>/related/", RelatedProductsAPIView.as_view(), name="related-products"),
    path("cart/", CartAPIView.as_view(), name="cart"),
    path("cart/items/", CartItemCreateAPIView.as_view(), name="cart-item-create"),
    path("cart/items/<int:item_id>/", CartItemUpdateDeleteAPIView.as_view(), name="cart-item-update-delete"),
    path("cart/clear/", CartClearAPIView.as_view(), name="cart-clear"),
    path("coupons/validate/", CouponValidateAPIView.as_view(), name="coupon-validate"),
    path("orders/checkout/", CheckoutAPIView.as_view(), name="orders-checkout"),
    path("orders/", UserOrderListAPIView.as_view(), name="orders-list"),
    path("orders/<str:order_number>/", UserOrderDetailAPIView.as_view(), name="orders-detail"),
    path("admin/dashboard/overview/", AdminDashboardOverviewAPIView.as_view(), name="admin-overview"),
    path("admin/orders/", AdminOrderListAPIView.as_view(), name="admin-orders"),
    path("admin/orders/<str:order_number>/status/", AdminOrderStatusUpdateAPIView.as_view(), name="admin-order-status"),
    path("admin/customers/", AdminCustomerListAPIView.as_view(), name="admin-customers"),
    path("", include(router.urls)),
]
