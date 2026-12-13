from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import Role


def has_role(user, *roles):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or user.role == Role.SUPER_ADMIN:
        return True
    return user.role in roles


class IsPlatformAdmin(BasePermission):
    """Tout administrateur (quel que soit son niveau) — lecture seule pour VIEWER."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_platform_admin):
            return False
        if request.method in SAFE_METHODS:
            return True
        return user.role != Role.VIEWER or user.is_superuser


class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user)


class IsFinanceAdmin(BasePermission):
    """Contributions, dons physiques, dépenses, rapports."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return has_role(request.user, Role.FINANCE, Role.VIEWER)
        return has_role(request.user, Role.FINANCE)


class IsContentAdmin(BasePermission):
    """Campagnes, paliers, journal des réalisations."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return has_role(request.user, Role.CONTENT, Role.FINANCE, Role.VIEWER)
        return has_role(request.user, Role.CONTENT)
