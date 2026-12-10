from django.db import IntegrityError, connection, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics, mixins, permissions, viewsets
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import Category, Item, Offer
from .serializers import (
    CategorySerializer,
    ItemSerializer,
    OfferSerializer,
    RegisterSerializer,
)


class Conflict(APIException):
    """Ответ 409: действие невозможно из-за текущего состояния данных."""

    status_code = 409
    default_detail = "Действие невозможно из-за текущего состояния данных."
    default_code = "conflict"


class DefaultPagination(PageNumberPagination):
    page_size = 12
    page_size_query_param = "page_size"
    max_page_size = 50


class IsOwnerOrReadOnly(permissions.BasePermission):
    """Менять и удалять вещь может только её владелец."""

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.owner_id == request.user.id


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def health(request):
    """Проверка, что backend жив и видит PostgreSQL."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()
    return Response({"status": "ok", "database": "connected"})


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None


class ItemViewSet(viewsets.ModelViewSet):
    """
    Каталог вещей.
    Фильтры: ?category=<id> ?status=available ?search=<текст> ?mine=1
    """

    serializer_class = ItemSerializer
    # SessionAuthentication нужна, чтобы тестировать API из браузера после входа в /admin/
    authentication_classes = [JWTAuthentication, SessionAuthentication]
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly]
    pagination_class = DefaultPagination

    def get_queryset(self):
        queryset = Item.objects.select_related("owner", "category")
        params = self.request.query_params

        category = params.get("category")
        if category:
            if not category.isdigit():
                raise ValidationError({"category": "Должно быть числом."})
            queryset = queryset.filter(category_id=int(category))

        status = params.get("status")
        if status:
            if status not in Item.Status.values:
                raise ValidationError({"status": "Неизвестный статус."})
            queryset = queryset.filter(status=status)

        search = params.get("search")
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) | Q(description__icontains=search)
            )

        if params.get("mine") == "1":
            if not self.request.user.is_authenticated:
                return queryset.none()
            queryset = queryset.filter(owner=self.request.user)

        return queryset

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def _check_editable(self, item):
        if item.status != Item.Status.AVAILABLE:
            raise Conflict(
                "Вещь участвует в обмене или уже обменяна, её нельзя менять или удалять."
            )

    def perform_update(self, serializer):
        self._check_editable(serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        self._check_editable(instance)
        instance.delete()


class OfferViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    Предложения обмена.
    Список: ?box=incoming (мне) | outgoing (от меня) | history (принятые), ?status=pending
    Действия: POST /offers/<id>/accept/ | reject/ | complete/
    """

    serializer_class = OfferSerializer
    authentication_classes = [JWTAuthentication, SessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = DefaultPagination

    def get_queryset(self):
        user = self.request.user
        queryset = Offer.objects.select_related(
            "from_item__owner", "to_item__owner"
        ).filter(Q(from_item__owner=user) | Q(to_item__owner=user))

        box = self.request.query_params.get("box")
        if box == "incoming":
            queryset = queryset.filter(to_item__owner=user)
        elif box == "outgoing":
            queryset = queryset.filter(from_item__owner=user)
        elif box == "history":
            queryset = queryset.filter(status=Offer.Status.ACCEPTED)
        elif box:
            raise ValidationError({"box": "Допустимо: incoming, outgoing, history."})

        status = self.request.query_params.get("status")
        if status:
            if status not in Offer.Status.values:
                raise ValidationError({"status": "Неизвестный статус."})
            queryset = queryset.filter(status=status)

        return queryset

    def perform_create(self, serializer):
        try:
            serializer.save()
        except IntegrityError:
            # два одинаковых запроса одновременно: сработало ограничение БД
            raise ValidationError("Такое предложение уже отправлено и ждёт ответа.")

    def _lock(self, offer_id):
        """Блокирует предложение и обе вещи до конца транзакции."""
        offer = Offer.objects.select_for_update().get(pk=offer_id)
        items = {
            item.pk: item
            for item in Item.objects.select_for_update()
            .filter(pk__in=[offer.from_item_id, offer.to_item_id])
            .order_by("pk")
        }
        return offer, items[offer.from_item_id], items[offer.to_item_id]

    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        """
        Бизнес-правило. Владелец вещи, на которую предлагают обмен, принимает предложение:
        1) обе вещи должны быть доступны, иначе 409;
        2) обе вещи становятся «В обмене» и недоступны для новых обменов;
        3) все остальные ожидающие предложения с этими вещами автоматически отклоняются.
        Всё выполняется в одной транзакции: либо всё, либо ничего.
        """
        offer = self.get_object()  # 404, если пользователь не участник обмена
        with transaction.atomic():
            offer, from_item, to_item = self._lock(offer.pk)

            if to_item.owner_id != request.user.id:
                raise PermissionDenied(
                    "Принять предложение может только владелец вещи, на которую предлагают обмен."
                )
            if offer.status != Offer.Status.PENDING:
                raise Conflict("Предложение уже обработано.")
            if (
                from_item.status != Item.Status.AVAILABLE
                or to_item.status != Item.Status.AVAILABLE
            ):
                raise Conflict("Одна из вещей уже недоступна для обмена.")

            now = timezone.now()
            item_ids = [from_item.pk, to_item.pk]

            Item.objects.filter(pk__in=item_ids).update(status=Item.Status.IN_EXCHANGE)

            offer.status = Offer.Status.ACCEPTED
            offer.resolved_at = now
            offer.save(update_fields=["status", "resolved_at"])

            Offer.objects.filter(status=Offer.Status.PENDING).filter(
                Q(from_item_id__in=item_ids) | Q(to_item_id__in=item_ids)
            ).exclude(pk=offer.pk).update(status=Offer.Status.REJECTED, resolved_at=now)

        return Response(self.get_serializer(offer).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        """Владелец вещи, на которую предлагают обмен, отклоняет предложение."""
        offer = self.get_object()
        with transaction.atomic():
            offer, from_item, to_item = self._lock(offer.pk)

            if to_item.owner_id != request.user.id:
                raise PermissionDenied(
                    "Отклонить предложение может только владелец вещи, на которую предлагают обмен."
                )
            if offer.status != Offer.Status.PENDING:
                raise Conflict("Предложение уже обработано.")

            offer.status = Offer.Status.REJECTED
            offer.resolved_at = timezone.now()
            offer.save(update_fields=["status", "resolved_at"])

        return Response(self.get_serializer(offer).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        """Любой из участников подтверждает, что вещи переданы: обе становятся «Обменяна»."""
        offer = self.get_object()
        with transaction.atomic():
            offer, from_item, to_item = self._lock(offer.pk)

            if request.user.id not in (from_item.owner_id, to_item.owner_id):
                raise PermissionDenied("Вы не участник этого обмена.")
            if (
                offer.status != Offer.Status.ACCEPTED
                or from_item.status != Item.Status.IN_EXCHANGE
                or to_item.status != Item.Status.IN_EXCHANGE
            ):
                raise Conflict("Завершить можно только принятый и ещё не завершённый обмен.")

            Item.objects.filter(pk__in=[from_item.pk, to_item.pk]).update(
                status=Item.Status.EXCHANGED
            )

        return Response(self.get_serializer(offer).data)
