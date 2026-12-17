"""Role-based access control for the content dashboard.

Roles are stored in Django groups so they can be managed from /admin/:

* ``admin``  — full access, including deleting pages, shared sections and media;
* ``editor`` — create/edit/publish content, reorder, upload media;
* ``viewer`` — read-only access and previews.
"""

from __future__ import annotations

from functools import wraps

from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

ROLE_ADMIN = "admin"
ROLE_EDITOR = "editor"
ROLE_VIEWER = "viewer"
ROLE_GROUPS = (ROLE_ADMIN, ROLE_EDITOR, ROLE_VIEWER)
ROLE_LABELS = {
    ROLE_ADMIN: "Администратор",
    ROLE_EDITOR: "Редактор",
    ROLE_VIEWER: "Наблюдатель",
}


def role_for_user(user):
    if not user or not getattr(user, "is_authenticated", False):
        return None
    if user.is_superuser:
        return ROLE_ADMIN
    group_names = set(user.groups.values_list("name", flat=True))
    if ROLE_ADMIN in group_names:
        return ROLE_ADMIN
    if ROLE_EDITOR in group_names:
        return ROLE_EDITOR
    if ROLE_VIEWER in group_names:
        return ROLE_VIEWER
    # Staff accounts without an explicit role keep editorial access, but cannot
    # perform destructive administrator-only actions.
    if user.is_staff:
        return ROLE_EDITOR
    return None


def can_view(user):
    return role_for_user(user) in ROLE_GROUPS


def can_edit(user):
    return role_for_user(user) in {ROLE_ADMIN, ROLE_EDITOR}


def can_publish(user):
    return can_edit(user)


def can_delete_page(user):
    return role_for_user(user) == ROLE_ADMIN


def can_delete_shared_section(user):
    return role_for_user(user) == ROLE_ADMIN


def can_delete_media(user):
    return role_for_user(user) == ROLE_ADMIN


def can_delete_object(user, obj):
    from .models import Card, Page, PageSection, Section

    role = role_for_user(user)
    if role == ROLE_ADMIN:
        return True
    if role != ROLE_EDITOR:
        return False
    if isinstance(obj, Page):
        return False
    if isinstance(obj, Section):
        return not obj.is_repeatable
    return isinstance(obj, (Card, PageSection))


def _new_inquiries_count():
    try:
        from website.models import Inquiry
        return Inquiry.objects.filter(is_read=False).exclude(status=Inquiry.Status.SPAM).count()
    except Exception:
        return 0


def dashboard_context(request):
    role = role_for_user(request.user)
    return {
        "dashboard_role": role,
        "dashboard_role_label": ROLE_LABELS.get(role, "Нет доступа"),
        "can_edit": role in {ROLE_ADMIN, ROLE_EDITOR},
        "can_publish": role in {ROLE_ADMIN, ROLE_EDITOR},
        "is_dashboard_admin": role == ROLE_ADMIN,
        "dashboard_groups": ROLE_GROUPS,
        "inquiries_new_count": _new_inquiries_count() if role in {ROLE_ADMIN, ROLE_EDITOR} else 0,
    }


def dashboard_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)
        if role_for_user(request.user) is None:
            raise PermissionDenied("Нет роли для доступа к контент-панели.")
        return view(request, *args, **kwargs)

    return wrapper


def require_role(*roles):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)
            role = role_for_user(request.user)
            if role is None or role not in roles:
                raise PermissionDenied("Недостаточно прав.")
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


def editor_required(view):
    return require_role(ROLE_ADMIN, ROLE_EDITOR)(view)


def admin_required(view):
    return require_role(ROLE_ADMIN)(view)
