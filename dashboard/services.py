"""Domain services for the Page → Section → Card hierarchy."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Max, Q

from .models import Card, Page, PageSection, Section, Status


def next_order_for_page(page: Page) -> int:
    unique_max = page.sections.filter(is_repeatable=False).aggregate(value=Max("order"))["value"] or 0
    shared_max = page.page_sections.aggregate(value=Max("order"))["value"] or 0
    return max(unique_max, shared_max) + 1


def next_card_order(section: Section) -> int:
    value = section.cards.aggregate(value=Max("order"))["value"] or 0
    return value + 1


def page_section_items(page: Page):
    """Merge unique sections and PageSection placements into one ordered list.

    Both kinds share the same ``order`` namespace for a page.  That is what lets
    the dashboard show one drag-and-drop list while the database keeps unique
    sections and repeatable placements in their correct tables.
    """
    items = []
    for section in page.sections.filter(is_repeatable=False).prefetch_related("cards"):
        items.append({
            "kind": "unique",
            "id": section.pk,
            "section": section,
            "placement": None,
            "order": section.order,
            "effective": section.effective(),
            "card_count": len(list(section.cards.all())),
        })
    placements = page.page_sections.select_related("section").prefetch_related("section__cards")
    for placement in placements:
        section = placement.section
        items.append({
            "kind": "shared",
            "id": placement.pk,
            "section": section,
            "placement": placement,
            "order": placement.order,
            "effective": placement.effective(),
            "card_count": len(list(section.cards.all())),
        })
    items.sort(key=lambda item: (item["order"], item["kind"] != "unique", item["id"]))
    return items


def _normalise_order_items(page: Page, items):
    current_unique = set(
        page.sections.filter(is_repeatable=False).values_list("pk", flat=True)
    )
    current_shared = set(page.page_sections.values_list("pk", flat=True))
    seen_unique, seen_shared = set(), set()
    normalised = []
    for raw in items or []:
        kind = raw.get("kind")
        try:
            object_id = int(raw.get("id"))
        except (TypeError, ValueError):
            raise ValidationError("Некорректный идентификатор в порядке секций.")
        if kind == "unique":
            if object_id not in current_unique or object_id in seen_unique:
                raise ValidationError("Секция не принадлежит этой странице или повторяется в списке.")
            seen_unique.add(object_id)
        elif kind == "shared":
            if object_id not in current_shared or object_id in seen_shared:
                raise ValidationError("Привязка не принадлежит этой странице или повторяется в списке.")
            seen_shared.add(object_id)
        else:
            raise ValidationError("Неизвестный тип элемента порядка.")
        normalised.append((kind, object_id))
    if seen_unique != current_unique or seen_shared != current_shared:
        raise ValidationError("Порядок должен содержать все секции страницы без пропусков.")
    return normalised


@transaction.atomic
def reorder_page_items(page: Page, items) -> None:
    normalised = _normalise_order_items(page, items)
    for index, (kind, object_id) in enumerate(normalised):
        if kind == "unique":
            Section.objects.filter(pk=object_id, page=page, is_repeatable=False).update(order=index)
        else:
            PageSection.objects.filter(pk=object_id, page=page).update(order=index)


@transaction.atomic
def reorder_pages(ids) -> None:
    """Set the global page order from a list of page ids.

    Any pages that are not mentioned in ``ids`` keep their relative order and
    are appended after the explicitly ordered pages.  This makes the endpoint
    convenient for drag-and-drop while still keeping every page in a stable,
    collision-free order.
    """
    try:
        ordered = [int(value) for value in ids]
    except (TypeError, ValueError):
        raise ValidationError("Некорректный список страниц.")
    if len(ordered) != len(set(ordered)):
        raise ValidationError("Список страниц содержит повторяющиеся id.")
    existing = set(Page.objects.values_list("pk", flat=True))
    if not set(ordered).issubset(existing):
        raise ValidationError("Одна из страниц не найдена.")
    for index, page_id in enumerate(ordered):
        Page.objects.filter(pk=page_id).update(order=index)
    rest = Page.objects.exclude(pk__in=ordered).order_by("order", "id")
    for offset, page in enumerate(rest, start=len(ordered)):
        Page.objects.filter(pk=page.pk).update(order=offset)


@transaction.atomic
def reorder_cards(section: Section, ids) -> None:
    current = set(section.cards.values_list("pk", flat=True))
    try:
        ordered = [int(value) for value in ids]
    except (TypeError, ValueError):
        raise ValidationError("Некорректный список карточек.")
    if len(ordered) != len(set(ordered)) or set(ordered) != current:
        raise ValidationError("Порядок должен содержать все карточки секции без пропусков.")
    for index, card_id in enumerate(ordered):
        Card.objects.filter(pk=card_id, section=section).update(order=index)


@transaction.atomic
def attach_section(page: Page, section: Section, *, order=None, user=None):
    if not section.is_repeatable:
        raise ValidationError("Через PageSection можно привязывать только общие (repeatable) секции.")
    if section.page_id:
        raise ValidationError("У общей секции не должно быть собственной страницы.")
    existing = PageSection.objects.filter(page=page, section=section).first()
    if existing:
        return existing, False
    placement = PageSection.objects.create(
        page=page,
        section=section,
        order=next_order_for_page(page) if order is None else order,
        is_visible=True,
        status=section.status,
        created_by=user,
        updated_by=user,
    )
    return placement, True


@transaction.atomic
def detach_section(placement: PageSection) -> None:
    placement.delete()


@transaction.atomic
def publish_page(page: Page, user=None):
    errors = list(page.publish_errors())
    for item in page_section_items(page):
        section = item["section"]
        errors.extend(f"{section.model_name}: {error}" for error in section.publish_errors())
    if errors:
        raise ValidationError(errors)
    page.status = Status.PUBLISHED
    page.updated_by = user
    page.save(update_fields=["status", "updated_by", "updated_at"])
    for section in page.sections.filter(is_repeatable=False):
        _publish_section_rows(section, user)
    for placement in page.page_sections.select_related("section"):
        placement.status = Status.PUBLISHED
        placement.updated_by = user
        placement.save(update_fields=["status", "updated_by", "updated_at"])
        _publish_section_rows(placement.section, user)
    return page


@transaction.atomic
def _publish_section_rows(section: Section, user=None, *, force_status=True):
    if force_status:
        section.status = Status.PUBLISHED
        section.updated_by = user
        section.save(update_fields=["status", "updated_by", "updated_at"])
    section.cards.filter(is_visible=True).update(status=Status.PUBLISHED, updated_by=user)


@transaction.atomic
def publish_section(section: Section, user=None):
    errors = section.publish_errors()
    if errors:
        raise ValidationError(errors)
    for card in section.cards.all():
        card_errors = card.publish_errors()
        if card_errors:
            raise ValidationError([f"{card.model_name}: {error}" for error in card_errors])
    _publish_section_rows(section, user)
    return section


@transaction.atomic
def publish_placement(placement: PageSection, user=None):
    """Publish one PageSection placement without touching other pages.

    The shared Section itself is global content, so it must already be
    published.  The placement controls only whether the section appears on this
    particular page.
    """
    errors = list(placement.publish_errors())
    if placement.section_id:
        errors.extend(placement.section.publish_errors())
        if placement.section.status != Status.PUBLISHED:
            errors.append("Сначала опубликуйте общую секцию.")
    if errors:
        raise ValidationError(errors)
    placement.status = Status.PUBLISHED
    placement.updated_by = user
    placement.save(update_fields=["status", "updated_by", "updated_at"])
    return placement


@transaction.atomic
def draft_placement(placement: PageSection, user=None):
    placement.status = Status.DRAFT
    placement.updated_by = user
    placement.save(update_fields=["status", "updated_by", "updated_at"])
    return placement


@transaction.atomic
def publish_card(card: Card, user=None):
    errors = card.publish_errors()
    if errors:
        raise ValidationError(errors)
    card.status = Status.PUBLISHED
    card.updated_by = user
    card.save(update_fields=["status", "updated_by", "updated_at"])
    return card


@transaction.atomic
def toggle_section_visibility(section: Section, placement: PageSection | None = None):
    if placement is not None:
        placement.is_visible = not placement.is_visible
        placement.save(update_fields=["is_visible", "updated_at"])
        return placement.is_visible
    section.is_visible = not section.is_visible
    section.save(update_fields=["is_visible", "updated_at"])
    return section.is_visible


@transaction.atomic
def toggle_card_visibility(card: Card):
    card.is_visible = not card.is_visible
    card.save(update_fields=["is_visible", "updated_at"])
    return card.is_visible


@transaction.atomic
def reorder_menu_items(ids) -> None:
    from .models import MenuItem

    try:
        ordered = [int(value) for value in ids]
    except (TypeError, ValueError):
        raise ValidationError("Некорректный список пунктов меню.")
    current = set(MenuItem.objects.values_list("pk", flat=True))
    if len(ordered) != len(set(ordered)) or set(ordered) != current:
        raise ValidationError("Порядок должен содержать все пункты меню без пропусков.")
    for index, item_id in enumerate(ordered):
        MenuItem.objects.filter(pk=item_id).update(order=index)


def page_stats():
    return {
        "pages": Page.objects.count(),
        "published_pages": Page.objects.filter(status=Status.PUBLISHED).count(),
        "sections": Section.objects.count(),
        "shared_sections": Section.objects.filter(is_repeatable=True).count(),
        "cards": Card.objects.count(),
        "drafts": (
            Page.objects.filter(status=Status.DRAFT).count()
            + Section.objects.filter(status=Status.DRAFT).count()
            + Card.objects.filter(status=Status.DRAFT).count()
        ),
    }


def search_pages(query="", status=""):
    pages = Page.objects.annotate(
        section_count=Count("sections", filter=Q(sections__is_repeatable=False), distinct=True),
        placement_count=Count("page_sections", distinct=True),
    )
    if query:
        pages = pages.filter(
            Q(title__icontains=query) | Q(slug__icontains=query) | Q(path__icontains=query)
        )
    if status in {Status.DRAFT, Status.PUBLISHED}:
        pages = pages.filter(status=status)
    return pages.order_by("order", "id")
