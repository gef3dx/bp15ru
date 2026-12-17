import logging
from types import SimpleNamespace

from django.conf import settings
from django.core.exceptions import RequestDataTooBig, TooManyFieldsSent
from django.db import DatabaseError
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from .constants import PAGE_PATHS, PRIVACY_PATH
from .forms import InquiryForm
from .services import RateLimitExceeded, SubmissionConflict, notify_inquiry, save_inquiry, take_rate_slot

logger = logging.getLogger(__name__)

def wants_json(request):
    return "application/json" in request.headers.get("Accept", "")

def _public_dashboard_page(page_name):
    """Published Dashboard content for a public page, or None for fallback."""
    try:
        from dashboard.models import Page as ContentPage, Status
        from dashboard.services import page_section_items
        from dashboard.views import _section_payload, _static_or_url
        from django.templatetags.static import static

        page_obj = ContentPage.objects.filter(
            slug=page_name, status=Status.PUBLISHED, is_visible=True,
        ).first()
        if page_obj is None:
            return None
        items = []
        for item in page_section_items(page_obj):
            section = item["section"]
            if section.status != Status.PUBLISHED or not section.is_visible:
                continue
            if item["kind"] == "shared":
                placement = item["placement"]
                if placement.status != Status.PUBLISHED or not placement.is_visible:
                    continue
            items.append(item)
        if not items:
            return None
        if page_obj.og_image and page_obj.og_image.file:
            og_image_url = page_obj.og_image.file.url
        elif page_obj.og_image_path:
            og_image_url = _static_or_url(page_obj.og_image_path)
        else:
            og_image_url = static("images/hero-home.ed0604ec69.webp")
        payloads = [_section_payload(item, public_only=True) for item in items]
        result = {
            "dashboard_page": page_obj,
            "public_sections": payloads,
            "og_image_url": og_image_url,
        }
        if page_name == "contacts":
            channels = next(
                (entry for entry in payloads if entry["obj"].section_type == "contacts_channels"),
                None,
            )
            form_section = next(
                (entry for entry in payloads if entry["obj"].section_type == "contacts_form"),
                None,
            )
            if channels and form_section:
                result["contacts_channels_section"] = channels
                result["contacts_form_section"] = form_section
        return result
    except Exception:
        return None


@require_http_methods(["GET", "HEAD"])
@never_cache
def page(request, page_name="home"):
    context = {
        "page_name": page_name, "source_page": request.path,
        "modal_number": 2 if page_name == "contacts" else 1,
    }
    dynamic = _public_dashboard_page(page_name)
    if dynamic is not None:
        context.update(dynamic)
        return render(request, "website/dynamic_page.html", context)
    return render(request, f"website/pages/{page_name}.html", context)

@require_http_methods(["GET", "HEAD"])
@never_cache
def success(request):
    return render(request, "website/success.html")

@require_GET
@never_cache
def health(request):
    return JsonResponse({"ok": True, "status": "ok"})

def _privacy_fallback():
    from .privacy_content import PRIVACY_CARDS, PRIVACY_META
    section = SimpleNamespace(
        eyebrow=PRIVACY_META["eyebrow"],
        title=PRIVACY_META["title"],
        subtitle=PRIVACY_META["subtitle"],
        description=PRIVACY_META["description"],
    )
    cards = [
        SimpleNamespace(
            title=item["title"],
            text=item.get("text", ""),
            bullet_list=item.get("bullets", []),
        )
        for item in PRIVACY_CARDS
    ]
    return section, cards


@require_http_methods(["GET", "HEAD"])
@never_cache
def privacy(request):
    section_data = None
    cards = []
    try:
        from dashboard.models import Page as ContentPage, Section, Status
        content_page = ContentPage.objects.filter(slug="privacy").first()
        if content_page and content_page.is_visible and content_page.status == Status.PUBLISHED:
            db_section = Section.objects.filter(
                page=content_page,
                section_type="privacy_policy",
                status=Status.PUBLISHED,
                is_visible=True,
            ).first()
            if db_section:
                section_data = SimpleNamespace(
                    eyebrow=db_section.eyebrow,
                    title=db_section.title,
                    subtitle=db_section.subtitle,
                    description=db_section.description,
                )
                cards = [
                    SimpleNamespace(
                        title=card.title,
                        text=card.text,
                        bullet_list=card.bullet_list,
                    )
                    for card in db_section.cards.filter(
                        status=Status.PUBLISHED, is_visible=True,
                    ).order_by("order", "id")
                ]
    except Exception:
        # Public page remains available if Dashboard content is not migrated
        # or has not been published yet.
        section_data = None
        cards = []
    if section_data is None:
        section_data, cards = _privacy_fallback()
    return render(request, "website/privacy.html", {
        "page_name": "privacy", "source_page": "/", "modal_number": 1,
        "policy_section": section_data, "policy_cards": cards,
    })

