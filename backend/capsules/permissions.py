from rest_framework import permissions


class IsOwner(permissions.BasePermission):
    """Allow access only to the capsule owner."""

    def has_object_permission(self, request, view, obj) -> bool:
        return obj.owner == request.user


class CanModifyLockedCapsule(permissions.BasePermission):
    """Forbid editing or deleting a capsule once its open_at timestamp has passed."""

    message = "Открытую капсулу нельзя редактировать или удалить."

    def has_object_permission(self, request, view, obj) -> bool:
        if request.method in permissions.SAFE_METHODS:
            return True
        return not obj.is_opened
