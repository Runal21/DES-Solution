from rest_framework.permissions import BasePermission, SAFE_METHODS

from .models import UserProfile


def get_user_role(user) -> str:
    if not user or not user.is_authenticated:
        return ''
    if user.is_superuser or user.is_staff:
        return UserProfile.ROLE_WARD_OFFICER
    role = (
        UserProfile.objects.filter(user_id=user.pk)
        .values_list('role', flat=True)
        .first()
    )
    return role or UserProfile.ROLE_CITIZEN


class HasComplianceRole(BasePermission):
    """Role-based permission checker enforcing Citizen / BWG Admin / Ward Officer / Recycler RBAC."""

    allowed_write_roles = {
        UserProfile.ROLE_BWG_ADMIN,
        UserProfile.ROLE_WARD_OFFICER,
        UserProfile.ROLE_RECYCLER,
    }

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        allowed = getattr(view, 'allowed_write_roles', self.allowed_write_roles)
        return get_user_role(request.user) in allowed
