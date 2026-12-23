from rest_framework import serializers
from .models import Currency, ExchangeRate

class CurrencySerializer(serializers.ModelSerializer):
    class Meta:
        model = Currency
        fields = ("id", "code", "name", "symbol", "decimal_places", "is_active")

class ExchangeRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExchangeRate
        fields = (
            "id", "base_currency", "quote_currency", "rate", "effective_date",
            "fetched_at", "source", "notes", "company", "created_at",
        )
        read_only_fields = ("id", "company", "created_at")
