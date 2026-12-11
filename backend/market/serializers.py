from django.contrib.auth import get_user_model, password_validation
from rest_framework import serializers

from .models import Category, Item, Offer

User = get_user_model()


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name"]


class ItemSerializer(serializers.ModelSerializer):
    owner = serializers.CharField(source="owner.username", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Item
        fields = [
            "id",
            "owner",
            "title",
            "description",
            "photo",
            "category",
            "category_name",
            "status",
            "status_display",
            "created_at",
        ]
        # статус меняется только бизнес-логикой обмена, не напрямую через API
        read_only_fields = ["status", "created_at"]

    def validate_title(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError(
                "Название должно содержать минимум 3 символа."
            )
        return value


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["id", "username", "email", "password"]

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class OfferSerializer(serializers.ModelSerializer):
    from_item_title = serializers.CharField(source="from_item.title", read_only=True)
    to_item_title = serializers.CharField(source="to_item.title", read_only=True)
    from_owner = serializers.CharField(source="from_item.owner.username", read_only=True)
    to_owner = serializers.CharField(source="to_item.owner.username", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Offer
        fields = [
            "id",
            "from_item",
            "from_item_title",
            "from_owner",
            "to_item",
            "to_item_title",
            "to_owner",
            "status",
            "status_display",
            "created_at",
            "resolved_at",
        ]
        read_only_fields = ["status", "created_at", "resolved_at"]

    def validate(self, attrs):
        """Правила создания предложения обмена."""
        user = self.context["request"].user
        from_item = attrs["from_item"]
        to_item = attrs["to_item"]

        if from_item.owner_id != user.id:
            raise serializers.ValidationError(
                {"from_item": "Предлагать для обмена можно только свою вещь."}
            )
        if to_item.owner_id == user.id:
            raise serializers.ValidationError(
                {"to_item": "Нельзя предлагать обмен на свою же вещь."}
            )
        if from_item.status != Item.Status.AVAILABLE:
            raise serializers.ValidationError(
                {"from_item": "Ваша вещь недоступна для обмена."}
            )
        if to_item.status != Item.Status.AVAILABLE:
            raise serializers.ValidationError(
                {"to_item": "Эта вещь недоступна для обмена."}
            )
        if Offer.objects.filter(
            from_item=from_item, to_item=to_item, status=Offer.Status.PENDING
        ).exists():
            raise serializers.ValidationError(
                "Такое предложение уже отправлено и ждёт ответа."
            )
        return attrs
