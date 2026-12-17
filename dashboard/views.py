"""Dashboard views: a hierarchical Page → Section → Card editor."""

from __future__ import annotations

import json

from django.contrib import messages
from django.contrib.auth import (
    get_user_model,
    login as auth_login,
    logout as auth_logout,
    update_session_auth_hash,
)
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .content_schema import (
    card_types_for_section,
    get_card_type,
    get_section_type,
    section_types_for_page,
    shared_section_types,
)
from .forms import (
    CardForm,
    CardTypeForm,
    DashboardAuthenticationForm,
    DashboardPasswordChangeForm,
    DashboardSetPasswordForm,
    DashboardUserCreateForm,
    DashboardUserEditForm,
    InquiryUpdateForm,
    MediaAssetForm,
    MenuItemForm,
    PageForm,
    PageSearchForm,
    PageSectionForm,
    SectionForm,
    SectionTypeForm,
    SharedSectionAttachForm,
)
from .models import Card, MediaAsset, MenuItem, Page, PageSection, Section, Status
from .permissions import (
    ROLE_ADMIN,
    ROLE_EDITOR,
    ROLE_LABELS,
    admin_required,
    can_delete_object,
    can_edit,
    can_publish,
    dashboard_context,
    dashboard_required,
    editor_required,
    role_for_user,
)
from .services import (
    attach_section,
    next_card_order,
    next_order_for_page,
    page_section_items,
    page_stats,
    publish_card,
    publish_page,
    publish_placement,
    publish_section,
    draft_placement,
    reorder_cards,
    reorder_menu_items,
    reorder_page_items,
    search_pages,
    toggle_card_visibility,
    toggle_section_visibility,
)


def _ctx(request, **kwargs):
    context = dashboard_context(request)
    context.update(kwargs)
    return context


def _safe_next(request, fallback):
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return fallback


def _page_editor_url(page, section=None):
    url = reverse("dashboard:page_editor", args=[page.pk])
    if section is not None:
        url += f"?section={section.pk}"
    return url


def _static_or_url(path):
    """Resolve a stored static path or pass through an absolute URL."""
    if not path:
        return ""
    if path.startswith(("http://", "https://", "/")):
        return path
    return static(path)


def _image_url(obj):
    image = getattr(obj, "image", None)
    if image and image.file:
        return image.file.url
    return _static_or_url(getattr(obj, "image_path", ""))


def _section_image_url(section, placement=None):
    """Image URL with PageSection overrides taking precedence."""
    if placement is not None:
        override = (placement.overrides or {}).get("image_path")
        if override:
            return _static_or_url(override)
    return _image_url(section)


def _background_url(section):
    image = section.background_image
    if image and image.file:
        return image.file.url
    return _static_or_url(section.background_image_path)


def _card_payload(card):
    return {
        "obj": card,
        "image_url": _image_url(card),
        "tags": card.tag_list,
        "bullets": card.bullet_list,
        "is_visible": card.is_visible,
        "status": card.status,
    }


def _section_payload(item, public_only=False):
    section = item["section"]
    placement = item["placement"]
    effective = item["effective"]
    section_type = get_section_type(section.section_type)
    cards_query = section.cards.select_related("image").order_by("order", "id")
    if public_only:
        cards_query = cards_query.filter(status=Status.PUBLISHED, is_visible=True)
    cards = list(cards_query)
    grid_class = {
        4: "grid-4",
        5: "grid-5",
    }.get(len(cards), "grid-3")
    return {
        "obj": section,
        "placement": placement,
        "effective": effective,
        "image_url": _section_image_url(section, placement),
        "background_url": _background_url(section),
        "cards": [_card_payload(card) for card in cards],
        "kind": item["kind"],
        "type": section_type,
        "preview_group": section_type.preview_group if section_type else "grid",
        "preview_template": section_type.preview_template if section_type else "dashboard/previews/sections/grid.html",
        "grid_class": grid_class,
        "page": placement.page if placement is not None else section.page,
    }


# ---------------------------------------------------------------------------
# Overview / pages
# ---------------------------------------------------------------------------

@dashboard_required
def overview(request):
    return redirect("dashboard:page_list")


@dashboard_required
def page_list(request):
    form = PageSearchForm(request.GET or None)
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    pages = search_pages(query, status)
    context = _ctx(
        request,
        nav="pages",
        pages=pages,
        search_form=form,
        query=query,
        status=status,
        stats=page_stats(),
    )
    return render(request, "dashboard/page_list.html", context)


@editor_required
def page_create(request):
    form = PageForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        page = form.save(commit=False)
        page.created_by = request.user
        page.updated_by = request.user
        page.save()
        messages.success(request, f"Страница «{page.title}» создана.")
        return redirect("dashboard:page_editor", page_id=page.pk)
    return render(request, "dashboard/page_form.html", _ctx(
        request, nav="pages", form=form, page=None, title="Новая страница",
    ))


