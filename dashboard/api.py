"""JSON API for the content dashboard.

Authentication/authorisation uses the normal Django session and the same
``admin`` / ``editor`` / ``viewer`` groups as the HTML dashboard.  Mutating
requests require the CSRF token (``X-CSRFToken`` header for fetch/AJAX).
"""

from __future__ import annotations

import json
from functools import wraps

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from .content_schema import get_card_type, get_section_type
from .models import Card, MediaAsset, Page, PageSection, Section, Status
from .permissions import (
    ROLE_ADMIN,
    ROLE_EDITOR,
    can_delete_object,
    role_for_user,
)
from .services import (
    attach_section,
    draft_placement,
    next_card_order,
    next_order_for_page,
    page_section_items,
    publish_card,
    publish_page,
    publish_placement,
    publish_section,
    reorder_cards,
    reorder_page_items,
    reorder_pages,
)


class ApiError(Exception):
    def __init__(self, message, status=400, errors=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.errors = errors or {}


def _error(message, status=400, errors=None):
    return JsonResponse({"ok": False, "error": message, "errors": errors or {}}, status=status)


def _ok(data, status=200):
    return JsonResponse({"ok": True, "data": data}, status=status, json_dumps_params={"ensure_ascii": False})


def _body(request):
    if not request.body:
        return {}
    try:
        value = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ApiError("Некорректный JSON.", 400)
    if not isinstance(value, dict):
        raise ApiError("Тело запроса должно быть JSON-объектом.", 400)
    return value


def _format_validation(exc):
    if hasattr(exc, "message_dict"):
        return {field: [str(message) for message in messages] for field, messages in exc.message_dict.items()}
    return {"__all__": [str(message) for message in exc.messages]}


def api_login_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        role = role_for_user(request.user)
        if not request.user.is_authenticated:
            return _error("Требуется авторизация.", 401)
        if role is None:
            return _error("Нет роли для доступа к контент-панели.", 403)
        request.dashboard_role = role
        try:
            return view(request, *args, **kwargs)
        except ApiError as exc:
            return _error(exc.message, exc.status, exc.errors)

    return wrapper


def api_editor_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        role = role_for_user(request.user)
        if not request.user.is_authenticated:
            return _error("Требуется авторизация.", 401)
        if role not in {ROLE_ADMIN, ROLE_EDITOR}:
            return _error("Недостаточно прав. Требуется роль editor или admin.", 403)
        request.dashboard_role = role
        try:
            return view(request, *args, **kwargs)
        except ApiError as exc:
            return _error(exc.message, exc.status, exc.errors)

    return wrapper


def api_admin_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        role = role_for_user(request.user)
        if not request.user.is_authenticated:
            return _error("Требуется авторизация.", 401)
        if role != ROLE_ADMIN:
            return _error("Недостаточно прав. Требуется роль admin.", 403)
        request.dashboard_role = role
        try:
            return view(request, *args, **kwargs)
        except ApiError as exc:
            return _error(exc.message, exc.status, exc.errors)

    return wrapper


# ---------------------------------------------------------------------------
# Serialisers
# ---------------------------------------------------------------------------

def _static_or_url(path):
    if not path:
        return None
    if path.startswith(("http://", "https://", "/")):
        return path
    return static(path)


def _image_url(obj):
    if getattr(obj, "image", None) and obj.image.file:
        return obj.image.file.url
    return _static_or_url(getattr(obj, "image_path", ""))


def serialize_media(asset):
    return {
        "id": asset.pk,
        "title": asset.title,
        "url": asset.file.url if asset.file else None,
        "kind": asset.kind,
        "alt": asset.alt,
        "caption": asset.caption,
        "folder": asset.folder,
        "size": asset.size,
        "created_at": asset.created_at,
        "created_by": asset.created_by.username if asset.created_by else None,
    }


def serialize_page(page):
    return {
        "id": page.pk,
        "title": page.title,
        "slug": page.slug,
        "path": page.path,
        "nav_label": page.nav_label,
        "description": page.description,
        "seo": {
            "title": page.seo_title,
            "description": page.seo_description,
            "og_image": page.og_image_id,
            "og_image_path": page.og_image_path,
        },
        "status": page.status,
        "order": page.order,
        "is_visible": page.is_visible,
        "sections_count": getattr(page, "section_count", None),
        "placements_count": getattr(page, "placement_count", None),
        "created_at": page.created_at,
        "updated_at": page.updated_at,
        "created_by": page.created_by.username if page.created_by else None,
        "updated_by": page.updated_by.username if page.updated_by else None,
        "dashboard_url": reverse("dashboard:page_editor", args=[page.pk]),
        "preview_url": reverse("dashboard:preview_page", args=[page.pk]),
        "public_url": page.path,
    }


def serialize_section(section, *, include_cards=False, placement=None):
    section_type = get_section_type(section.section_type)
    effective = section.effective(placement)
    if placement is not None and (placement.overrides or {}).get("image_path"):
        image_url = _static_or_url(placement.overrides["image_path"])
    else:
        image_url = _image_url(section)
    data = {
        "id": section.pk,
        "model": section.model_name,
        "section_type": section.section_type,
        "type_label": section.type_label,
        "page_id": section.page_id,
        "title": section.title,
        "subtitle": section.subtitle,
        "description": section.description,
        "eyebrow": section.eyebrow,
        "cta": {
            "label": section.cta_label,
            "url": section.cta_url,
            "secondary_label": section.secondary_cta_label,
            "secondary_url": section.secondary_cta_url,
        },
        "image": {
            "id": section.image_id,
            "url": image_url,
            "path": section.image_path,
            "alt": section.image_alt,
            "background_id": section.background_image_id,
            "background_path": section.background_image_path,
        },
        "display": {
            "theme": section.theme,
            "layout": section.layout,
            "columns": section.columns,
            "anchor": section.anchor,
            "settings": section.display_settings,
        },
        "effective": effective,
        "preview": {
            "group": section_type.preview_group if section_type else "grid",
            "template": section_type.preview_template if section_type else "dashboard/previews/sections/grid.html",
        },
        "is_repeatable": section.is_repeatable,
        "status": section.status,
        "order": section.order,
        "is_visible": section.is_visible,
        "cards_count": getattr(section, "cards_count", section.cards.count()),
        "placement": serialize_placement(placement) if placement else None,
        "created_at": section.created_at,
        "updated_at": section.updated_at,
        "created_by": section.created_by.username if section.created_by else None,
        "updated_by": section.updated_by.username if section.updated_by else None,
        "dashboard_url": (
            reverse("dashboard:page_editor", args=[section.page_id]) + f"?section={section.pk}"
            if section.page_id else reverse("dashboard:shared_section_detail", args=[section.pk])
        ),
        "preview_url": reverse("dashboard:section_preview", args=[section.pk]),
    }
    if include_cards:
        data["cards"] = [serialize_card(card) for card in section.cards.order_by("order", "id")]
    return data


def serialize_card(card):
    return {
        "id": card.pk,
        "model": card.model_name,
        "card_type": card.card_type,
        "type_label": card.type_label,
        "section_id": card.section_id,
        "title": card.title,
        "subtitle": card.subtitle,
        "text": card.text,
        "eyebrow": card.eyebrow,
        "image": {
            "id": card.image_id,
            "url": _image_url(card),
            "path": card.image_path,
            "alt": card.image_alt,
        },
        "icon": card.icon,
        "value": card.value,
        "label": card.label,
        "price": str(card.price) if card.price is not None else None,
        "price_note": card.price_note,
        "link": {"label": card.link_label, "url": card.link_url},
        "group_label": card.group_label,
        "duration": card.duration,
        "category": card.category,
        "badge": card.badge,
        "note": card.note,
        "bullets": card.bullet_list,
        "tags": card.tag_list,
        "map": {"x": card.map_x, "y": card.map_y},
        "config": card.config,
        "status": card.status,
        "order": card.order,
        "is_visible": card.is_visible,
        "created_at": card.created_at,
        "updated_at": card.updated_at,
        "created_by": card.created_by.username if card.created_by else None,
        "updated_by": card.updated_by.username if card.updated_by else None,
        "dashboard_url": reverse("dashboard:card_edit", args=[card.pk]),
        "preview_url": reverse("dashboard:card_preview", args=[card.pk]),
    }


def serialize_placement(placement):
    return {
        "id": placement.pk,
        "page_id": placement.page_id,
        "page_title": placement.page.title if placement.page_id else None,
        "page_path": placement.page.path if placement.page_id else None,
        "section_id": placement.section_id,
        "section_title": placement.section.title if placement.section_id else None,
        "section_model": placement.section.model_name if placement.section_id else None,
        "section_type": placement.section.section_type if placement.section_id else None,
        "order": placement.order,
        "is_visible": placement.is_visible,
        "status": placement.status,
        "overrides": placement.overrides,
        "effective": placement.effective() if placement.section_id else {},
        "effective_title": placement.effective_title,
        "created_at": placement.created_at,
        "updated_at": placement.updated_at,
        "created_by": placement.created_by.username if placement.created_by else None,
        "updated_by": placement.updated_by.username if placement.updated_by else None,
        "dashboard_url": reverse("dashboard:placement_edit", args=[placement.pk]),
        "preview_url": (
            reverse("dashboard:section_preview", args=[placement.section_id]) + f"?placement={placement.pk}"
            if placement.section_id else None
        ),
    }


# ---------------------------------------------------------------------------
# Field application
# ---------------------------------------------------------------------------

PAGE_FIELDS = {
    "title", "slug", "path", "nav_label", "description",
    "seo_title", "seo_description", "og_image", "og_image_path",
    "status", "order", "is_visible",
}
SECTION_FIELDS = {
    "title", "subtitle", "description", "eyebrow",
    "cta_label", "cta_url", "secondary_cta_label", "secondary_cta_url",
    "image", "image_path", "image_alt", "background_image", "background_image_path",
    "theme", "layout", "columns", "anchor", "display_settings",
    "status", "order", "is_visible",
}
CARD_FIELDS = {
    "title", "subtitle", "text", "eyebrow",
    "image", "image_path", "image_alt", "icon", "value", "label",
    "price", "price_note", "link_label", "link_url",
    "group_label", "duration", "category", "badge", "note",
    "bullets", "tags", "map_x", "map_y", "config",
    "status", "order", "is_visible",
}
PLACEMENT_FIELDS = {"order", "is_visible", "status", "overrides"}


def _apply(instance, data, allowed):
    for field, value in data.items():
        if field in allowed:
            setattr(instance, field, value)
    try:
        instance.full_clean()
    except ValidationError as exc:
        raise ApiError("Проверьте поля.", 400, _format_validation(exc))
    instance.save()
    return instance


def _valid_status(value):
    if value is not None and value not in {Status.DRAFT, Status.PUBLISHED}:
        raise ApiError("Статус должен быть draft или published.", 400, {"status": ["Недопустимый статус."]})


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

@require_http_methods(["GET", "POST"])
@api_login_required
def pages(request):
    if request.method == "GET":
        queryset = Page.objects.annotate(
            section_count=Count("sections", filter=Q(sections__is_repeatable=False), distinct=True),
            placement_count=Count("page_sections", distinct=True),
        ).order_by("order", "id")
        query = request.GET.get("q", "").strip()
        status = request.GET.get("status", "").strip()
        if query:
            queryset = queryset.filter(Q(title__icontains=query) | Q(slug__icontains=query) | Q(path__icontains=query))
        if status in {Status.DRAFT, Status.PUBLISHED}:
            queryset = queryset.filter(status=status)
        return _ok([serialize_page(page) for page in queryset])

    if request.dashboard_role not in {ROLE_ADMIN, ROLE_EDITOR}:
        return _error("Недостаточно прав.", 403)
    data = _body(request)
    page = Page(created_by=request.user, updated_by=request.user)
    try:
        _apply(page, data, PAGE_FIELDS)
    except ApiError as exc:
        return _error(exc.message, exc.status, exc.errors)
    return _ok(serialize_page(page), 201)


@require_http_methods(["POST"])
@api_editor_required
def pages_reorder_api(request):
    data = _body(request)
    try:
        reorder_pages(data.get("ids", []))
    except ValidationError as exc:
        return _error("Не удалось изменить порядок страниц.", 400, _format_validation(exc))
    return _ok({"reordered": True})


@require_http_methods(["GET", "PATCH", "DELETE"])
@api_login_required
def page_detail(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    if request.method == "GET":
        return _ok(serialize_page(page))
    if request.method == "PATCH":
        if request.dashboard_role not in {ROLE_ADMIN, ROLE_EDITOR}:
            return _error("Недостаточно прав.", 403)
        try:
            _apply(page, _body(request), PAGE_FIELDS)
        except ApiError as exc:
            return _error(exc.message, exc.status, exc.errors)
        page.updated_by = request.user
        page.save()
        return _ok(serialize_page(page))
    if request.dashboard_role != ROLE_ADMIN:
        return _error("Удалять страницы может только admin.", 403)
    page.delete()
    return _ok({"deleted": True, "id": page_id})


@require_http_methods(["POST"])
@api_editor_required
def page_publish_api(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    try:
        publish_page(page, request.user)
    except ValidationError as exc:
        return _error("Публикация невозможна.", 400, _format_validation(exc))
    return _ok(serialize_page(page))


@require_http_methods(["POST"])
@api_editor_required
def page_draft_api(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    page.status = Status.DRAFT
    page.updated_by = request.user
    page.save(update_fields=["status", "updated_by", "updated_at"])
    return _ok(serialize_page(page))


@require_http_methods(["GET", "POST"])
@api_login_required
def page_sections_api(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    if request.method == "GET":
        items = page_section_items(page)
        return _ok({
            "page": serialize_page(page),
            "items": [
                {
                    "kind": item["kind"],
                    "order": item["order"],
                    "section": serialize_section(
                        item["section"], include_cards=True, placement=item["placement"],
                    ),
                }
                for item in items
            ],
        })

    if request.dashboard_role not in {ROLE_ADMIN, ROLE_EDITOR}:
        return _error("Недостаточно прав.", 403)
    data = _body(request)
    section_type_code = data.get("section_type")
    item = get_section_type(section_type_code) if section_type_code else None
    if item is None:
        return _error("Укажите корректный section_type.", 400)
    if not item.repeatable and item.page_slug != page.slug:
        return _error("Этот тип секции не принадлежит странице.", 400)

    if item.repeatable and data.get("section_id"):
        section = get_object_or_404(Section, pk=data["section_id"], is_repeatable=True)
        try:
            placement, created = attach_section(page, section, order=data.get("order"), user=request.user)
        except ValidationError as exc:
            return _error("Не удалось привязать секцию.", 400, _format_validation(exc))
        return _ok({"placement": serialize_placement(placement), "section": serialize_section(section)}, 201 if created else 200)

    section = Section(
        section_type=item.code,
        page=None if item.repeatable else page,
        is_repeatable=item.repeatable,
        order=data.get("order", next_order_for_page(page)),
        created_by=request.user,
        updated_by=request.user,
    )
    try:
        _apply(section, data, SECTION_FIELDS)
    except ApiError as exc:
        return _error(exc.message, exc.status, exc.errors)
    placement = None
    if item.repeatable:
        try:
            placement, _ = attach_section(page, section, order=data.get("order"), user=request.user)
        except ValidationError as exc:
            return _error("Секция создана, но не привязана.", 400, _format_validation(exc))
    return _ok({
        "section": serialize_section(section, include_cards=True, placement=placement),
    }, 201)


@require_http_methods(["POST"])
@api_editor_required
def page_sections_reorder_api(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    data = _body(request)
    try:
        reorder_page_items(page, data.get("items", []))
    except ValidationError as exc:
        return _error("Не удалось изменить порядок.", 400, _format_validation(exc))
    return _ok({"reordered": True})


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------

@require_http_methods(["GET", "POST"])
@api_login_required
def sections_collection(request):
    if request.method == "GET":
        queryset = Section.objects.select_related("page").annotate(
            cards_count=Count("cards", distinct=True),
        ).order_by("page__order", "order", "id")
        page_id = request.GET.get("page")
        if page_id:
            queryset = queryset.filter(page_id=page_id)
        page_slug = request.GET.get("page_slug")
        if page_slug:
            queryset = queryset.filter(page__slug=page_slug)
        section_type = request.GET.get("section_type")
        if section_type:
            queryset = queryset.filter(section_type=section_type)
        status = request.GET.get("status")
        if status in {Status.DRAFT, Status.PUBLISHED}:
            queryset = queryset.filter(status=status)
        repeatable = request.GET.get("repeatable")
        if repeatable in {"1", "true", "yes"}:
            queryset = queryset.filter(is_repeatable=True)
        elif repeatable in {"0", "false", "no"}:
            queryset = queryset.filter(is_repeatable=False)
        query = request.GET.get("q", "").strip()
        if query:
            queryset = queryset.filter(Q(title__icontains=query) | Q(eyebrow__icontains=query))
        include_cards = request.GET.get("cards") in {"1", "true", "yes"}
        return _ok([
            serialize_section(section, include_cards=include_cards)
            for section in queryset
        ])

    if request.dashboard_role not in {ROLE_ADMIN, ROLE_EDITOR}:
        return _error("Недостаточно прав.", 403)
    data = _body(request)
    item = get_section_type(data.get("section_type"))
    if item is None:
        return _error("Укажите корректный section_type.", 400)

    page = None
    page_id = data.get("page_id")
    if page_id:
        page = get_object_or_404(Page, pk=page_id)
    elif data.get("page_slug"):
        page = get_object_or_404(Page, slug=data["page_slug"])

    if item.repeatable:
        if page is not None and data.get("section_id"):
            section = get_object_or_404(Section, pk=data["section_id"], is_repeatable=True)
            try:
                placement, created = attach_section(page, section, order=data.get("order"), user=request.user)
            except ValidationError as exc:
                return _error("Не удалось привязать секцию.", 400, _format_validation(exc))
            return _ok({
                "placement": serialize_placement(placement),
                "section": serialize_section(section, include_cards=True, placement=placement),
            }, 201 if created else 200)
        if not data.get("title"):
            return _error("Для общей секции укажите title или section_id существующей секции.", 400)
    else:
        if page is None:
            return _error("Для уникальной секции обязателен page_id (или page_slug).", 400)
        if item.page_slug and item.page_slug != page.slug:
            return _error("Этот тип секции не принадлежит странице.", 400)
        duplicate = Section.objects.filter(page=page, section_type=item.code).first()
        if duplicate:
            return _error(
                "На странице уже есть секция этого типа.",
                409,
                {"section_type": ["Дубликат секции на странице."]},
            )

    kwargs = {}
    if page is not None and not item.repeatable:
        kwargs["order"] = data.get("order", next_order_for_page(page))
    section = Section(
        section_type=item.code,
        page=None if item.repeatable else page,
        is_repeatable=item.repeatable,
        created_by=request.user,
        updated_by=request.user,
        **kwargs,
    )
    try:
        _apply(section, data, SECTION_FIELDS)
    except ApiError as exc:
        return _error(exc.message, exc.status, exc.errors)
    placement = None
    if item.repeatable and page is not None:
        try:
            placement, _ = attach_section(page, section, order=data.get("order"), user=request.user)
        except ValidationError as exc:
            return _error("Секция создана, но не привязана.", 400, _format_validation(exc))
    return _ok({
        "section": serialize_section(section, include_cards=True, placement=placement),
        "placement": serialize_placement(placement) if placement else None,
    }, 201)


@require_http_methods(["POST"])
@api_editor_required
def sections_reorder_api(request):
    data = _body(request)
    page = get_object_or_404(Page, pk=data.get("page_id"))
    items = data.get("items")
    if items is None and "ids" in data:
        # Convenience form: only unique sections are addressed by id.
        unique_ids = list(
            page.sections.filter(is_repeatable=False).order_by("order", "id").values_list("pk", flat=True)
        )
        requested = data.get("ids", [])
        try:
            requested = [int(value) for value in requested]
        except (TypeError, ValueError):
            return _error("Некорректные id секций.", 400)
        if len(requested) != len(set(requested)) or not set(requested).issubset(set(unique_ids)):
            return _error("Список содержит чужие или повторяющиеся секции.", 400)
        ordered_unique = requested + [pk for pk in unique_ids if pk not in requested]
        shared_items = [
            {"kind": "shared", "id": placement.pk}
            for placement in page.page_sections.order_by("order", "id")
        ]
        items = [{"kind": "unique", "id": pk} for pk in ordered_unique] + shared_items
        # Preserve current global order by merging on current order.
        current = page_section_items(page)
        order_by_key = {}
        for position, entry in enumerate(current):
            order_by_key[(entry["kind"], entry["id"])] = position
        unique_rank = {pk: index for index, pk in enumerate(ordered_unique)}
        for item in items:
            if item["kind"] == "unique":
                order_by_key[("unique", item["id"])] = unique_rank[item["id"]]
        items.sort(key=lambda entry: order_by_key[(entry["kind"], entry["id"])])
    try:
        reorder_page_items(page, items or [])
    except ValidationError as exc:
        return _error("Не удалось изменить порядок.", 400, _format_validation(exc))
    return _ok({"reordered": True})


@require_http_methods(["GET", "PATCH", "DELETE"])
@api_login_required
def section_detail(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    if request.method == "GET":
        return _ok(serialize_section(section, include_cards=True))
    if request.method == "PATCH":
        if request.dashboard_role not in {ROLE_ADMIN, ROLE_EDITOR}:
            return _error("Недостаточно прав.", 403)
        try:
            _apply(section, _body(request), SECTION_FIELDS)
        except ApiError as exc:
            return _error(exc.message, exc.status, exc.errors)
        section.updated_by = request.user
        section.save()
        return _ok(serialize_section(section, include_cards=True))
    if not can_delete_object(request.user, section):
        return _error("Недостаточно прав для удаления секции.", 403)
    section.delete()
    return _ok({"deleted": True, "id": section_id})


@require_http_methods(["POST"])
@api_editor_required
def section_publish_api(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    try:
        publish_section(section, request.user)
    except ValidationError as exc:
        return _error("Публикация невозможна.", 400, _format_validation(exc))
    return _ok(serialize_section(section, include_cards=True))


@require_http_methods(["POST"])
@api_editor_required
def section_draft_api(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    section.status = Status.DRAFT
    section.updated_by = request.user
    section.save(update_fields=["status", "updated_by", "updated_at"])
    return _ok(serialize_section(section, include_cards=True))


@require_http_methods(["GET", "POST"])
@api_login_required
def section_cards_api(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    if request.method == "GET":
        return _ok([serialize_card(card) for card in section.cards.order_by("order", "id")])

    if request.dashboard_role not in {ROLE_ADMIN, ROLE_EDITOR}:
        return _error("Недостаточно прав.", 403)
    data = _body(request)
    item = get_card_type(data.get("card_type"))
    if item is None:
        return _error("Укажите корректный card_type.", 400)
    if item.section_code != section.section_type:
        return _error("Этот тип карточки не принадлежит секции.", 400)
    card = Card(
        section=section,
        card_type=item.code,
        order=data.get("order", next_card_order(section)),
        created_by=request.user,
        updated_by=request.user,
    )
    try:
        _apply(card, data, CARD_FIELDS)
    except ApiError as exc:
        return _error(exc.message, exc.status, exc.errors)
    return _ok(serialize_card(card), 201)


@require_http_methods(["POST"])
@api_editor_required
def section_cards_reorder_api(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    data = _body(request)
    try:
        reorder_cards(section, data.get("ids", []))
    except ValidationError as exc:
        return _error("Не удалось изменить порядок.", 400, _format_validation(exc))
    return _ok({"reordered": True})


# ---------------------------------------------------------------------------
# Cards
# ---------------------------------------------------------------------------

@require_http_methods(["GET", "POST"])
@api_login_required
def cards_collection(request):
    if request.method == "GET":
        queryset = Card.objects.select_related("section").order_by("section_id", "order", "id")
        section_id = request.GET.get("section")
        if section_id:
            queryset = queryset.filter(section_id=section_id)
        card_type = request.GET.get("card_type")
        if card_type:
            queryset = queryset.filter(card_type=card_type)
        status = request.GET.get("status")
        if status in {Status.DRAFT, Status.PUBLISHED}:
            queryset = queryset.filter(status=status)
        query = request.GET.get("q", "").strip()
        if query:
            queryset = queryset.filter(Q(title__icontains=query) | Q(subtitle__icontains=query))
        return _ok([serialize_card(card) for card in queryset])

    if request.dashboard_role not in {ROLE_ADMIN, ROLE_EDITOR}:
        return _error("Недостаточно прав.", 403)
    data = _body(request)
    if not data.get("section_id"):
        return _error("Укажите section_id.", 400)
    section = get_object_or_404(Section, pk=data["section_id"])
    item = get_card_type(data.get("card_type"))
    if item is None:
        return _error("Укажите корректный card_type.", 400)
    if item.section_code != section.section_type:
        return _error("Этот тип карточки не принадлежит секции.", 400)
    card = Card(
        section=section,
        card_type=item.code,
        order=data.get("order", next_card_order(section)),
        created_by=request.user,
        updated_by=request.user,
    )
    try:
        _apply(card, data, CARD_FIELDS)
    except ApiError as exc:
        return _error(exc.message, exc.status, exc.errors)
    return _ok(serialize_card(card), 201)


@require_http_methods(["POST"])
@api_editor_required
def cards_reorder_api(request):
    data = _body(request)
    if not data.get("section_id"):
        return _error("Укажите section_id.", 400)
    section = get_object_or_404(Section, pk=data["section_id"])
    try:
        reorder_cards(section, data.get("ids", []))
    except ValidationError as exc:
        return _error("Не удалось изменить порядок карточек.", 400, _format_validation(exc))
    return _ok({"reordered": True})


@require_http_methods(["GET", "PATCH", "DELETE"])
@api_login_required
def card_detail(request, card_id):
    card = get_object_or_404(Card, pk=card_id)
    if request.method == "GET":
        return _ok(serialize_card(card))
    if request.method == "PATCH":
        if request.dashboard_role not in {ROLE_ADMIN, ROLE_EDITOR}:
            return _error("Недостаточно прав.", 403)
        data = _body(request)
        if data.get("section_id"):
            section = get_object_or_404(Section, pk=data["section_id"])
            card.section = section
        if data.get("card_type"):
            item = get_card_type(data["card_type"])
            if item is None:
                return _error("Неизвестный card_type.", 400)
            card.card_type = item.code
        try:
            _apply(card, data, CARD_FIELDS)
        except ApiError as exc:
            return _error(exc.message, exc.status, exc.errors)
        card.updated_by = request.user
        card.save()
        return _ok(serialize_card(card))
    if not can_delete_object(request.user, card):
        return _error("Недостаточно прав для удаления карточки.", 403)
    card.delete()
    return _ok({"deleted": True, "id": card_id})


@require_http_methods(["POST"])
@api_editor_required
def card_publish_api(request, card_id):
    card = get_object_or_404(Card, pk=card_id)
    try:
        publish_card(card, request.user)
    except ValidationError as exc:
        return _error("Публикация невозможна.", 400, _format_validation(exc))
    return _ok(serialize_card(card))


@require_http_methods(["POST"])
@api_editor_required
def card_draft_api(request, card_id):
    card = get_object_or_404(Card, pk=card_id)
    card.status = Status.DRAFT
    card.updated_by = request.user
    card.save(update_fields=["status", "updated_by", "updated_at"])
    return _ok(serialize_card(card))


# ---------------------------------------------------------------------------
# PageSection
# ---------------------------------------------------------------------------

@require_http_methods(["GET", "POST"])
@api_login_required
def page_sections_collection(request):
    if request.method == "GET":
        queryset = PageSection.objects.select_related("page", "section").order_by("page__order", "order", "id")
        page_id = request.GET.get("page")
        if page_id:
            queryset = queryset.filter(page_id=page_id)
        return _ok([serialize_placement(item) for item in queryset])

    if request.dashboard_role not in {ROLE_ADMIN, ROLE_EDITOR}:
        return _error("Недостаточно прав.", 403)
    data = _body(request)
    page = get_object_or_404(Page, pk=data.get("page_id"))
    section = get_object_or_404(Section, pk=data.get("section_id"), is_repeatable=True)
    _valid_status(data.get("status"))
    if "overrides" in data and not isinstance(data["overrides"], dict):
        return _error("overrides должен быть JSON-объектом.", 400)
    try:
        placement, created = attach_section(page, section, order=data.get("order"), user=request.user)
    except ValidationError as exc:
        return _error("Не удалось привязать секцию.", 400, _format_validation(exc))
    if "is_visible" in data:
        placement.is_visible = bool(data["is_visible"])
    if "overrides" in data:
        placement.overrides = data["overrides"] or {}
    if "status" in data:
        placement.status = data["status"]
    placement.save()
    return _ok(serialize_placement(placement), 201 if created else 200)


@require_http_methods(["GET", "PATCH", "DELETE"])
@api_login_required
def page_section_detail(request, placement_id):
    placement = get_object_or_404(PageSection, pk=placement_id)
    if request.method == "GET":
        return _ok(serialize_placement(placement))
    if request.method == "PATCH":
        if request.dashboard_role not in {ROLE_ADMIN, ROLE_EDITOR}:
            return _error("Недостаточно прав.", 403)
        data = _body(request)
        _valid_status(data.get("status"))
        try:
            _apply(placement, data, PLACEMENT_FIELDS)
        except ApiError as exc:
            return _error(exc.message, exc.status, exc.errors)
        placement.updated_by = request.user
        placement.save()
        return _ok(serialize_placement(placement))
    if request.dashboard_role not in {ROLE_ADMIN, ROLE_EDITOR}:
        return _error("Недостаточно прав.", 403)
    placement.delete()
    return _ok({"deleted": True, "id": placement_id})


@require_http_methods(["POST"])
@api_editor_required
def page_section_publish_api(request, placement_id):
    placement = get_object_or_404(PageSection, pk=placement_id)
    try:
        publish_placement(placement, request.user)
    except ValidationError as exc:
        return _error("Публикация привязки невозможна.", 400, _format_validation(exc))
    return _ok(serialize_placement(placement))


@require_http_methods(["POST"])
@api_editor_required
def page_section_draft_api(request, placement_id):
    placement = get_object_or_404(PageSection, pk=placement_id)
    draft_placement(placement, request.user)
    return _ok(serialize_placement(placement))


@require_http_methods(["POST"])
@api_editor_required
def page_sections_reorder_collection(request):
    data = _body(request)
    page = get_object_or_404(Page, pk=data.get("page_id"))
    try:
        reorder_page_items(page, data.get("items", []))
    except ValidationError as exc:
        return _error("Не удалось изменить порядок.", 400, _format_validation(exc))
    return _ok({"reordered": True})


# ---------------------------------------------------------------------------
# Media
# ---------------------------------------------------------------------------

@require_http_methods(["GET", "POST"])
@api_login_required
def media_collection(request):
    if request.method == "GET":
        queryset = MediaAsset.objects.all()
        query = request.GET.get("q", "").strip()
        if query:
            queryset = queryset.filter(Q(title__icontains=query) | Q(alt__icontains=query) | Q(folder__icontains=query))
        return _ok([serialize_media(asset) for asset in queryset])
    if request.dashboard_role not in {ROLE_ADMIN, ROLE_EDITOR}:
        return _error("Недостаточно прав.", 403)
    title = (request.POST.get("title") or "").strip()
    file = request.FILES.get("file")
    if not title or not file:
        return _error("Нужны поля title и file (multipart/form-data).", 400)
    asset = MediaAsset(
        title=title, file=file,
        kind=request.POST.get("kind", MediaAsset.Kind.IMAGE),
        alt=request.POST.get("alt", ""), caption=request.POST.get("caption", ""),
        folder=request.POST.get("folder", "Общие"),
        created_by=request.user, updated_by=request.user,
    )
    try:
        asset.full_clean()
        asset.save()
    except ValidationError as exc:
        return _error("Проверьте файл.", 400, _format_validation(exc))
    return _ok(serialize_media(asset), 201)


@require_http_methods(["DELETE"])
@api_admin_required
def media_detail(request, asset_id):
    asset = get_object_or_404(MediaAsset, pk=asset_id)
    references = asset.pages.count() + asset.sections.count() + asset.section_backgrounds.count() + asset.cards.count()
    if references:
        return _error("Файл используется в контенте.", 409)
    asset.file.delete(save=False)
    asset.delete()
    return _ok({"deleted": True, "id": asset_id})
