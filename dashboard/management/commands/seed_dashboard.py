"""Seed the dashboard with the real bp15.ru content.

The command is idempotent: pages, sections, shared sections, placements and
cards are matched by their natural keys and updated in place.  Run it after
``migrate``::

    python manage.py seed_dashboard
    python manage.py seed_dashboard --user admin
    python manage.py seed_dashboard --reset
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Max

from dashboard.models import Card, MenuItem, Page, PageSection, Section, Status
from dashboard.seed_data import (
    CARD_FIELDS,
    MENU_ITEMS,
    PAGES,
    PLACEMENTS,
    SECTIONS,
    SHARED_SECTIONS,
    card_defaults,
    section_defaults,
)


class Command(BaseCommand):
    help = "Заполняет контент-панель реальным контентом bp15.ru (идемпотентно)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--user",
            default=None,
            help="Username to store in created_by/updated_by.",
        )
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing Page/Section/PageSection/Card before seeding.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        user = None
        if options["user"]:
            User = get_user_model()
            try:
                user = User.objects.get(username=options["user"])
            except User.DoesNotExist:
                self.stderr.write(f"User {options['user']} not found.")
                return

        if options["reset"]:
            PageSection.objects.all().delete()
            Card.objects.all().delete()
            Section.objects.all().delete()
            Page.objects.all().delete()
            MenuItem.objects.all().delete()
            self.stdout.write("Existing content removed (--reset).")

        pages = {}
        for data in PAGES:
            page, created = Page.objects.update_or_create(
                slug=data["slug"],
                defaults={
                    "title": data["title"],
                    "path": data["path"],
                    "nav_label": data.get("nav_label", data["title"]),
                    "description": data.get("description", ""),
                    "seo_title": data.get("seo_title", ""),
                    "seo_description": data.get("seo_description", ""),
                    "og_image_path": data.get("og_image_path", ""),
                    "status": Status.PUBLISHED,
                    "is_visible": True,
                    "order": data.get("order", 0),
                    "updated_by": user,
                },
            )
            if created:
                page.created_by = user
                page.save(update_fields=["created_by"])
            pages[page.slug] = page
        self.stdout.write(f"Pages: {len(pages)}")

        shared_sections = {}
        for data in SHARED_SECTIONS:
            defaults = section_defaults(data)
            defaults["updated_by"] = user
            section, created = Section.objects.update_or_create(
                section_type=data["section_type"],
                is_repeatable=True,
                defaults={**defaults, "page": None},
            )
            if created:
                section.created_by = user
            section.updated_by = user
            section.is_repeatable = True
            section.page = None
            section.save()
            shared_sections[data["section_type"]] = section
            self._sync_cards(section, data.get("cards", []), user)
        self.stdout.write(f"Shared sections: {len(shared_sections)}")

        unique_count = 0
        for data in SECTIONS:
            page = pages[data["page_slug"]]
            defaults = section_defaults(data)
            defaults["updated_by"] = user
            section, created = Section.objects.update_or_create(
                page=page,
                section_type=data["section_type"],
                is_repeatable=False,
                defaults=defaults,
            )
            if created:
                section.created_by = user
            else:
                section.created_by = section.created_by or user
            section.is_repeatable = False
            section.page = page
            section.save()
            unique_count += 1
            self._sync_cards(section, data.get("cards", []), user)
        self.stdout.write(f"Unique sections: {unique_count}")

        placement_count = 0
        for page_slug, section_type, order, overrides in PLACEMENTS:
            page = pages[page_slug]
            section = shared_sections[section_type]
            placement, created = PageSection.objects.update_or_create(
                page=page,
                section=section,
                defaults={
                    "order": order,
                    "is_visible": True,
                    "status": Status.PUBLISHED,
                    "overrides": overrides or {},
                    "updated_by": user,
                },
            )
            if created:
                placement.created_by = user
                placement.save(update_fields=["created_by"])
            placement_count += 1
        self.stdout.write(f"PageSection placements: {placement_count}")

        menu_count = 0
        for data in MENU_ITEMS:
            menu_item, created = MenuItem.objects.update_or_create(
                url=data["url"],
                defaults={
                    "label": data["label"],
                    "order": data.get("order", 0),
                    "open_in_new_tab": data.get("open_in_new_tab", False),
                    "status": Status.PUBLISHED,
                    "is_visible": True,
                    "updated_by": user,
                },
            )
            if created:
                menu_item.created_by = user
                menu_item.save(update_fields=["created_by"])
            menu_count += 1
        self.stdout.write(f"Menu items: {menu_count}")

        # Any seeded section that is no longer in the dataset is left untouched
        # unless --reset was used; the command is safe to run repeatedly.
        self.stdout.write(
            self.style.SUCCESS(
                f"Done: {Page.objects.count()} pages, {Section.objects.count()} sections, "
                f"{Card.objects.count()} cards, {PageSection.objects.count()} placements."
            )
        )

    def _sync_cards(self, section, cards_data, user):
        existing = list(section.cards.order_by("order", "id"))
        for index, data in enumerate(cards_data):
            values = card_defaults(data)
            values["order"] = index
            values["updated_by"] = user
            if index < len(existing):
                card = existing[index]
                for field, value in values.items():
                    setattr(card, field, value)
                card.card_type = data["card_type"]
                card.section = section
                card.save()
            else:
                card = Card(
                    section=section,
                    card_type=data["card_type"],
                    created_by=user,
                    **values,
                )
                card.save()
        # Prune extra cards that are not part of the seeded dataset.
        for card in existing[len(cards_data):]:
            card.delete()
