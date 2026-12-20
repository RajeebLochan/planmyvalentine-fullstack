from __future__ import annotations

from rest_framework.permissions import BasePermission

from .models import CoupleMembership


def is_active_couple_member(user, couple_id) -> bool:
    return bool(
        user
        and user.is_authenticated
        and couple_id
        and CoupleMembership.objects.filter(
            couple_id=couple_id,
            user=user,
            join_status=CoupleMembership.JoinStatus.ACTIVE,
        ).exists()
    )


class IsCoupleMemberOrOwner(BasePermission):
    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj) -> bool:
        owner_id = getattr(obj, "owner_id", None) or getattr(obj, "creator_id", None)
        couple_id = getattr(obj, "couple_id", None)
        if couple_id:
            return is_active_couple_member(request.user, couple_id)
        return owner_id == request.user.id


class IsObjectOwner(BasePermission):
    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj) -> bool:
        return getattr(obj, "owner_id", None) == request.user.id
