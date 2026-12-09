import math
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Capsule(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="capsules",
    )
    title = models.CharField(max_length=200)
    content = models.TextField()
    open_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["open_at", "-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.owner.username})"

    @property
    def is_opened(self) -> bool:
        return timezone.now() >= self.open_at

    @property
    def seconds_remaining(self) -> int:
        delta = (self.open_at - timezone.now()).total_seconds()
        if delta <= 0:
            return 0
        return math.ceil(delta)
