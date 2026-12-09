from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Capsule
from .permissions import CanModifyLockedCapsule, IsOwner
from .serializers import CapsuleSerializer, RegisterSerializer, UserSerializer


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def health_check(request):
    return Response({"status": "ok", "server_time": timezone.now().isoformat()})


class LoginSerializer(TokenObtainPairSerializer):
    default_error_messages = {
        "no_active_account": "Неверное имя пользователя или пароль.",
    }


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer


class RegisterView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "user": UserSerializer(user).data,
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            },
            status=status.HTTP_201_CREATED,
        )


class MeView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


class CapsuleViewSet(viewsets.ModelViewSet):
    serializer_class = CapsuleSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwner, CanModifyLockedCapsule]

    def get_queryset(self):
        qs = Capsule.objects.filter(owner=self.request.user)
        status_filter = self.request.query_params.get("status")
        now = timezone.now()
        if status_filter == "locked":
            qs = qs.filter(open_at__gt=now)
        elif status_filter == "opened":
            qs = qs.filter(open_at__lte=now)
        return qs

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
