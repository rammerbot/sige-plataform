from rest_framework import serializers
from .models import Customer, CustomerContact, CustomerTag, CustomerInteraction


class CustomerContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerContact
        fields = ("id", "name", "role", "phone", "email", "is_primary")


class CustomerSerializer(serializers.ModelSerializer):
    contacts = CustomerContactSerializer(many=True, required=False)
    display_name = serializers.CharField(read_only=True)

    class Meta:
        model = Customer
        fields = (
            "id", "code", "person_type", "tax_id", "full_name", "legal_name", "trade_name",
            "display_name", "phone", "email", "address", "city", "state", "municipality",
            "classification", "payment_terms", "credit_limit", "credit_days", "credit_blocked",
            "currency", "notes", "registered_at", "is_active", "contacts",
            "company", "tenant", "created_at",
        )
        read_only_fields = ("id", "tenant", "company", "registered_at", "created_at")
        extra_kwargs = {
            "code": {"required": False, "allow_blank": True},
            "person_type": {"required": False},
        }

    def create(self, validated_data):
        contacts = validated_data.pop("contacts", [])
        customer = Customer.objects.create(**validated_data)
        for c in contacts:
            CustomerContact.objects.create(
                customer=customer, company=customer.company, tenant=customer.tenant, **c
            )
        return customer


class CustomerTagSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerTag
        fields = ("id", "name", "color", "company")
        read_only_fields = ("id", "company")


class CustomerInteractionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerInteraction
        fields = (
            "id", "customer", "interaction_type", "subject", "body",
            "due_at", "completed", "created_at",
        )
        read_only_fields = ("id", "created_at")
