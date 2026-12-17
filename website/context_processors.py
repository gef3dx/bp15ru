import uuid
from types import SimpleNamespace

from django.core import signing

from .captcha import make_captcha
from .constants import DEFAULT_MENU_ITEMS, TOKEN_SALT


def site_context(request):
    # Random per-render token enables retry without creating duplicate inquiries.
    captcha = make_captcha()
    context = {
        "submission_token": signing.dumps(str(uuid.uuid4()), salt=TOKEN_SALT),
        "captcha_question": captcha["question"],
        "captcha_token": captcha["token"],
    }
    try:
        from dashboard.models import MenuItem, Status
        context["menu_items"] = list(
            MenuItem.objects.filter(
                status=Status.PUBLISHED, is_visible=True,
            ).order_by("order", "id")
        )
    except Exception:
        # Fallback for static templates/tests when Dashboard tables are unavailable.
        context["menu_items"] = [SimpleNamespace(**item) for item in DEFAULT_MENU_ITEMS]
    return context