@editor_required
def page_edit(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    form = PageForm(request.POST or None, instance=page)
    if request.method == "POST" and form.is_valid():
        page = form.save(commit=False)
        page.updated_by = request.user
        page.save()
        messages.success(request, "Страница сохранена.")
        return redirect("dashboard:page_editor", page_id=page.pk)
    return render(request, "dashboard/page_form.html", _ctx(
        request, nav="pages", form=form, page=page, title=f"Редактирование: {page.title}",
    ))


@dashboard_required
def page_delete(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    if role_for_user(request.user) != ROLE_ADMIN:
        raise PermissionDenied("Удалять страницы может только администратор.")
    if request.method == "POST":
        title = page.title
        page.delete()
        messages.success(request, f"Страница «{title}» удалена вместе с секциями и карточками.")
        return redirect("dashboard:page_list")
    return render(request, "dashboard/confirm_delete.html", _ctx(
        request, nav="pages", object=page, title=f"Удалить страницу «{page.title}»?",
        warning="Будут удалены все уникальные секции, привязки и карточки этой страницы.",
        cancel_url=reverse("dashboard:page_editor", args=[page.pk]),
    ))


@require_POST
@editor_required
def page_publish(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    try:
        publish_page(page, request.user)
        messages.success(request, "Страница и её видимые секции опубликованы.")
    except ValidationError as exc:
        for error in exc.messages:
            messages.error(request, error)
    return redirect(_safe_next(request, reverse("dashboard:page_editor", args=[page.pk])))


@require_POST
@editor_required
def page_draft(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    page.status = Status.DRAFT
    page.updated_by = request.user
    page.save(update_fields=["status", "updated_by", "updated_at"])
    messages.info(request, "Страница переведена в черновик. Дочерние элементы сохранили свои статусы.")
    return redirect(_safe_next(request, reverse("dashboard:page_editor", args=[page.pk])))


@dashboard_required
def page_editor(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    pages = search_pages(query, status)
    items = page_section_items(page)
    for item in items:
        implementation = get_section_type(item["section"].section_type)
        item["can_delete"] = can_delete_object(request.user, item["section"])
        item["has_cards"] = bool(implementation and implementation.card_types)
        item["thumb_url"] = _section_image_url(item["section"], item["placement"]) or _background_url(item["section"])

    selected_id = request.GET.get("section")
    selected_item = None
    if selected_id:
        try:
            selected_id = int(selected_id)
        except (TypeError, ValueError):
            selected_id = None
    for item in items:
        if selected_id is not None and item["section"].pk == selected_id:
            selected_item = item
            break
    if selected_item is None and items:
        selected_item = items[0]

    cards = []
    selected_section = None
    selected_placement = None
    selected_type = None
    if selected_item:
        selected_section = selected_item["section"]
        selected_placement = selected_item["placement"]
        selected_type = get_section_type(selected_section.section_type)
        cards = selected_section.cards.select_related("image").order_by("order", "id")

    available_types = []
    for item in section_types_for_page(page.slug):
        if item.repeatable:
            attached = page.page_sections.filter(section__section_type=item.code).exists()
        else:
            attached = page.sections.filter(section_type=item.code).exists()
        available_types.append({"type": item, "attached": attached})
    available_types.sort(key=lambda entry: (entry["type"].repeatable, entry["type"].label))

    can_delete_selected = selected_section is not None and can_delete_object(request.user, selected_section)
    context = _ctx(
        request,
        nav="pages",
        page=page,
        pages=pages,
        items=items,
        selected_item=selected_item,
        selected_section=selected_section,
        selected_placement=selected_placement,
        selected_type=selected_type,
        cards=cards,
        available_types=available_types,
        can_delete_selected=can_delete_selected,
        search_form=PageSearchForm(initial={"q": query, "status": status}),
        query=query,
        status=status,
        placement_form=PageSectionForm(instance=selected_placement) if selected_placement else None,
    )
    return render(request, "dashboard/page_editor.html", context)


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------

@editor_required
def section_create(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    section_type_code = request.POST.get("section_type") or request.GET.get("type")
    section_type = get_section_type(section_type_code) if section_type_code else None
    if section_type and not (section_type.repeatable or section_type.page_slug == page.slug):
        raise PermissionDenied("Этот тип секции не принадлежит выбранной странице.")

    if section_type is None:
        if request.method == "POST":
            form = SectionTypeForm(request.POST, page=page)
            if form.is_valid():
                return redirect(f"{reverse('dashboard:section_create', args=[page.pk])}?type={form.cleaned_data['section_type']}")
        else:
            form = SectionTypeForm(page=page)
        type_rows = []
        for item in section_types_for_page(page.slug):
            if item.repeatable:
                attached = page.page_sections.filter(section__section_type=item.code).exists()
            else:
                attached = page.sections.filter(section_type=item.code).exists()
            type_rows.append({"type": item, "attached": attached})
        type_rows.sort(key=lambda row: (row["type"].repeatable, row["type"].label))
        return render(request, "dashboard/section_type_picker.html", _ctx(
            request, nav="pages", page=page, form=form,
            types=type_rows,
        ))

    # A repeatable section has one shared content record. If it already exists,
    # adding it to a page means creating a PageSection placement, not a copy.
    if section_type.repeatable:
        existing = Section.objects.filter(
            section_type=section_type.code, is_repeatable=True,
        ).first()
        if existing:
            placement, created = attach_section(page, existing, user=request.user)
            messages.success(
                request,
                "Общая секция привязана к странице." if created else "Эта общая секция уже привязана к странице.",
            )
            return redirect(_page_editor_url(page, existing))

    initial = {"order": next_order_for_page(page), "theme": section_type.theme, "layout": section_type.layout}
    form = SectionForm(
        request.POST or None,
        section_type=section_type.code,
        page=None if section_type.repeatable else page,
        initial=initial,
    )
    if request.method == "POST" and form.is_valid():
        section = form.save(commit=False)
        section.section_type = section_type.code
        section.is_repeatable = section_type.repeatable
        section.page = None if section_type.repeatable else page
        if section.order in (None, ""):
            section.order = next_order_for_page(page)
        section.created_by = request.user
        section.updated_by = request.user
        section.save()
        if section_type.repeatable:
            attach_section(page, section, user=request.user)
        messages.success(request, f"Секция {section_type.model_name} создана.")
        return redirect(_page_editor_url(page, section))
    return render(request, "dashboard/section_form.html", _ctx(
        request, nav="pages", page=page, section=None, section_type=section_type,
        form=form, is_new=True,
    ))


@editor_required
def section_edit(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    if section.is_repeatable or section.page is None:
        return redirect("dashboard:shared_section_detail", section_id=section.pk)
    page = section.page
    form = SectionForm(
        request.POST or None, instance=section,
        section_type=section.section_type, page=page,
    )
    if request.method == "POST" and form.is_valid():
        section = form.save(commit=False)
        section.updated_by = request.user
        section.save()
        messages.success(request, "Секция сохранена.")
        return redirect(_page_editor_url(page, section))
    return render(request, "dashboard/section_form.html", _ctx(
        request, nav="pages", page=page, section=section,
        section_type=get_section_type(section.section_type), form=form, is_new=False,
    ))


@dashboard_required
def section_delete(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    if not can_delete_object(request.user, section):
        raise PermissionDenied("Недостаточно прав для удаления этой секции.")
    page = section.page
    if request.method == "POST":
        title = section.title
        section.delete()
        messages.success(request, f"Секция «{title}» удалена.")
        if page:
            return redirect("dashboard:page_editor", page_id=page.pk)
        return redirect("dashboard:shared_sections")
    cancel_url = (
        reverse("dashboard:page_editor", args=[page.pk])
        if page else reverse("dashboard:shared_section_detail", args=[section.pk])
    )
    return render(request, "dashboard/confirm_delete.html", _ctx(
        request, nav="pages", object=section, title=f"Удалить секцию «{section.title}»?",
        warning="Будут удалены все карточки этой секции, а также привязки к страницам.",
        cancel_url=cancel_url,
    ))


@require_POST
@editor_required
def section_toggle(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    placement_id = request.POST.get("placement_id")
    placement = None
    if placement_id:
        placement = get_object_or_404(PageSection, pk=placement_id, section=section)
    visible = toggle_section_visibility(section, placement)
    messages.info(request, "Секция показана." if visible else "Секция скрыта.")
    return redirect(_safe_next(request, reverse("dashboard:page_editor", args=[section.page_id]) if section.page_id else reverse("dashboard:shared_sections")))


@require_POST
@editor_required
def section_publish(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    try:
        publish_section(section, request.user)
        messages.success(request, "Секция и её видимые карточки опубликованы.")
    except ValidationError as exc:
        for error in exc.messages:
            messages.error(request, error)
    fallback = reverse("dashboard:page_editor", args=[section.page_id]) if section.page_id else reverse("dashboard:shared_section_detail", args=[section.pk])
    return redirect(_safe_next(request, fallback))


@require_POST
@editor_required
def section_draft(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    section.status = Status.DRAFT
    section.updated_by = request.user
    section.save(update_fields=["status", "updated_by", "updated_at"])
    messages.info(request, "Секция переведена в черновик.")
    fallback = reverse("dashboard:page_editor", args=[section.page_id]) if section.page_id else reverse("dashboard:shared_section_detail", args=[section.pk])
    return redirect(_safe_next(request, fallback))


@require_POST
@editor_required
def section_reorder(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    try:
        payload = json.loads(request.body or "{}")
        reorder_page_items(page, payload.get("items", []))
    except (ValueError, ValidationError) as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)
    return JsonResponse({"ok": True})


@dashboard_required
def section_preview(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    placement = None
    placement_id = request.GET.get("placement")
    if placement_id:
        placement = get_object_or_404(PageSection, pk=placement_id, section=section)
    elif section.is_repeatable:
        placement = section.placements.select_related("page").first()
    item = {
        "kind": "shared" if section.is_repeatable else "unique",
        "section": section,
        "placement": placement,
        "effective": section.effective(placement),
        "order": placement.order if placement else section.order,
    }
    payload = _section_payload(item)
    return render(request, "dashboard/preview_section.html", _ctx(
        request, nav="pages", section=section, payload=payload, page=section.page or (placement.page if placement else None),
        placement=placement,
    ))


# ---------------------------------------------------------------------------
# Cards
# ---------------------------------------------------------------------------

@editor_required
def card_create(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    choices = card_types_for_section(section.section_type)
    if not choices:
        messages.error(request, "У этой секции нет типов карточек.")
        return redirect(_safe_next(request, reverse("dashboard:page_editor", args=[section.page_id]) if section.page_id else reverse("dashboard:shared_section_detail", args=[section.pk])))
    card_type_code = request.POST.get("card_type") or request.GET.get("type")
    allowed_codes = {item.code for item in choices}
    if card_type_code and card_type_code not in allowed_codes:
        raise PermissionDenied("Этот тип карточки не принадлежит секции.")
    if not card_type_code:
        if request.method == "POST":
            type_form = CardTypeForm(request.POST, section=section)
            if type_form.is_valid():
                return redirect(f"{reverse('dashboard:card_create', args=[section.pk])}?type={type_form.cleaned_data['card_type']}")
        else:
            type_form = CardTypeForm(section=section)
        if len(choices) == 1:
            return redirect(f"{reverse('dashboard:card_create', args=[section.pk])}?type={choices[0].code}")
        return render(request, "dashboard/card_type_picker.html", _ctx(
            request, nav="pages", section=section, page=section.page,
            choices=choices, form=type_form,
        ))
    card_type = next(item for item in choices if item.code == card_type_code)
    initial = {"order": next_card_order(section)}
    form = CardForm(
        request.POST or None, section=section, card_type=card_type.code, initial=initial,
    )
    if request.method == "POST" and form.is_valid():
        card = form.save(commit=False)
        card.section = section
        card.card_type = card_type.code
        if card.order in (None, ""):
            card.order = next_card_order(section)
        card.created_by = request.user
        card.updated_by = request.user
        card.save()
        messages.success(request, f"Карточка {card_type.model_name} создана.")
        if section.page_id:
            return redirect(_page_editor_url(section.page, section))
        return redirect("dashboard:shared_section_detail", section_id=section.pk)
    return render(request, "dashboard/card_form.html", _ctx(
        request, nav="pages", page=section.page, section=section,
        card_type=card_type, form=form, field_groups=form.field_groups(), card=None, is_new=True,
    ))


@editor_required
def card_edit(request, card_id):
    card = get_object_or_404(Card, pk=card_id)
    section = card.section
    form = CardForm(
        request.POST or None, instance=card, section=section, card_type=card.card_type,
    )
    if request.method == "POST" and form.is_valid():
        card = form.save(commit=False)
        card.updated_by = request.user
        card.save()
        messages.success(request, "Карточка сохранена.")
        if section.page_id:
            return redirect(_page_editor_url(section.page, section))
        return redirect("dashboard:shared_section_detail", section_id=section.pk)
    return render(request, "dashboard/card_form.html", _ctx(
        request, nav="pages", page=section.page, section=section,
        card_type=get_card_type(card.card_type), form=form, field_groups=form.field_groups(),
        card=card, is_new=False,
    ))


@dashboard_required
def card_delete(request, card_id):
    card = get_object_or_404(Card, pk=card_id)
    if not can_delete_object(request.user, card):
        raise PermissionDenied("Недостаточно прав для удаления карточки.")
    section = card.section
    if request.method == "POST":
        title = card.title
        card.delete()
        messages.success(request, f"Карточка «{title}» удалена.")
        if section.page_id:
            return redirect(_page_editor_url(section.page, section))
        return redirect("dashboard:shared_section_detail", section_id=section.pk)
    cancel_url = (
        _page_editor_url(section.page, section)
        if section.page_id else reverse("dashboard:shared_section_detail", args=[section.pk])
    )
    return render(request, "dashboard/confirm_delete.html", _ctx(
        request, nav="pages", object=card, title=f"Удалить карточку «{card.title}»?",
        warning="Карточка будет удалена без возможности восстановления.",
        cancel_url=cancel_url,
    ))


@require_POST
@editor_required
def card_toggle(request, card_id):
    card = get_object_or_404(Card, pk=card_id)
    visible = toggle_card_visibility(card)
    messages.info(request, "Карточка показана." if visible else "Карточка скрыта.")
    fallback = _page_editor_url(card.section.page, card.section) if card.section.page_id else reverse("dashboard:shared_section_detail", args=[card.section_id])
    return redirect(_safe_next(request, fallback))


@require_POST
@editor_required
def card_publish(request, card_id):
    card = get_object_or_404(Card, pk=card_id)
    try:
        publish_card(card, request.user)
        messages.success(request, "Карточка опубликована.")
    except ValidationError as exc:
        for error in exc.messages:
            messages.error(request, error)
    fallback = _page_editor_url(card.section.page, card.section) if card.section.page_id else reverse("dashboard:shared_section_detail", args=[card.section_id])
    return redirect(_safe_next(request, fallback))


@require_POST
@editor_required
def card_draft(request, card_id):
    card = get_object_or_404(Card, pk=card_id)
    card.status = Status.DRAFT
    card.updated_by = request.user
    card.save(update_fields=["status", "updated_by", "updated_at"])
    messages.info(request, "Карточка переведена в черновик.")
    fallback = _page_editor_url(card.section.page, card.section) if card.section.page_id else reverse("dashboard:shared_section_detail", args=[card.section_id])
    return redirect(_safe_next(request, fallback))


@require_POST
@editor_required
def card_reorder(request, section_id):
    section = get_object_or_404(Section, pk=section_id)
    try:
        payload = json.loads(request.body or "{}")
        reorder_cards(section, payload.get("ids", []))
    except (ValueError, ValidationError) as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)
    return JsonResponse({"ok": True})


@dashboard_required
def card_preview(request, card_id):
    card = get_object_or_404(Card, pk=card_id)
    return render(request, "dashboard/preview_card.html", _ctx(
        request, nav="pages", card=card, payload=_card_payload(card), page=card.section.page,
        section=card.section,
    ))


# ---------------------------------------------------------------------------
# Shared sections / PageSection placements
# ---------------------------------------------------------------------------

@dashboard_required
def shared_sections(request):
    sections = (
        Section.objects.filter(is_repeatable=True)
        .annotate(placement_count=Count("placements", distinct=True), card_count=Count("cards", distinct=True))
        .order_by("section_type", "title")
    )
    existing_codes = set(sections.values_list("section_type", flat=True))
    missing_types = [item for item in shared_section_types() if item.code not in existing_codes]
    return render(request, "dashboard/shared_sections.html", _ctx(
        request, nav="shared", sections=sections, missing_types=missing_types,
    ))


@editor_required
def shared_section_create(request):
    type_code = request.POST.get("section_type") or request.GET.get("type")
    section_type = get_section_type(type_code) if type_code else None
    if section_type is None or not section_type.repeatable:
        return render(request, "dashboard/shared_section_new.html", _ctx(
            request, nav="shared", types=shared_section_types(),
        ))
    initial = {"theme": section_type.theme, "layout": section_type.layout}
    form = SectionForm(request.POST or None, section_type=section_type.code, page=None, initial=initial)
    if request.method == "POST" and form.is_valid():
        section = form.save(commit=False)
        section.section_type = section_type.code
        section.is_repeatable = True
        section.page = None
        section.created_by = request.user
        section.updated_by = request.user
        section.save()
        messages.success(request, f"Общая секция {section_type.model_name} создана.")
        return redirect("dashboard:shared_section_detail", section_id=section.pk)
    return render(request, "dashboard/section_form.html", _ctx(
        request, nav="shared", page=None, section=None,
        section_type=section_type, form=form, is_new=True,
    ))


@editor_required
def shared_section_detail(request, section_id):
    section = get_object_or_404(Section, pk=section_id, is_repeatable=True)
    form = SectionForm(
        request.POST or None, instance=section,
        section_type=section.section_type, page=None,
    )
    if request.method == "POST" and form.is_valid():
        section = form.save(commit=False)
        section.updated_by = request.user
        section.save()
        messages.success(request, "Общая секция сохранена. Изменения увидят все страницы, где она привязана.")
        return redirect("dashboard:shared_section_detail", section_id=section.pk)

    placements = section.placements.select_related("page").order_by("page__order", "order", "id")
    # On the shared-section screen the section is fixed; the user chooses a page.
    shared_attach_form = SharedSectionAttachForm()
    return render(request, "dashboard/shared_section_detail.html", _ctx(
        request, nav="shared", section=section, form=form,
        placements=placements, attach_form=shared_attach_form,
        cards=section.cards.select_related("image").order_by("order", "id"),
        card_types=card_types_for_section(section.section_type),
    ))


@require_POST
@editor_required
def shared_section_attach(request, section_id):
    section = get_object_or_404(Section, pk=section_id, is_repeatable=True)
    page_id = request.POST.get("page")
    page = get_object_or_404(Page, pk=page_id)
    order = request.POST.get("order") or None
    try:
        placement, created = attach_section(page, section, order=order, user=request.user)
    except ValidationError as exc:
        for error in exc.messages:
            messages.error(request, error)
    else:
        messages.success(request, "Секция привязана к странице." if created else "Секция уже привязана к этой странице.")
    return redirect("dashboard:shared_section_detail", section_id=section.pk)


@require_POST
@editor_required
def page_section_detach(request, placement_id):
    placement = get_object_or_404(PageSection, pk=placement_id)
    page_id = placement.page_id
    section_id = placement.section_id
    title = placement.section.title
    placement.delete()
    messages.success(request, f"Секция «{title}» отвязана от страницы.")
    fallback = (
        reverse("dashboard:shared_section_detail", args=[section_id])
        if section_id
        else reverse("dashboard:page_editor", args=[page_id])
    )
    return redirect(_safe_next(request, fallback))


@require_POST
@editor_required
def page_section_toggle(request, placement_id):
    placement = get_object_or_404(PageSection, pk=placement_id)
    visible = toggle_section_visibility(placement.section, placement)
    messages.info(request, "Секция показана на странице." if visible else "Секция скрыта на странице.")
    return redirect(_safe_next(request, reverse("dashboard:page_editor", args=[placement.page_id])))


@editor_required
def placement_edit(request, placement_id):
    placement = get_object_or_404(PageSection, pk=placement_id)
    form = PageSectionForm(request.POST or None, instance=placement)
    if request.method == "POST" and form.is_valid():
        placement = form.save(commit=False)
        placement.updated_by = request.user
        placement.save()
        messages.success(request, "Привязка обновлена.")
        return redirect("dashboard:shared_section_detail", section_id=placement.section_id)
    return render(request, "dashboard/placement_form.html", _ctx(
        request, nav="shared", placement=placement, form=form,
        section=placement.section, page=placement.page,
    ))


@require_POST
@editor_required
def placement_publish(request, placement_id):
    placement = get_object_or_404(PageSection, pk=placement_id)
    try:
        publish_placement(placement, request.user)
        messages.success(request, "Привязка PageSection опубликована на странице.")
    except ValidationError as exc:
        for error in exc.messages:
            messages.error(request, error)
    fallback = reverse("dashboard:shared_section_detail", args=[placement.section_id])
    return redirect(_safe_next(request, fallback))


@require_POST
@editor_required
def placement_draft(request, placement_id):
    placement = get_object_or_404(PageSection, pk=placement_id)
    draft_placement(placement, request.user)
    messages.info(request, "Привязка PageSection переведена в черновик.")
    fallback = reverse("dashboard:shared_section_detail", args=[placement.section_id])
    return redirect(_safe_next(request, fallback))


# ---------------------------------------------------------------------------
# Media library
# ---------------------------------------------------------------------------

@dashboard_required
def media_library(request):
    query = request.GET.get("q", "").strip()
    assets = MediaAsset.objects.all()
    if query:
        assets = assets.filter(
            Q(title__icontains=query) | Q(alt__icontains=query) | Q(folder__icontains=query)
        )
    form = MediaAssetForm()
    return render(request, "dashboard/media.html", _ctx(
        request, nav="media", assets=assets, form=form, query=query,
    ))


@require_POST
@editor_required
def media_upload(request):
    form = MediaAssetForm(request.POST, request.FILES)
    if form.is_valid():
        asset = form.save(commit=False)
        asset.created_by = request.user
        asset.updated_by = request.user
        asset.save()
        messages.success(request, "Файл загружен в медиатеку.")
        return redirect("dashboard:media_library")
    query = request.GET.get("q", "").strip()
    assets = MediaAsset.objects.all()
    if query:
        assets = assets.filter(
            Q(title__icontains=query) | Q(alt__icontains=query) | Q(folder__icontains=query)
        )
    return render(request, "dashboard/media.html", _ctx(
        request, nav="media", assets=assets, form=form, query=query,
    ))


@dashboard_required
def media_delete(request, asset_id):
    asset = get_object_or_404(MediaAsset, pk=asset_id)
    if role_for_user(request.user) != ROLE_ADMIN:
        raise PermissionDenied("Удалять медиафайлы может только администратор.")
    references = asset.pages.count() + asset.sections.count() + asset.section_backgrounds.count() + asset.cards.count()
    if references:
        messages.error(request, "Файл используется в контенте. Сначала замените его в секциях и карточках.")
        return redirect("dashboard:media_library")
    if request.method == "POST":
        asset.file.delete(save=False)
        asset.delete()
        messages.success(request, "Файл удалён из медиатеки.")
        return redirect("dashboard:media_library")
    return render(request, "dashboard/confirm_delete.html", _ctx(
        request, nav="media", object=asset, title=f"Удалить файл «{asset.title}»?",
        warning="Файл будет удалён из хранилища. Это действие необратимо.",
        cancel_url=reverse("dashboard:media_library"),
    ))


# ---------------------------------------------------------------------------
# Previews
# ---------------------------------------------------------------------------

@dashboard_required
def preview_page(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    items = page_section_items(page)
    sections = [_section_payload(item) for item in items]
    pages = Page.objects.order_by("order", "id")
    return render(request, "dashboard/preview_page.html", _ctx(
        request, nav="pages", page=page, sections=sections, pages=pages,
        preview_url=page.path,
    ))


@dashboard_required
def api_docs(request):
    return render(request, "dashboard/api_docs.html", _ctx(request, nav="api"))


# ---------------------------------------------------------------------------
# Custom authentication
# ---------------------------------------------------------------------------

@require_http_methods(["GET", "POST"])
def login_view(request):
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    safe_next = (
        url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        )
        if next_url else False
    )
    if request.user.is_authenticated:
        return redirect(next_url if safe_next else "dashboard:overview")
    form = DashboardAuthenticationForm(request, data=request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            auth_login(request, form.get_user())
            messages.success(request, "Вы вошли в Dashboard.")
            return redirect(next_url if safe_next else "dashboard:overview")
    return render(request, "dashboard/auth/login.html", {
        "form": form,
        "next": next_url if safe_next else "",
    })


@require_POST
def logout_view(request):
    auth_logout(request)
    messages.info(request, "Вы вышли из Dashboard.")
    return redirect("login")


# ---------------------------------------------------------------------------
# Users and account settings
# ---------------------------------------------------------------------------

def _active_admin_ids():
    User = get_user_model()
    superusers = set(
        User.objects.filter(is_superuser=True, is_active=True).values_list("pk", flat=True)
    )
    admins = set(
        User.objects.filter(groups__name=ROLE_ADMIN, is_active=True).values_list("pk", flat=True)
    )
    return superusers | admins


@admin_required
def user_list(request):
    User = get_user_model()
    query = request.GET.get("q", "").strip()
    accounts = User.objects.prefetch_related("groups").order_by("username")
    if query:
        accounts = accounts.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
        )
    rows = []
    for account in accounts:
        role = role_for_user(account)
        rows.append({
            "account": account,
            "role": role,
            "role_label": ROLE_LABELS.get(role, "Нет роли"),
            "is_self": account.pk == request.user.pk,
        })
    return render(request, "dashboard/user_list.html", _ctx(
        request, nav="users", user_rows=rows, query=query,
    ))


@admin_required
def user_create(request):
    form = DashboardUserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        account = form.save()
        messages.success(request, f"Пользователь «{account.username}» создан.")
        return redirect("dashboard:user_list")
    return render(request, "dashboard/user_form.html", _ctx(
        request, nav="users", form=form, title="Новый пользователь",
        is_new=True, target_user=None,
    ))


@admin_required
def user_edit(request, user_id):
    account = get_object_or_404(get_user_model(), pk=user_id)
    form = DashboardUserEditForm(
        request.POST or None, instance=account, current_user=request.user,
    )
    if request.method == "POST" and form.is_valid():
        account = form.save()
        messages.success(request, f"Пользователь «{account.username}» сохранён.")
        return redirect("dashboard:user_list")
    return render(request, "dashboard/user_form.html", _ctx(
        request, nav="users", form=form, title=f"Пользователь: {account.username}",
        is_new=False, target_user=account,
    ))


@admin_required
def user_delete(request, user_id):
    account = get_object_or_404(get_user_model(), pk=user_id)
    if account.pk == request.user.pk:
        messages.error(request, "Нельзя удалить собственную учётную запись.")
        return redirect("dashboard:user_list")
    if account.is_superuser and not request.user.is_superuser:
        messages.error(request, "Удалить суперпользователя может только суперпользователь.")
        return redirect("dashboard:user_list")
    active_admins = _active_admin_ids()
    if account.pk in active_admins and not (active_admins - {account.pk}):
        messages.error(request, "Нельзя удалить последнего администратора системы.")
        return redirect("dashboard:user_list")
    if request.method == "POST":
        username = account.username
        account.delete()
        messages.success(request, f"Пользователь «{username}» удалён.")
        return redirect("dashboard:user_list")
    return render(request, "dashboard/confirm_delete.html", _ctx(
        request, nav="users", object=account,
        title=f"Удалить пользователя «{account.username}»?",
        warning="Учётная запись будет удалена. Пользователь больше не сможет войти в Dashboard.",
        cancel_url=reverse("dashboard:user_list"),
    ))


@admin_required
def user_password(request, user_id):
    account = get_object_or_404(get_user_model(), pk=user_id)
    form = DashboardSetPasswordForm(account, request.POST or None)
    if request.method == "POST" and form.is_valid():
        account = form.save()
        if account.pk == request.user.pk:
            update_session_auth_hash(request, account)
        messages.success(request, f"Пароль пользователя «{account.username}» изменён.")
        return redirect("dashboard:user_list")
    return render(request, "dashboard/user_password.html", _ctx(
        request, nav="users", form=form, account=account,
        is_self=account.pk == request.user.pk,
    ))


@dashboard_required
def account_password(request):
    form = DashboardPasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        account = form.save()
        update_session_auth_hash(request, account)
        messages.success(request, "Ваш пароль изменён.")
        return redirect("dashboard:overview")
    return render(request, "dashboard/account_password.html", _ctx(
        request, nav="account", form=form,
    ))





# ---------------------------------------------------------------------------
# Inquiries (site requests)
# ---------------------------------------------------------------------------

INQUIRY_FORM_LABELS = {
    "trip-request": "Форма «Подобрать программу»",
    "contact-request": "Форма на странице контактов",
}


@editor_required
def inquiry_list(request):
    from website.models import Inquiry

    query = request.GET.get("q", "").strip()
    selected_status = request.GET.get("status", "").strip()
    selected_form = request.GET.get("form_name", "").strip()
    inquiries = Inquiry.objects.all().order_by("-created_at")
    if query:
        inquiries = inquiries.filter(
            Q(name__icontains=query)
            | Q(phone__icontains=query)
            | Q(email__icontains=query)
            | Q(comment__icontains=query)
            | Q(program__icontains=query)
            | Q(format__icontains=query)
        )
    if selected_status in dict(Inquiry.Status.choices):
        inquiries = inquiries.filter(status=selected_status)
    if selected_form in INQUIRY_FORM_LABELS:
        inquiries = inquiries.filter(form_name=selected_form)

    status_counts = {key: 0 for key, _ in Inquiry.Status.choices}
    for row in Inquiry.objects.values("status").annotate(count=Count("id")):
        if row["status"] in status_counts:
            status_counts[row["status"]] = row["count"]
    rows = [
        {"inquiry": inquiry, "form_label": INQUIRY_FORM_LABELS.get(inquiry.form_name, inquiry.form_name)}
        for inquiry in inquiries
    ]
    return render(request, "dashboard/inquiries_list.html", _ctx(
        request, nav="inquiries", rows=rows, query=query,
        selected_status=selected_status, selected_form=selected_form,
        status_counts=status_counts, status_choices=Inquiry.Status.choices,
        form_choices=INQUIRY_FORM_LABELS.items(),
        total_count=sum(status_counts.values()),
    ))


@editor_required
def inquiry_detail(request, inquiry_id):
    from website.models import Inquiry

    inquiry = get_object_or_404(Inquiry, pk=inquiry_id)
    if not inquiry.is_read:
        inquiry.is_read = True
        inquiry.save(update_fields=["is_read"])
    form = InquiryUpdateForm(request.POST or None, instance=inquiry)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Заявка обновлена.")
        return redirect("dashboard:inquiry_detail", inquiry_id=inquiry.pk)
    return render(request, "dashboard/inquiry_detail.html", _ctx(
        request, nav="inquiries", inquiry=inquiry, form=form,
        form_label=INQUIRY_FORM_LABELS.get(inquiry.form_name, inquiry.form_name),
    ))


@dashboard_required
def inquiry_delete(request, inquiry_id):
    from website.models import Inquiry

    if role_for_user(request.user) != ROLE_ADMIN:
        raise PermissionDenied("Удалять заявки может только администратор.")
    inquiry = get_object_or_404(Inquiry, pk=inquiry_id)
    if request.method == "POST":
        name = inquiry.name
        inquiry.delete()
        messages.success(request, f"Заявка «{name}» удалена.")
        return redirect(_safe_next(request, reverse("dashboard:inquiry_list")))
    return render(request, "dashboard/confirm_delete.html", _ctx(
        request, nav="inquiries", object=inquiry,
        title=f"Удалить заявку №{inquiry.pk} — {inquiry.name}?",
        warning="Заявка будет удалена без возможности восстановления.",
        cancel_url=reverse("dashboard:inquiry_detail", args=[inquiry.pk]),
    ))


@editor_required
def menu_list(request):
    items = MenuItem.objects.all().order_by("order", "id")
    return render(request, "dashboard/menu_list.html", _ctx(
        request, nav="menu", items=items,
    ))


@editor_required
def menu_create(request):
    form = MenuItemForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.created_by = request.user
        item.updated_by = request.user
        item.save()
        messages.success(request, f"Пункт меню «{item.label}» добавлен.")
        return redirect("dashboard:menu_list")
    return render(request, "dashboard/menu_form.html", _ctx(
        request, nav="menu", form=form, item=None, title="Новый пункт меню",
    ))


@editor_required
def menu_edit(request, item_id):
    item = get_object_or_404(MenuItem, pk=item_id)
    form = MenuItemForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.updated_by = request.user
        item.save()
        messages.success(request, f"Пункт меню «{item.label}» сохранён.")
        return redirect("dashboard:menu_list")
    return render(request, "dashboard/menu_form.html", _ctx(
        request, nav="menu", form=form, item=item, title=f"Пункт меню: {item.label}",
    ))


@editor_required
def menu_delete(request, item_id):
    item = get_object_or_404(MenuItem, pk=item_id)
    if request.method == "POST":
        label = item.label
        item.delete()
        messages.success(request, f"Пункт меню «{label}» удалён.")
        return redirect("dashboard:menu_list")
    return render(request, "dashboard/confirm_delete.html", _ctx(
        request, nav="menu", object=item,
        title=f"Удалить пункт меню «{item.label}»?",
        warning="Ссылка исчезнет из шапки и мобильного меню сайта.",
        cancel_url=reverse("dashboard:menu_list"),
    ))


@require_POST
@editor_required
def menu_toggle(request, item_id):
    item = get_object_or_404(MenuItem, pk=item_id)
    item.is_visible = not item.is_visible
    item.updated_by = request.user
    item.save(update_fields=["is_visible", "updated_by", "updated_at"])
    messages.info(request, "Пункт меню показан." if item.is_visible else "Пункт меню скрыт.")
    return redirect(_safe_next(request, reverse("dashboard:menu_list")))


@require_POST
@editor_required
def menu_reorder(request):
    try:
        payload = json.loads(request.body or "{}")
        reorder_menu_items(payload.get("ids", []))
    except (ValueError, ValidationError) as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)
    return JsonResponse({"ok": True})


@require_POST
@dashboard_required
def inquiry_bulk_delete(request):
    from website.models import Inquiry

    if role_for_user(request.user) != ROLE_ADMIN:
        raise PermissionDenied("Удалять заявки может только администратор.")
    raw_ids = request.POST.getlist("ids")
    try:
        ids = [int(value) for value in raw_ids]
    except (TypeError, ValueError):
        messages.error(request, "Некорректный список выбранных заявок.")
        return redirect(_safe_next(request, reverse("dashboard:inquiry_list")))
    if not ids:
        messages.error(request, "Выберите хотя бы одну заявку для удаления.")
        return redirect(_safe_next(request, reverse("dashboard:inquiry_list")))
    queryset = Inquiry.objects.filter(pk__in=ids)
    count = queryset.count()
    if count:
        queryset.delete()
        messages.success(request, f"Удалено заявок: {count}.")
    else:
        messages.warning(request, "Выбранные заявки не найдены — возможно, они уже удалены.")
    return redirect(_safe_next(request, reverse("dashboard:inquiry_list")))
