from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class TimeStampedModel(models.Model):
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		abstract = True


class Category(TimeStampedModel):
	name = models.CharField(max_length=120, unique=True)
	slug = models.SlugField(max_length=140, unique=True, blank=True)
	is_active = models.BooleanField(default=True)

	class Meta:
		ordering = ["name"]

	def save(self, *args, **kwargs):
		if not self.slug:
			self.slug = slugify(self.name)
		super().save(*args, **kwargs)

	def __str__(self):
		return self.name


class Product(TimeStampedModel):
	name = models.CharField(max_length=180)
	slug = models.SlugField(max_length=200, unique=True, blank=True)
	category = models.ForeignKey(
		Category,
		on_delete=models.PROTECT,
		related_name="products",
	)
	description = models.TextField(blank=True)
	price = models.DecimalField(
		max_digits=10,
		decimal_places=2,
		validators=[MinValueValidator(Decimal("0.01"))],
	)
	compare_at_price = models.DecimalField(
		max_digits=10,
		decimal_places=2,
		null=True,
		blank=True,
		validators=[MinValueValidator(Decimal("0.01"))],
	)
	stock = models.PositiveIntegerField(default=0)
	image_url = models.URLField(blank=True)
	is_active = models.BooleanField(default=True)
	is_featured = models.BooleanField(default=False)

	class Meta:
		ordering = ["-created_at"]

	def save(self, *args, **kwargs):
		if not self.slug:
			self.slug = slugify(self.name)
		super().save(*args, **kwargs)

	def __str__(self):
		return self.name


class Coupon(TimeStampedModel):
	TYPE_PERCENT = "percent"
	TYPE_FLAT = "flat"
	TYPE_CHOICES = (
		(TYPE_PERCENT, "Percent"),
		(TYPE_FLAT, "Flat"),
	)

	code = models.CharField(max_length=40, unique=True)
	discount_type = models.CharField(max_length=12, choices=TYPE_CHOICES)
	value = models.DecimalField(
		max_digits=10,
		decimal_places=2,
		validators=[MinValueValidator(Decimal("0.01"))],
	)
	min_order_amount = models.DecimalField(
		max_digits=10,
		decimal_places=2,
		default=Decimal("0.00"),
		validators=[MinValueValidator(Decimal("0.00"))],
	)
	max_discount_amount = models.DecimalField(
		max_digits=10,
		decimal_places=2,
		null=True,
		blank=True,
		validators=[MinValueValidator(Decimal("0.01"))],
	)
	usage_limit = models.PositiveIntegerField(null=True, blank=True)
	used_count = models.PositiveIntegerField(default=0)
	starts_at = models.DateTimeField(default=timezone.now)
	ends_at = models.DateTimeField(null=True, blank=True)
	is_active = models.BooleanField(default=True)

	class Meta:
		ordering = ["-created_at"]

	def __str__(self):
		return self.code

	def is_valid_now(self):
		now = timezone.now()
		if not self.is_active:
			return False
		if self.starts_at and now < self.starts_at:
			return False
		if self.ends_at and now > self.ends_at:
			return False
		if self.usage_limit is not None and self.used_count >= self.usage_limit:
			return False
		return True


class Cart(TimeStampedModel):
	user = models.OneToOneField(
		settings.AUTH_USER_MODEL,
		on_delete=models.CASCADE,
		related_name="cart",
	)

	def __str__(self):
		return f"Cart<{self.user_id}>"


class CartItem(TimeStampedModel):
	cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
	product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="cart_items")
	quantity = models.PositiveIntegerField(
		default=1,
		validators=[MinValueValidator(1), MaxValueValidator(1000)],
	)

	class Meta:
		unique_together = ("cart", "product")
		ordering = ["-created_at"]

	def __str__(self):
		return f"{self.product.name} x {self.quantity}"


class Order(TimeStampedModel):
	STATUS_PENDING = "pending"
	STATUS_PROCESSING = "processing"
	STATUS_SHIPPED = "shipped"
	STATUS_DELIVERED = "delivered"
	STATUS_CANCELLED = "cancelled"
	STATUS_CHOICES = (
		(STATUS_PENDING, "Pending"),
		(STATUS_PROCESSING, "Processing"),
		(STATUS_SHIPPED, "Shipped"),
		(STATUS_DELIVERED, "Delivered"),
		(STATUS_CANCELLED, "Cancelled"),
	)

	PAYMENT_CASH = "cash"
	PAYMENT_CARD = "card"
	PAYMENT_MOBILE = "mobile-banking"
	PAYMENT_CHOICES = (
		(PAYMENT_CASH, "Cash"),
		(PAYMENT_CARD, "Card"),
		(PAYMENT_MOBILE, "Mobile Banking"),
	)

	order_number = models.CharField(max_length=24, unique=True)
	user = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		on_delete=models.PROTECT,
		related_name="orders",
	)
	status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
	payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default=PAYMENT_CASH)

	shipping_name = models.CharField(max_length=120)
	shipping_email = models.EmailField()
	shipping_phone = models.CharField(max_length=40)
	shipping_address = models.TextField()
	notes = models.TextField(blank=True)

	coupon = models.ForeignKey(Coupon, null=True, blank=True, on_delete=models.SET_NULL)
	subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
	shipping_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
	discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
	total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))

	class Meta:
		ordering = ["-created_at"]

	def __str__(self):
		return self.order_number


class OrderItem(TimeStampedModel):
	order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
	product = models.ForeignKey(
		Product,
		null=True,
		blank=True,
		on_delete=models.SET_NULL,
		related_name="order_items",
	)
	product_name = models.CharField(max_length=180)
	product_image_url = models.URLField(blank=True)
	unit_price = models.DecimalField(max_digits=10, decimal_places=2)
	quantity = models.PositiveIntegerField(default=1)
	line_total = models.DecimalField(max_digits=10, decimal_places=2)

	class Meta:
		ordering = ["id"]

	def __str__(self):
		return f"{self.product_name} x {self.quantity}"
