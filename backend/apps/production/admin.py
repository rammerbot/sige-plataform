from django.contrib import admin
from .models import BillOfMaterials, BOMLine, ProductionOrder, DiningArea, DiningTable, TableOrder

admin.site.register(BillOfMaterials)
admin.site.register(BOMLine)
admin.site.register(ProductionOrder)
admin.site.register(DiningArea)
admin.site.register(DiningTable)
admin.site.register(TableOrder)