def error_response(request, message, *, status=400, form=None):
    if wants_json(request):
        errors = {}
        if form is not None:
            errors = {name: [str(message) for message in messages] for name, messages in form.errors.items()}
        return JsonResponse({"ok": False, "message": message, "errors": errors}, status=status)
    return render(request, "website/form_error.html", {"error_message": message, "form": form}, status=status)

@require_POST
@never_cache
def inquiry_submit(request):
    try:
        if request.content_type not in {"application/x-www-form-urlencoded", "multipart/form-data"}:
            return error_response(request, "Неподдерживаемый формат запроса.", status=415)
        try:
            content_length = int(request.META.get("CONTENT_LENGTH") or "0")
        except ValueError:
            return error_response(request, "Некорректный размер запроса.")
        if content_length > settings.DATA_UPLOAD_MAX_MEMORY_SIZE:
            return error_response(request, "Слишком большой запрос.", status=413)
        raw = request.POST.copy()
        if request.FILES:
            return error_response(request, "Загрузка файлов этой формой не предусмотрена.")
        # Existing public field names are retained for compatibility with the source HTML.
        for old, new in {"form-name": "form_name", "source-page": "source_page", "bot-field": "bot_field", "submission-token": "submission_token"}.items():
            if old in raw:
                raw[new] = raw[old]
        form = InquiryForm(raw)
        take_rate_slot(request)
        if not form.is_valid():
            return error_response(request, "Проверьте поля формы. Введённые данные сохранены.", form=form)
        item, created = save_inquiry(form.cleaned_data)
    except (RequestDataTooBig, TooManyFieldsSent):
        return error_response(request, "Слишком большой запрос.", status=413)
    except RateLimitExceeded:
        response = error_response(request, "Слишком много запросов. Попробуйте позже или позвоните: +7 (928) 938-40-04.", status=429)
        response["Retry-After"] = str(settings.INQUIRY_RATE_WINDOW_SECONDS)
        return response
    except SubmissionConflict:
        return error_response(request, "Эта форма уже отправлена с другими данными. Обновите страницу для нового запроса.", status=409)
    except DatabaseError:
        logger.error("Inquiry database operation failed.")
        return error_response(request, "Не удалось сохранить запрос. Попробуйте ещё раз или позвоните: +7 (928) 938-40-04.", status=503)
    if created:
        try:
            notify_inquiry(item.pk)
        except DatabaseError:
            # The inquiry is already committed. The retry command can notify later.
            logger.error("Email status database update failed for inquiry %s.", item.pk)
    if wants_json(request):
        return JsonResponse({"ok": True, "redirect_url": reverse("website:success")}, status=201 if created else 200)
    return redirect("website:success")

@require_GET
def robots(request):
    text = "User-agent: *\nAllow: /\nDisallow: /admin/\nDisallow: /inquiries/\nDisallow: /success.html\nSitemap: " + settings.SITE_URL + "/sitemap.xml\n"
    return HttpResponse(text, content_type="text/plain; charset=utf-8")

@require_GET
def sitemap(request):
    paths = (*PAGE_PATHS, PRIVACY_PATH)
    return render(request, "website/sitemap.xml", {"paths": paths, "site_url": settings.SITE_URL}, content_type="application/xml")

def not_found(request, exception=None):
    return render(request, "404.html", status=404)

def bad_request(request, exception=None):
    return error_response(request, "Не удалось обработать запрос.", status=400)

def permission_denied(request, exception=None):
    return error_response(request, "Доступ запрещён.", status=403)

def csrf_failure(request, reason=""):
    return error_response(request, "Срок действия формы истёк или проверка безопасности не пройдена. Обновите страницу и попробуйте ещё раз.", status=403)

def server_error(request):
    return render(request, "500.html", status=500)
