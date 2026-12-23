"""
Módulo de productos y servicios (Fase 3 / Sección 8 de la especificación).
Catálogo base de inventario, compras y ventas.
"""
import uuid
from decimal import Decimal
from django.db import models
from django.core.validators import MinValueValidator
from apps.core.models import TimeStampedModel, SoftDeleteModel, CompanyScopedModel


class Category(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Categoría jerárquica de productos (ej. Automotriz → Aceites → Lubricantes)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        verbose_name="Categoría padre",
    )
    code = models.CharField(max_length=30, blank=True, verbose_name="Código")
    name = models.CharField(max_length=150, verbose_name="Nombre")
    description = models.TextField(blank=True, verbose_name="Descripción")
    image = models.ImageField(upload_to="catalog/categories/", null=True, blank=True)
    sort_order = models.PositiveIntegerField(default=0, verbose_name="Orden")

    class Meta:
        verbose_name = "Categoría"
        verbose_name_plural = "Categorías"
        ordering = ["sort_order", "name"]
        unique_together = [("company", "code")]
        indexes = [models.Index(fields=["company", "is_active"])]

    def __str__(self):
        return self.name


class Brand(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Marca comercial."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150, verbose_name="Nombre")
    description = models.TextField(blank=True, verbose_name="Descripción")

    class Meta:
        verbose_name = "Marca"
        verbose_name_plural = "Marcas"
        ordering = ["name"]
        unique_together = [("company", "name")]

    def __str__(self):
        return self.name


class UnitOfMeasure(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """
    Unidad de medida (unidad, caja, litro, kg, etc.).
    Spec 8.4.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=20, verbose_name="Código")
    name = models.CharField(max_length=80, verbose_name="Nombre")
    symbol = models.CharField(max_length=20, blank=True, verbose_name="Símbolo")
    is_base = models.BooleanField(
        default=False,
        verbose_name="Unidad base del sistema",
        help_text="Unidad de referencia para conversiones en la empresa.",
    )

    class Meta:
        verbose_name = "Unidad de medida"
        verbose_name_plural = "Unidades de medida"
        ordering = ["name"]
        unique_together = [("company", "code")]

    def __str__(self):
        return f"{self.name} ({self.code})"


class UnitConversion(TimeStampedModel, CompanyScopedModel):
    """
    Conversión entre unidades (ej. 1 caja = 12 unidades).
    Spec 8.4.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    from_unit = models.ForeignKey(
        UnitOfMeasure,
        on_delete=models.PROTECT,
        related_name="conversions_from",
        verbose_name="Unidad origen",
    )
    to_unit = models.ForeignKey(
        UnitOfMeasure,
        on_delete=models.PROTECT,
        related_name="conversions_to",
        verbose_name="Unidad destino",
    )
    factor = models.DecimalField(
        max_digits=18,
        decimal_places=6,
        validators=[MinValueValidator(Decimal("0.000001"))],
        verbose_name="Factor",
        help_text="1 unidad origen = factor unidades destino",
    )

    class Meta:
        verbose_name = "Conversión de unidad"
        verbose_name_plural = "Conversiones de unidad"
        unique_together = [("company", "from_unit", "to_unit")]

    def __str__(self):
        return f"1 {self.from_unit.code} = {self.factor} {self.to_unit.code}"


class Product(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """
    Producto o servicio del catálogo.
    Spec 8.1 y 8.5.
    """

    TYPE_PHYSICAL = "physical"
    TYPE_SERVICE = "service"
    TYPE_COMBO = "combo"
    TYPE_RECIPE = "recipe"
    TYPE_MANUFACTURED = "manufactured"
    TYPE_NON_INVENTORIABLE = "non_inventoriable"
    TYPE_CHOICES = [
        (TYPE_PHYSICAL, "Producto físico"),
        (TYPE_SERVICE, "Servicio"),
        (TYPE_COMBO, "Combo"),
        (TYPE_RECIPE, "Receta"),
        (TYPE_MANUFACTURED, "Fabricado"),
        (TYPE_NON_INVENTORIABLE, "No inventariable"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sku = models.CharField(max_length=60, verbose_name="SKU")
    barcode = models.CharField(max_length=60, blank=True, verbose_name="Código de barras")
    name = models.CharField(max_length=255, verbose_name="Nombre")
    description = models.TextField(blank=True, verbose_name="Descripción")
    product_type = models.CharField(
        max_length=30, choices=TYPE_CHOICES, default=TYPE_PHYSICAL, verbose_name="Tipo"
    )

    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
        verbose_name="Categoría",
    )
    brand = models.ForeignKey(
        Brand,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
        verbose_name="Marca",
    )
    model_name = models.CharField(max_length=150, blank=True, verbose_name="Modelo")
    unit = models.ForeignKey(
        UnitOfMeasure,
        on_delete=models.PROTECT,
        related_name="products",
        verbose_name="Unidad de medida",
    )

    # Costos y precios de referencia (Decimal obligatorio – RB-007 / no float)
    cost = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Costo de adquisición",
    )
    sale_price = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Precio de venta",
    )
    tax_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("16"),
        verbose_name="Alícuota IVA (%)",
    )

    # Control de stock (spec 8.1)
    track_inventory = models.BooleanField(
        default=True,
        verbose_name="Controla inventario",
        help_text="False para servicios y no inventariables.",
    )
    min_stock = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Stock mínimo",
    )
    max_stock = models.DecimalField(
        max_digits=18, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Stock máximo",
    )
    safety_stock = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Stock de seguridad",
    )

    track_lots = models.BooleanField(default=False, verbose_name="Control por lotes")
    track_serials = models.BooleanField(default=False, verbose_name="Control por serie")
    track_expiry = models.BooleanField(default=False, verbose_name="Control de vencimiento")

    image = models.ImageField(upload_to="catalog/products/", null=True, blank=True)
    notes = models.TextField(blank=True, verbose_name="Observaciones")

    class Meta:
        verbose_name = "Producto"
        verbose_name_plural = "Productos"
        ordering = ["name"]
        unique_together = [("company", "sku")]
        indexes = [
            models.Index(fields=["company", "is_active"]),
            models.Index(fields=["company", "sku"]),
            models.Index(fields=["company", "barcode"]),
        ]

    def __str__(self):
        return f"{self.sku} – {self.name}"

    @property
    def is_inventoriable(self):
        return self.track_inventory and self.product_type in (
            self.TYPE_PHYSICAL,
            self.TYPE_COMBO,
            self.TYPE_RECIPE,
            self.TYPE_MANUFACTURED,
        )


