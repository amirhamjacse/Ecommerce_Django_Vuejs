from django.contrib import admin
from .models import Category, Product, Coupon, Cart, CartItem, Order, OrderItem


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
	list_display = ("name", "slug", "is_active", "created_at")
	list_filter = ("is_active",)
	search_fields = ("name", "slug")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
	list_display = (
		"name",
		"category",
		"price",
		"stock",
		"is_active",
		"is_featured",
		"created_at",
	)
	list_filter = ("is_active", "is_featured", "category")
	search_fields = ("name", "slug", "category__name")
	autocomplete_fields = ("category",)


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
	list_display = (
		"code",
		"discount_type",
		"value",
		"is_active",
		"starts_at",
		"ends_at",
		"used_count",
	)
	list_filter = ("discount_type", "is_active")
	search_fields = ("code",)


class CartItemInline(admin.TabularInline):
	model = CartItem
	extra = 0


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
	list_display = ("id", "user", "updated_at")
	search_fields = ("user__email", "user__username")
	inlines = [CartItemInline]


class OrderItemInline(admin.TabularInline):
	model = OrderItem
	extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
	list_display = (
		"order_number",
		"user",
		"status",
		"payment_method",
		"total_amount",
		"created_at",
	)
	list_filter = ("status", "payment_method")
	search_fields = ("order_number", "user__email", "shipping_name")
	inlines = [OrderItemInline]
