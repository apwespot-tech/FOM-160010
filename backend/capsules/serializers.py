from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers

from .models import Capsule

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        min_length=6,
        error_messages={"min_length": "Пароль должен содержать не меньше 6 символов."},
    )
    email = serializers.EmailField(required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ("id", "username", "email", "password")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for validator in self.fields["username"].validators:
            if validator.__class__.__name__ == "UniqueValidator":
                validator.message = "Пользователь с таким именем уже существует."

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data["username"],
            email=validated_data.get("email", ""),
            password=validated_data["password"],
        )


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email")


class CapsuleSerializer(serializers.ModelSerializer):
    is_opened = serializers.BooleanField(read_only=True)
    seconds_remaining = serializers.IntegerField(read_only=True)
    server_time = serializers.SerializerMethodField()

    class Meta:
        model = Capsule
        fields = (
            "id",
            "title",
            "content",
            "open_at",
            "created_at",
            "updated_at",
            "is_opened",
            "seconds_remaining",
            "server_time",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def get_server_time(self, obj) -> str:
        return timezone.now().isoformat()

    def validate_title(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Название не может быть пустым.")
        return cleaned

    def validate_content(self, value: str) -> str:
        if not value or not value.strip():
            raise serializers.ValidationError("Текст послания не может быть пустым.")
        return value

    def validate_open_at(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Дата открытия должна быть в будущем.")
        return value

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Server-side enforcement: never expose message content before open_at.
        if not instance.is_opened:
            data["content"] = None
        return data