class ProductVariant(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """
    Variante de producto (talla, color, capacidad, etc.).
    Spec 8.2 – cada combinación tiene SKU, barcode y existencia propias.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="variants", verbose_name="Producto"
    )
    sku = models.CharField(max_length=60, verbose_name="SKU variante")
    barcode = models.CharField(max_length=60, blank=True, verbose_name="Código de barras")
    name = models.CharField(max_length=150, verbose_name="Nombre de variante")
    attributes = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Atributos",
        help_text='Ej: {"talla": "M", "color": "negro"}',
    )
    cost = models.DecimalField(
        max_digits=18, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Costo (override)",
    )
    sale_price = models.DecimalField(
        max_digits=18, decimal_places=6, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Precio venta (override)",
    )
    image = models.ImageField(upload_to="catalog/variants/", null=True, blank=True)

    class Meta:
        verbose_name = "Variante de producto"
        verbose_name_plural = "Variantes de producto"
        ordering = ["product", "name"]
        unique_together = [("company", "sku"), ("product", "sku")]
        indexes = [models.Index(fields=["company", "sku"])]

    def __str__(self):
        return f"{self.sku} – {self.name}"

    def effective_cost(self):
        return self.cost if self.cost is not None else self.product.cost

    def effective_sale_price(self):
        return self.sale_price if self.sale_price is not None else self.product.sale_price


class ProductBarcode(TimeStampedModel, CompanyScopedModel):
    """Códigos de barras adicionales de un producto o variante."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="barcodes", verbose_name="Producto"
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="barcodes",
        verbose_name="Variante",
    )
    barcode = models.CharField(max_length=60, verbose_name="Código de barras")
    is_primary = models.BooleanField(default=False, verbose_name="Principal")

    class Meta:
        verbose_name = "Código de barras"
        verbose_name_plural = "Códigos de barras"
        unique_together = [("company", "barcode")]

    def __str__(self):
        return self.barcode


class ProductImage(TimeStampedModel, CompanyScopedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="images", verbose_name="Producto"
    )
    image = models.ImageField(upload_to="catalog/products/gallery/")
    alt_text = models.CharField(max_length=255, blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Imagen de producto"
        verbose_name_plural = "Imágenes de producto"
        ordering = ["sort_order"]


class SalesChannel(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Canal de venta (POS, web, mayorista, etc.). Spec 11.2."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30, verbose_name="Código")
    name = models.CharField(max_length=100, verbose_name="Nombre")
    description = models.TextField(blank=True)

    class Meta:
        verbose_name = "Canal de venta"
        verbose_name_plural = "Canales de venta"
        unique_together = [("company", "code")]
        ordering = ["name"]

    def __str__(self):
        return self.name


class PriceList(TimeStampedModel, SoftDeleteModel, CompanyScopedModel):
    """Lista de precios."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=30, verbose_name="Código")
    name = models.CharField(max_length=100, verbose_name="Nombre")
    currency = models.CharField(max_length=3, default="VES", verbose_name="Moneda")
    is_default = models.BooleanField(default=False, verbose_name="Lista por defecto")
    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "Lista de precios"
        verbose_name_plural = "Listas de precios"
        unique_together = [("company", "code")]
        ordering = ["name"]

    def __str__(self):
        return self.name


class ProductPrice(TimeStampedModel, CompanyScopedModel):
    """Precio de producto/variante por lista y/o canal."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="prices", verbose_name="Producto"
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="prices",
        verbose_name="Variante",
    )
    price_list = models.ForeignKey(
        PriceList,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="prices",
        verbose_name="Lista de precios",
    )
    channel = models.ForeignKey(
        SalesChannel,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="prices",
        verbose_name="Canal",
    )
    price = models.DecimalField(
        max_digits=18, decimal_places=6,
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Precio",
    )
    min_quantity = models.DecimalField(
        max_digits=18, decimal_places=6, default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="Cantidad mínima",
    )

    class Meta:
        verbose_name = "Precio de producto"
        verbose_name_plural = "Precios de producto"
        indexes = [models.Index(fields=["company", "product"])]

    def __str__(self):
        return f"{self.product.sku} = {self.price}"
