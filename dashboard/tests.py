"""Tests for the Page -> Section -> Card content dashboard."""

from __future__ import annotations

import io
import json
import os
import re
import tempfile
import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core import mail, signing
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .content_schema import card_model_names, section_model_names
from .models import (
    CARD_TYPES,
    SECTION_TYPES,
    Card,
    CtaSection,
    HomeHeroCard,
    HomeHeroSection,
    MediaAsset,
    MenuItem,
    Page,
    PageSection,
    RouteMapPointCard,
    RouteMapSection,
    Section,
    Status,
    validate_image_file,
)
from .permissions import ROLE_LABELS, role_for_user
from .services import (
    attach_section,
    page_section_items,
    publish_page,
    publish_placement,
    publish_section,
    reorder_cards,
    reorder_page_items,
    reorder_pages,
    toggle_card_visibility,
    toggle_section_visibility,
)

User = get_user_model()


def make_user(username, role=None, *, staff=False, superuser=False):
    user = User.objects.create_user(username=username, password="test-pass-123")
    user.is_staff = staff or superuser
    user.is_superuser = superuser
    user.save()
    if role:
        group, _ = Group.objects.get_or_create(name=role)
        user.groups.add(group)
    return user


def seed_content():
    out = io.StringIO()
    call_command("seed_dashboard", stdout=out)
    return out.getvalue()


class JsonApiMixin:
    def post_json(self, url, data=None):
        return self.client.post(url, data=json.dumps(data or {}), content_type="application/json")

    def patch_json(self, url, data=None):
        return self.client.patch(url, data=json.dumps(data or {}), content_type="application/json")

    def delete_json(self, url):
        return self.client.delete(url)


# ---------------------------------------------------------------------------
# Schema, hierarchy and constraints
# ---------------------------------------------------------------------------

class SchemaConstraintTests(TestCase):
    def setUp(self):
        self.page = Page.objects.create(
            title="Home", slug="home", path="/", seo_title="Home SEO",
            seo_description="Home description", status=Status.DRAFT,
        )
        self.bureau = Page.objects.create(
            title="Bureau", slug="bureau", path="/bureau/", status=Status.DRAFT,
        )

    def test_service_fields_on_all_content_models(self):
        required = {"id", "order", "status", "created_at", "updated_at", "created_by", "updated_by"}
        for model in (Page, Section, PageSection, Card):
            field_names = {field.name for field in model._meta.get_fields()}
            self.assertTrue(required.issubset(field_names), f"{model.__name__}: {required - field_names}")

    def test_unique_section_requires_matching_page(self):
        section = Section(section_type="home_hero", title="Hero")
        with self.assertRaises(ValidationError) as ctx:
            section.full_clean()
        self.assertIn("page", ctx.exception.message_dict)

        wrong_page = Section(section_type="home_hero", title="Hero", page=self.bureau)
        with self.assertRaises(ValidationError) as ctx:
            wrong_page.full_clean()
        self.assertIn("page", ctx.exception.message_dict)

        shared_with_page = Section(section_type="cta", title="CTA", page=self.page)
        with self.assertRaises(ValidationError) as ctx:
            shared_with_page.full_clean()
        self.assertIn("page", ctx.exception.message_dict)

    def test_duplicate_unique_section_rejected(self):
        Section.objects.create(section_type="home_hero", title="Hero", page=self.page)
        duplicate = Section(section_type="home_hero", title="Hero 2", page=self.page)
        with self.assertRaises(ValidationError) as ctx:
            duplicate.full_clean()
        self.assertIn("section_type", ctx.exception.message_dict)

    def test_pagesection_only_links_repeatable_section(self):
        unique = Section.objects.create(section_type="home_hero", title="Hero", page=self.page)
        placement = PageSection(page=self.page, section=unique)
        with self.assertRaises(ValidationError) as ctx:
            placement.full_clean()
        self.assertIn("section", ctx.exception.message_dict)

        shared = Section.objects.create(section_type="cta", title="CTA", is_repeatable=True)
        placement = PageSection(page=self.page, section=shared)
        placement.full_clean()
        placement.save()
        self.assertEqual(shared.placements.count(), 1)

        # A shared section cannot have a direct page.
        shared.page = self.page
        with self.assertRaises(ValidationError):
            shared.full_clean()

    def test_pagesection_unique_constraint(self):
        shared = Section.objects.create(section_type="cta", title="CTA", is_repeatable=True)
        PageSection.objects.create(page=self.page, section=shared)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PageSection.objects.create(page=self.page, section=shared)

    def test_cards_are_separate_rows_with_section_fk(self):
        section = Section.objects.create(section_type="home_hero", title="Hero", page=self.page)
        card = Card.objects.create(
            section=section, card_type="home_hero_card", title="32", value="32",
            status=Status.DRAFT,
        )
        self.assertEqual(card.section_id, section.id)
        self.assertTrue(Card._meta.get_field("section").is_relation)
        self.assertNotIn("cards", [field.name for field in Section._meta.concrete_fields])

        wrong = Card(section=section, card_type="home_trust_card", title="Wrong")
        with self.assertRaises(ValidationError) as ctx:
            wrong.full_clean()
        self.assertIn("card_type", ctx.exception.message_dict)

    def test_card_link_url_validation(self):
        section = Section.objects.create(section_type="home_trust", title="Trust", page=self.page)
        card = Card(section=section, card_type="home_trust_card", title="X", link_url="javascript:alert(1)")
        with self.assertRaises(ValidationError) as ctx:
            card.full_clean()
        self.assertIn("link_url", ctx.exception.message_dict)
        for allowed in ("/programs/", "#formats", "https://example.com", "tel:+79289384004", "mailto:info@bp15.ru"):
            card.link_url = allowed
            card.full_clean()

    def test_named_proxy_models_and_managers(self):
        self.assertEqual(len(section_model_names()), 41)
        self.assertEqual(len(card_model_names()), 36)
        hero = HomeHeroSection.objects.create(page=self.page, title="Hero")
        self.assertEqual(hero.section_type, "home_hero")
        self.assertIn(hero.pk, HomeHeroSection.objects.values_list("pk", flat=True))
        self.assertNotIn(hero.pk, CtaSection.objects.values_list("pk", flat=True))

        card = HomeHeroCard.objects.create(section=hero, title="32", value="32")
        self.assertEqual(card.card_type, "home_hero_card")
        self.assertEqual(HomeHeroCard.objects.count(), 1)
        self.assertEqual(RouteMapPointCard.objects.count(), 0)

        route = RouteMapSection.objects.create(title="Map")
        self.assertTrue(route.is_repeatable)
        self.assertIsNone(route.page)

    def test_proxy_model_classes_are_generated(self):
        from . import models as dashboard_models
        for name in section_model_names() + card_model_names():
            self.assertTrue(hasattr(dashboard_models, name), name)
            self.assertTrue(isinstance(getattr(dashboard_models, name), type), name)


# ---------------------------------------------------------------------------
# Roles and access control
# ---------------------------------------------------------------------------

class RoleAccessTests(JsonApiMixin, TestCase):
    def setUp(self):
        self.page = Page.objects.create(
            title="Home", slug="home", path="/", seo_title="Home", seo_description="Desc",
        )
        self.section = Section.objects.create(
            section_type="home_hero", title="Hero", page=self.page,
        )
        self.card = Card.objects.create(section=self.section, card_type="home_hero_card", title="32", value="32")
        self.shared = Section.objects.create(section_type="cta", title="CTA", is_repeatable=True)
        self.placement = PageSection.objects.create(page=self.page, section=self.shared)
        self.admin = make_user("admin1", "admin")
        self.editor = make_user("editor1", "editor")
        self.viewer = make_user("viewer1", "viewer")
        self.plain = make_user("plain1")
        self.staff = make_user("staff1", staff=True)

    def login(self, user):
        self.client = Client()
        self.assertTrue(self.client.login(username=user.username, password="test-pass-123"))

    def test_role_groups_created_by_migration(self):
        names = set(Group.objects.values_list("name", flat=True))
        self.assertTrue({"admin", "editor", "viewer"}.issubset(names))

    def test_role_resolution(self):
        self.assertEqual(role_for_user(self.admin), "admin")
        self.assertEqual(role_for_user(self.editor), "editor")
        self.assertEqual(role_for_user(self.viewer), "viewer")
        self.assertIsNone(role_for_user(self.plain))
        self.assertEqual(role_for_user(self.staff), "editor")
        superuser = make_user("root", superuser=True)
        self.assertEqual(role_for_user(superuser), "admin")
        self.assertEqual(ROLE_LABELS["admin"], "Администратор")

    def test_anonymous_redirected_and_api_401(self):
        anon = Client()
        response = anon.get("/dashboard/pages/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])
        response = anon.get("/dashboard/api/pages/")
        self.assertEqual(response.status_code, 401)
        self.assertFalse(response.json()["ok"])

    def test_user_without_role_forbidden(self):
        self.login(self.plain)
        self.assertEqual(self.client.get("/dashboard/pages/").status_code, 403)
        self.assertEqual(self.client.get("/dashboard/api/pages/").status_code, 403)

    def test_viewer_is_read_only(self):
        self.login(self.viewer)
        self.assertEqual(self.client.get("/dashboard/pages/").status_code, 200)
        self.assertEqual(self.client.get(f"/dashboard/pages/{self.page.id}/").status_code, 200)
        self.assertEqual(self.client.get(f"/dashboard/preview/pages/{self.page.id}/").status_code, 200)
        self.assertEqual(self.client.get(f"/dashboard/sections/{self.section.id}/preview/").status_code, 200)
        self.assertEqual(self.client.get(f"/dashboard/cards/{self.card.id}/preview/").status_code, 200)
        self.assertEqual(self.client.get(f"/dashboard/pages/{self.page.id}/sections/new/").status_code, 403)
        self.assertEqual(self.client.get(f"/dashboard/cards/{self.card.id}/edit/").status_code, 403)

        response = self.post_json("/dashboard/api/pages/", {"title": "New", "slug": "new", "path": "/new/"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.patch_json(f"/dashboard/api/pages/{self.page.id}/", {"title": "X"}).status_code, 403)
        self.assertEqual(self.delete_json(f"/dashboard/api/cards/{self.card.id}/").status_code, 403)
        self.assertEqual(self.post_json(f"/dashboard/api/cards/{self.card.id}/publish/").status_code, 403)

    def test_editor_can_edit_content_but_not_delete_pages_or_shared(self):
        self.login(self.editor)
        self.assertEqual(self.client.get(f"/dashboard/pages/{self.page.id}/edit/").status_code, 200)
        self.assertEqual(self.client.get(f"/dashboard/cards/{self.card.id}/edit/").status_code, 200)
        self.assertEqual(self.client.get(f"/dashboard/shared-sections/{self.shared.id}/").status_code, 200)
        self.assertEqual(self.client.get(f"/dashboard/page-sections/{self.placement.id}/edit/").status_code, 200)

        response = self.patch_json(f"/dashboard/api/pages/{self.page.id}/", {"title": "Home updated"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Page.objects.get(pk=self.page.pk).title, "Home updated")

        # Page and shared section deletion is admin-only.
        self.assertEqual(self.client.get(f"/dashboard/pages/{self.page.id}/delete/").status_code, 403)
        self.assertEqual(self.delete_json(f"/dashboard/api/pages/{self.page.id}/").status_code, 403)
        self.assertEqual(self.client.get(f"/dashboard/sections/{self.shared.id}/delete/").status_code, 403)
        self.assertEqual(self.delete_json(f"/dashboard/api/sections/{self.shared.id}/").status_code, 403)
        # Unique sections may be deleted by an editor.
        self.assertEqual(self.client.get(f"/dashboard/sections/{self.section.id}/delete/").status_code, 200)

    def test_admin_can_delete_page_and_shared_section(self):
        self.login(self.admin)
        self.assertEqual(self.client.get(f"/dashboard/pages/{self.page.id}/delete/").status_code, 200)
        self.assertEqual(self.delete_json(f"/dashboard/api/pages/{self.page.id}/").status_code, 200)
        self.assertFalse(Page.objects.filter(pk=self.page.pk).exists())
        self.assertEqual(self.delete_json(f"/dashboard/api/sections/{self.shared.id}/").status_code, 200)

    def test_staff_without_group_has_editor_access(self):
        self.login(self.staff)
        response = self.post_json("/dashboard/api/pages/", {
            "title": "Staff page", "slug": "staff-page", "path": "/staff-page/",
            "seo_title": "Staff", "seo_description": "Staff page",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Page.objects.get(slug="staff-page").created_by, self.staff)

    def test_viewer_cannot_upload_media_via_html(self):
        self.login(self.viewer)
        upload = SimpleUploadedFile("x.png", b"abc", content_type="image/png")
        response = self.client.post("/dashboard/media/upload/", {"title": "X", "file": upload, "kind": "image"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(MediaAsset.objects.count(), 0)


# ---------------------------------------------------------------------------
# Domain services
# ---------------------------------------------------------------------------

class ServiceTests(TestCase):
    def setUp(self):
        self.page = Page.objects.create(
            title="Home", slug="home", path="/", seo_title="Home", seo_description="Desc",
        )
        self.other = Page.objects.create(
            title="Bureau", slug="bureau", path="/bureau/", seo_title="B", seo_description="B",
        )

    def test_attach_section_is_idempotent_and_reorders(self):
        shared = Section.objects.create(section_type="cta", title="CTA", is_repeatable=True, status=Status.PUBLISHED)
        placement, created = attach_section(self.page, shared)
        self.assertTrue(created)
        again, created_again = attach_section(self.page, shared)
        self.assertFalse(created_again)
        self.assertEqual(placement.pk, again.pk)
        self.assertEqual(self.page.page_sections.count(), 1)
        with self.assertRaises(ValidationError):
            attach_section(self.page, Section.objects.create(section_type="home_hero", title="Unique", page=self.page))

    def test_reorder_pages_sections_and_cards(self):
        Section.objects.create(section_type="home_hero", title="Hero", page=self.page, order=0)
        Section.objects.create(section_type="home_trust", title="Trust", page=self.page, order=1)
        shared = Section.objects.create(section_type="cta", title="CTA", is_repeatable=True)
        placement, _ = attach_section(self.page, shared, order=2)

        reorder_pages([self.other.pk, self.page.pk])
        self.assertEqual(list(Page.objects.order_by("order").values_list("slug", flat=True)), ["bureau", "home"])
        reorder_pages([self.other.pk])  # omitted pages are appended
        self.assertEqual(list(Page.objects.order_by("order").values_list("slug", flat=True)), ["bureau", "home"])
        with self.assertRaises(ValidationError):
            reorder_pages([999999])

        items = page_section_items(self.page)
        self.assertEqual([(item["kind"], item["order"]) for item in items], [("unique", 0), ("unique", 1), ("shared", 2)])
        reversed_items = [
            {"kind": item["kind"], "id": item["id"]}
            for item in reversed(items)
        ]
        reorder_page_items(self.page, reversed_items)
        items = page_section_items(self.page)
        self.assertEqual([item["kind"] for item in items], ["shared", "unique", "unique"])
        self.assertEqual([item["order"] for item in items], [0, 1, 2])
        with self.assertRaises(ValidationError):
            reorder_page_items(self.page, reversed_items[:-1])

        hero = Section.objects.get(section_type="home_hero")
        c1 = Card.objects.create(section=hero, card_type="home_hero_card", title="1", value="1")
        c2 = Card.objects.create(section=hero, card_type="home_hero_card", title="2", value="2")
        reorder_cards(hero, [c2.pk, c1.pk])
        self.assertEqual(list(hero.cards.values_list("pk", flat=True)), [c2.pk, c1.pk])
        with self.assertRaises(ValidationError):
            reorder_cards(hero, [c1.pk])

    def test_publish_page_cascade_and_errors(self):
        page = Page.objects.create(title="No SEO", slug="no-seo", path="/no-seo/")
        with self.assertRaises(ValidationError):
            publish_page(page)
        page.seo_title = "SEO"
        page.seo_description = "Desc"
        page.save()
        with self.assertRaises(ValidationError):
            publish_page(page)  # no sections yet

        section = Section.objects.create(section_type="home_hero", title="Hero", page=page)
        with self.assertRaises(ValidationError):
            publish_page(page)  # hero section requires at least one card
        card = Card.objects.create(section=section, card_type="home_hero_card", title="32", value="32")
        hidden_card = Card.objects.create(
            section=section, card_type="home_hero_card", title="Hidden", value="0", is_visible=False,
        )
        publish_page(page)
        page.refresh_from_db()
        section.refresh_from_db()
        card.refresh_from_db()
        hidden_card.refresh_from_db()
        self.assertEqual(page.status, Status.PUBLISHED)
        self.assertEqual(section.status, Status.PUBLISHED)
        self.assertEqual(card.status, Status.PUBLISHED)
        self.assertEqual(hidden_card.status, Status.DRAFT)

    def test_publish_placement_requires_published_shared_section(self):
        shared = Section.objects.create(section_type="cta", title="CTA", is_repeatable=True, status=Status.DRAFT)
        placement, _ = attach_section(self.page, shared)
        with self.assertRaises(ValidationError):
            publish_placement(placement)
        publish_section(shared)
        placement.refresh_from_db()
        shared.refresh_from_db()
        self.assertEqual(shared.status, Status.PUBLISHED)
        self.assertEqual(placement.status, Status.DRAFT)
        publish_placement(placement)
        placement.refresh_from_db()
        self.assertEqual(placement.status, Status.PUBLISHED)

    def test_visibility_toggles(self):
        section = Section.objects.create(section_type="home_hero", title="Hero", page=self.page)
        self.assertFalse(toggle_section_visibility(section))
        section.refresh_from_db()
        self.assertFalse(section.is_visible)
        card = Card.objects.create(section=section, card_type="home_hero_card", title="32", value="32")
        self.assertFalse(toggle_card_visibility(card))
        card.refresh_from_db()
        self.assertFalse(card.is_visible)
        shared = Section.objects.create(section_type="cta", title="CTA", is_repeatable=True)
        placement, _ = attach_section(self.page, shared)
        self.assertFalse(toggle_section_visibility(shared, placement))
        placement.refresh_from_db()
        shared.refresh_from_db()
        self.assertFalse(placement.is_visible)
        self.assertTrue(shared.is_visible)


# ---------------------------------------------------------------------------
# JSON API
# ---------------------------------------------------------------------------

class ApiCrudTests(JsonApiMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()
        cls.admin = make_user("api_admin", "admin")
        cls.editor = make_user("api_editor", "editor")
        cls.viewer = make_user("api_viewer", "viewer")

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.admin)
        self.home = Page.objects.get(slug="home")

    def test_pages_list_get_create_update_delete_and_publish(self):
        response = self.client.get("/dashboard/api/pages/")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(len(payload["data"]), 8)
        first = payload["data"][0]
        for key in ("id", "title", "slug", "path", "seo", "status", "order", "created_at", "updated_at"):
            self.assertIn(key, first)

        detail = self.client.get(f"/dashboard/api/pages/{self.home.id}/").json()["data"]
        self.assertEqual(detail["slug"], "home")
        self.assertEqual(detail["seo"]["title"], "БЮРО путешествий — Осетия с теми, кто здесь дома.")

        create = self.post_json("/dashboard/api/pages/", {
            "title": "Тестовая страница", "slug": "test-page", "path": "/test-page/",
            "nav_label": "Тест", "seo_title": "Test title", "seo_description": "Test description",
            "status": "draft", "order": 99, "is_visible": True,
        })
        self.assertEqual(create.status_code, 201)
        created = create.json()["data"]
        self.assertEqual(created["slug"], "test-page")
        self.assertEqual(created["created_by"], "api_admin")

        duplicate = self.post_json("/dashboard/api/pages/", {
            "title": "Дубликат", "slug": "test-page", "path": "/another/",
        })
        self.assertEqual(duplicate.status_code, 400)
        self.assertFalse(duplicate.json()["ok"])

        update = self.patch_json(f"/dashboard/api/pages/{created['id']}/", {"title": "Обновлённая страница"})
        self.assertEqual(update.status_code, 200)
        self.assertEqual(update.json()["data"]["title"], "Обновлённая страница")

        # Publish fails until the page has content and passes validation.
        failed = self.post_json(f"/dashboard/api/pages/{created['id']}/publish/")
        self.assertEqual(failed.status_code, 400)
        shared_cta = Section.objects.get(section_type="cta", is_repeatable=True)
        attach = self.post_json("/dashboard/api/page-sections/", {
            "page_id": created["id"], "section_id": shared_cta.id, "order": 0,
        })
        self.assertEqual(attach.status_code, 201)
        published = self.post_json(f"/dashboard/api/pages/{created['id']}/publish/")
        self.assertEqual(published.status_code, 200)
        self.assertEqual(published.json()["data"]["status"], "published")
        draft = self.post_json(f"/dashboard/api/pages/{created['id']}/draft/")
        self.assertEqual(draft.json()["data"]["status"], "draft")

        delete = self.delete_json(f"/dashboard/api/pages/{created['id']}/")
        self.assertEqual(delete.status_code, 200)
        self.assertEqual(self.client.get(f"/dashboard/api/pages/{created['id']}/").status_code, 404)

        reorder = self.post_json("/dashboard/api/pages/reorder/", {"ids": [self.home.id]})
        self.assertEqual(reorder.status_code, 200)
        self.assertEqual(Page.objects.order_by("order", "id").first().slug, "home")
        self.assertEqual(self.post_json("/dashboard/api/pages/reorder/", {"ids": [999999]}).status_code, 400)

    def test_pages_filters_and_search(self):
        response = self.client.get("/dashboard/api/pages/?q=Осетии&status=published")
        self.assertEqual(response.status_code, 200)
        slugs = {item["slug"] for item in response.json()["data"]}
        self.assertIn("ossetia", slugs)
        self.assertTrue(all(item["status"] == "published" for item in response.json()["data"]))

    def test_sections_list_create_update_delete_and_reorder(self):
        response = self.client.get("/dashboard/api/sections/?page_slug=home&repeatable=0&cards=1")
        self.assertEqual(response.status_code, 200)
        sections = response.json()["data"]
        self.assertEqual(len(sections), 7)
        self.assertTrue(all("cards" in section for section in sections))
        hero = next(item for item in sections if item["section_type"] == "home_hero")
        self.assertEqual(hero["model"], "HomeHeroSection")
        self.assertEqual(hero["preview"]["group"], "hero")
        self.assertEqual(len(hero["cards"]), 5)

        shared_list = self.client.get("/dashboard/api/sections/?repeatable=1").json()["data"]
        self.assertEqual({item["section_type"] for item in shared_list}, {"route_map", "cta"})
        self.assertIsNone(next(item for item in shared_list if item["section_type"] == "cta")["page_id"])

        duplicate = self.post_json("/dashboard/api/sections/", {
            "section_type": "home_hero", "page_id": self.home.id, "title": "Дубликат",
        })
        self.assertEqual(duplicate.status_code, 409)
        self.assertIn("section_type", duplicate.json()["errors"])

        orphan = self.post_json("/dashboard/api/sections/", {
            "section_type": "home_hero", "title": "Без страницы",
        })
        self.assertEqual(orphan.status_code, 400)

        bureau = Page.objects.get(slug="bureau")
        existing_presentation = Section.objects.get(page=bureau, section_type="bureau_presentation")
        self.assertEqual(self.delete_json(f"/dashboard/api/sections/{existing_presentation.id}/").status_code, 200)
        created = self.post_json("/dashboard/api/sections/", {
            "section_type": "bureau_presentation", "page_id": bureau.id,
            "title": "Презентация (API)", "cta_label": "Скачать",
            "cta_url": "downloads/Buro_travel_presentation.pdf",
        })
        self.assertEqual(created.status_code, 201)
        section_id = created.json()["data"]["section"]["id"]
        self.assertEqual(created.json()["data"]["section"]["model"], "BureauPresentationSection")

        patched = self.patch_json(f"/dashboard/api/sections/{section_id}/", {"title": "Презентация обновлена"})
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()["data"]["title"], "Презентация обновлена")

        # Reorder the unique sections of the home page.
        home_sections = self.client.get(f"/dashboard/api/sections/?page={self.home.id}&repeatable=0").json()["data"]
        unique_ids = [item["id"] for item in home_sections]
        reordered = self.post_json("/dashboard/api/sections/reorder/", {
            "page_id": self.home.id, "ids": list(reversed(unique_ids)),
        })
        self.assertEqual(reordered.status_code, 200)
        after = list(
            Section.objects.filter(page=self.home, is_repeatable=False).order_by("order").values_list("pk", flat=True)
        )
        self.assertEqual(after, list(reversed(unique_ids)))

        # Reorder using explicit mixed items (unique + shared).
        items = page_section_items(self.home)
        mixed = [{"kind": item["kind"], "id": item["id"]} for item in reversed(items)]
        reordered = self.post_json(f"/dashboard/api/pages/{self.home.id}/sections/reorder/", {"items": mixed})
        self.assertEqual(reordered.status_code, 200)
        items_after = page_section_items(self.home)
        self.assertEqual(items_after[0]["kind"], "shared")

        delete = self.delete_json(f"/dashboard/api/sections/{section_id}/")
        self.assertEqual(delete.status_code, 200)
        self.assertEqual(self.client.get(f"/dashboard/api/sections/{section_id}/").status_code, 404)

    def test_sections_validation_and_shared_attach(self):
        bureau = Page.objects.get(slug="bureau")
        wrong_page = self.post_json("/dashboard/api/sections/", {
            "section_type": "home_hero", "page_id": bureau.id, "title": "Не та страница",
        })
        self.assertEqual(wrong_page.status_code, 400)

        shared = self.post_json("/dashboard/api/sections/", {
            "section_type": "cta", "title": "Временная общая CTA",
        })
        self.assertEqual(shared.status_code, 201)
        shared_id = shared.json()["data"]["section"]["id"]
        self.assertTrue(shared.json()["data"]["section"]["is_repeatable"])

        attach = self.post_json("/dashboard/api/sections/", {
            "section_type": "cta", "section_id": shared_id, "page_id": bureau.id, "order": 99,
        })
        self.assertEqual(attach.status_code, 201)
        placement_data = attach.json()["data"]["placement"]
        self.assertEqual(placement_data["page_id"], bureau.id)
        self.assertEqual(placement_data["effective_title"], "Временная общая CTA")

        # Second attach of the same shared section returns the existing placement.
        again = self.post_json("/dashboard/api/sections/", {
            "section_type": "cta", "section_id": shared_id, "page_id": bureau.id,
        })
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.json()["data"]["placement"]["id"], placement_data["id"])
        self.assertEqual(PageSection.objects.filter(page=bureau, section_id=shared_id).count(), 1)

    def test_cards_list_create_update_publish_reorder_delete(self):
        trust = Section.objects.get(page=self.home, section_type="home_trust")
        cards = self.client.get(f"/dashboard/api/cards/?section={trust.id}").json()["data"]
        self.assertEqual(len(cards), 5)
        self.assertEqual(cards[0]["model"], "HomeTrustCard")

        wrong_type = self.post_json("/dashboard/api/cards/", {
            "section_id": trust.id, "card_type": "home_hero_card", "title": "Не та карточка",
        })
        self.assertEqual(wrong_type.status_code, 400)

        created = self.post_json("/dashboard/api/cards/", {
            "section_id": trust.id, "card_type": "home_trust_card",
            "title": "Новая причина", "value": "06", "text": "Текст причины.",
        })
        self.assertEqual(created.status_code, 201)
        card = created.json()["data"]
        self.assertEqual(card["order"], 5)
        self.assertEqual(card["status"], "draft")

        patched = self.patch_json(f"/dashboard/api/cards/{card['id']}/", {
            "title": "Обновлённая причина", "status": "draft", "is_visible": True,
        })
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()["data"]["title"], "Обновлённая причина")

        published = self.post_json(f"/dashboard/api/cards/{card['id']}/publish/")
        self.assertEqual(published.status_code, 200)
        self.assertEqual(published.json()["data"]["status"], "published")
        draft = self.post_json(f"/dashboard/api/cards/{card['id']}/draft/")
        self.assertEqual(draft.json()["data"]["status"], "draft")

        all_ids = [item["id"] for item in self.client.get(f"/dashboard/api/cards/?section={trust.id}").json()["data"]]
        reorder = self.post_json("/dashboard/api/cards/reorder/", {
            "section_id": trust.id, "ids": list(reversed(all_ids)),
        })
        self.assertEqual(reorder.status_code, 200)
        self.assertEqual(
            list(trust.cards.order_by("order").values_list("pk", flat=True)),
            list(reversed(all_ids)),
        )
        self.assertEqual(self.post_json("/dashboard/api/cards/reorder/", {
            "section_id": trust.id, "ids": all_ids[:-1],
        }).status_code, 400)

        # Section-scoped cards endpoint also supports create/list/reorder.
        scoped = self.post_json(f"/dashboard/api/sections/{trust.id}/cards/", {
            "card_type": "home_trust_card", "title": "Ещё одна", "value": "07", "text": "Текст.",
        })
        self.assertEqual(scoped.status_code, 201)
        listed = self.client.get(f"/dashboard/api/sections/{trust.id}/cards/").json()["data"]
        self.assertEqual(len(listed), 7)
        self.assertEqual(self.post_json(f"/dashboard/api/sections/{trust.id}/cards/reorder/", {
            "ids": [item["id"] for item in listed],
        }).status_code, 200)

        delete = self.delete_json(f"/dashboard/api/cards/{card['id']}/")
        self.assertEqual(delete.status_code, 200)
        self.assertEqual(self.client.get(f"/dashboard/api/cards/{card['id']}/").status_code, 404)

    def test_page_sections_crud_publish_draft_reorder(self):
        list_response = self.client.get("/dashboard/api/page-sections/")
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(len(list_response.json()["data"]), 9)

        home_placements = self.client.get(f"/dashboard/api/page-sections/?page={self.home.id}").json()["data"]
        self.assertEqual(len(home_placements), 2)
        cta_placement = next(item for item in home_placements if item["section_type"] == "cta")
        self.assertEqual(cta_placement["section_model"], "CtaSection")
        self.assertEqual(cta_placement["effective"]["title"], "Соберем Ваше путешествие по Осетии.")
        self.assertIn("preview_url", cta_placement)

        # Bureau CTA uses the per-page override.
        bureau = Page.objects.get(slug="bureau")
        bureau_placement = self.client.get(f"/dashboard/api/page-sections/?page={bureau.id}").json()["data"][0]
        self.assertEqual(
            bureau_placement["effective"]["title"],
            "Одна команда. Один регион. Одна ответственность за результат.",
        )

        patched = self.patch_json(f"/dashboard/api/page-sections/{cta_placement['id']}/", {
            "order": 7, "is_visible": False,
            "overrides": {"title": "Новый заголовок CTA", "cta_label": "Написать"},
        })
        self.assertEqual(patched.status_code, 200)
        data = patched.json()["data"]
        self.assertEqual(data["order"], 7)
        self.assertFalse(data["is_visible"])
        self.assertEqual(data["effective_title"], "Новый заголовок CTA")
        self.assertEqual(data["effective"]["cta_label"], "Написать")
        self.assertEqual(self.patch_json(f"/dashboard/api/page-sections/{cta_placement['id']}/", {
            "status": "invalid",
        }).status_code, 400)

        # Publish/draft a placement.
        published = self.post_json(f"/dashboard/api/page-sections/{cta_placement['id']}/publish/")
        self.assertEqual(published.status_code, 200)
        self.assertEqual(published.json()["data"]["status"], "published")
        draft = self.post_json(f"/dashboard/api/page-sections/{cta_placement['id']}/draft/")
        self.assertEqual(draft.json()["data"]["status"], "draft")

        # Reorder all page items via the page-sections reorder endpoint.
        items = page_section_items(self.home)
        payload_items = [{"kind": item["kind"], "id": item["id"]} for item in reversed(items)]
        reordered = self.post_json("/dashboard/api/page-sections/reorder/", {
            "page_id": self.home.id, "items": payload_items,
        })
        self.assertEqual(reordered.status_code, 200)
        self.assertEqual(page_section_items(self.home)[0]["id"], payload_items[0]["id"])

        # Attach an existing shared section to a new page, then detach it.
        created_page = Page.objects.create(
            title="API page", slug="api-page", path="/api-page/",
            seo_title="SEO", seo_description="Desc",
        )
        shared = Section.objects.get(section_type="route_map", is_repeatable=True)
        attached = self.post_json("/dashboard/api/page-sections/", {
            "page_id": created_page.id, "section_id": shared.id,
            "overrides": {"title": "Своя карта"},
        })
        self.assertEqual(attached.status_code, 201)
        placement_id = attached.json()["data"]["id"]
        self.assertEqual(attached.json()["data"]["effective_title"], "Своя карта")
        self.assertEqual(self.delete_json(f"/dashboard/api/page-sections/{placement_id}/").status_code, 200)
        self.assertFalse(PageSection.objects.filter(pk=placement_id).exists())

    def test_api_publish_section_and_card_rules(self):
        trust = Section.objects.get(page=self.home, section_type="home_trust")
        card = trust.cards.first()
        self.post_json(f"/dashboard/api/cards/{card.id}/draft/")
        self.assertEqual(self.post_json(f"/dashboard/api/sections/{trust.id}/publish/").status_code, 200)
        card.refresh_from_db()
        self.assertEqual(card.status, Status.PUBLISHED)
        self.assertEqual(self.post_json(f"/dashboard/api/sections/{trust.id}/draft/").json()["data"]["status"], "draft")

        # Shared section in draft blocks placement publishing.
        shared = Section.objects.get(section_type="cta", is_repeatable=True)
        placement = PageSection.objects.filter(section=shared).first()
        self.post_json(f"/dashboard/api/sections/{shared.id}/draft/")
        self.assertEqual(self.post_json(f"/dashboard/api/page-sections/{placement.id}/publish/").status_code, 400)
        self.post_json(f"/dashboard/api/sections/{shared.id}/publish/")
        self.assertEqual(self.post_json(f"/dashboard/api/page-sections/{placement.id}/publish/").status_code, 200)

    def test_api_editor_role_can_mutate_but_viewer_cannot(self):
        self.client.force_login(self.editor)
        response = self.post_json("/dashboard/api/cards/", {
            "section_id": Section.objects.get(page=self.home, section_type="home_trust").id,
            "card_type": "home_trust_card", "title": "Editor card", "value": "08", "text": "Text",
        })
        self.assertEqual(response.status_code, 201)
        self.client.force_login(self.viewer)
        self.assertEqual(self.post_json("/dashboard/api/cards/", {
            "section_id": Section.objects.get(page=self.home, section_type="home_trust").id,
            "card_type": "home_trust_card", "title": "Viewer card",
        }).status_code, 403)


# ---------------------------------------------------------------------------
# Media library
# ---------------------------------------------------------------------------

class MediaTests(JsonApiMixin, TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.override = override_settings(MEDIA_ROOT=self.tmpdir.name)
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.addCleanup(self.tmpdir.cleanup)
        self.admin = make_user("media_admin", "admin")
        self.editor = make_user("media_editor", "editor")
        self.viewer = make_user("media_viewer", "viewer")
        self.client = Client()
        self.client.force_login(self.admin)

    def upload(self, name="photo.png", content=b"12345", title="Photo", kind="image", **extra):
        data = {"title": title, "kind": kind, "file": SimpleUploadedFile(name, content)}
        data.update(extra)
        return self.client.post("/dashboard/api/media/", data)

    def test_upload_list_and_delete_unused_asset(self):
        response = self.upload(title="Фото отеля", alt="Отель", folder="Отели")
        self.assertEqual(response.status_code, 201)
        asset = response.json()["data"]
        self.assertEqual(asset["title"], "Фото отеля")
        self.assertEqual(asset["kind"], "image")
        self.assertTrue(asset["url"].startswith("/media/"))
        self.assertEqual(asset["created_by"], "media_admin")
        stored = MediaAsset.objects.get(pk=asset["id"])
        self.assertTrue(os.path.exists(stored.file.path))

        listing = self.client.get("/dashboard/api/media/?q=отеля")
        self.assertEqual(len(listing.json()["data"]), 1)

        # Editor can't delete; admin can delete an unused file.
        self.client.force_login(self.editor)
        self.assertEqual(self.delete_json(f"/dashboard/api/media/{asset['id']}/").status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.delete_json(f"/dashboard/api/media/{asset['id']}/").status_code, 200)
        self.assertFalse(MediaAsset.objects.filter(pk=asset["id"]).exists())

    def test_upload_rejects_invalid_extension_and_oversized_files(self):
        invalid = self.upload(name="shell.php", title="Bad")
        self.assertEqual(invalid.status_code, 400)
        self.assertFalse(invalid.json()["ok"])
        self.assertEqual(MediaAsset.objects.count(), 0)

        with override_settings(MEDIA_MAX_UPLOAD_SIZE=2):
            oversized = self.upload(name="big.png", content=b"12345", title="Big")
        self.assertEqual(oversized.status_code, 400)
        self.assertEqual(MediaAsset.objects.count(), 0)

        # Documents are allowed too.
        pdf = self.upload(name="presentation.pdf", content=b"%PDF-1.4", title="PDF", kind="document")
        self.assertEqual(pdf.status_code, 201)
        self.assertEqual(pdf.json()["data"]["kind"], "document")

    def test_upload_title_path_is_sanitized(self):
        upload = SimpleUploadedFile("../../evil.png", b"12345")
        response = self.client.post("/dashboard/api/media/", {
            "title": "../Bad title", "kind": "image", "file": upload,
        })
        self.assertEqual(response.status_code, 201)
        stored = MediaAsset.objects.get(pk=response.json()["data"]["id"])
        self.assertNotIn("..", stored.file.name.replace("\\", "/"))
        self.assertTrue(stored.file.path.startswith(self.tmpdir.name))

    def test_referenced_media_cannot_be_deleted(self):
        response = self.upload(title="Used photo")
        asset_id = response.json()["data"]["id"]
        page = Page.objects.create(
            title="Page", slug="page", path="/page/", og_image_id=asset_id,
        )
        self.assertEqual(self.delete_json(f"/dashboard/api/media/{asset_id}/").status_code, 409)
        page.delete()
        html_delete = self.client.get(f"/dashboard/media/{asset_id}/delete/")
        self.assertEqual(html_delete.status_code, 200)
        self.assertEqual(self.delete_json(f"/dashboard/api/media/{asset_id}/").status_code, 200)

    def test_html_media_upload_and_permissions(self):
        upload = SimpleUploadedFile("view.png", b"12345", content_type="image/png")
        response = self.client.post("/dashboard/media/upload/", {
            "title": "Через форму", "file": upload, "kind": "image", "folder": "Общие",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(MediaAsset.objects.count(), 1)

        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get("/dashboard/media/").status_code, 200)
        blocked = self.client.post("/dashboard/media/upload/", {
            "title": "Нельзя", "file": SimpleUploadedFile("x.png", b"1"), "kind": "image",
        })
        self.assertEqual(blocked.status_code, 403)

    def test_media_validator_direct(self):
        valid = SimpleUploadedFile("a.webp", b"123")
        validate_image_file(valid)
        with self.assertRaises(ValidationError):
            validate_image_file(SimpleUploadedFile("a.exe", b"123"))


# ---------------------------------------------------------------------------
# Seed command
# ---------------------------------------------------------------------------

class SeedTests(TestCase):
    def test_seed_is_idempotent_and_complete(self):
        out = seed_content()
        self.assertIn("Pages: 8", out)
        self.assertEqual(Page.objects.count(), 8)
        self.assertEqual(Section.objects.count(), 41)
        self.assertEqual(Section.objects.filter(is_repeatable=True).count(), 2)
        self.assertEqual(Section.objects.filter(is_repeatable=False).count(), 39)
        self.assertEqual(Card.objects.count(), 161)
        self.assertEqual(PageSection.objects.count(), 9)
        self.assertEqual(MenuItem.objects.count(), 6)
        self.assertEqual(
            list(MenuItem.objects.order_by("order").values_list("label", flat=True)),
            ["БЮРО", "Об Осетии", "DMC и MICE", "Программы", "Эксклюзив", "Контакты"],
        )

        self.assertTrue(all(p.status == Status.PUBLISHED and p.is_visible for p in Page.objects.all()))
        self.assertTrue(all(s.status == Status.PUBLISHED and s.is_visible for s in Section.objects.all()))
        self.assertTrue(all(c.status == Status.PUBLISHED and c.is_visible for c in Card.objects.all()))
        self.assertTrue(all(
            p.status == Status.PUBLISHED and p.is_visible
            for p in PageSection.objects.all()
        ))

        # Placements: CTA on every page, route map on home + ossetia.
        self.assertEqual(PageSection.objects.filter(section__section_type="cta").count(), 7)
        self.assertEqual(PageSection.objects.filter(section__section_type="route_map").count(), 2)
        self.assertEqual(Page.objects.get(slug="home").page_sections.count(), 2)
        self.assertEqual(Page.objects.get(slug="bureau").page_sections.count(), 1)

        # Content and overrides match the public site.
        hero = Section.objects.get(page__slug="home", section_type="home_hero")
        self.assertEqual(hero.title, "Осетия с теми, кто здесь дома.")
        self.assertEqual(hero.cards.count(), 5)
        self.assertEqual(hero.background_image_path, "images/hero-home.ed0604ec69.webp")
        self.assertEqual(HomeHeroSection.objects.count(), 1)
        self.assertEqual(HomeHeroCard.objects.count(), 5)
        self.assertEqual(RouteMapPointCard.objects.count(), 7)

        bureau_cta = PageSection.objects.get(page__slug="bureau", section__section_type="cta")
        self.assertEqual(bureau_cta.effective()["title"], "Одна команда. Один регион. Одна ответственность за результат.")
        self.assertEqual(bureau_cta.effective()["cta_label"], "Обсудить поездку")
        self.assertEqual(
            bureau_cta.effective()["image_path"],
            "images/route-fiagdon-wide.fb3491edb1.webp",
        )

        # Second run updates in place and keeps ids stable.
        hero_card_ids = list(hero.cards.order_by("order").values_list("pk", flat=True))
        placement_ids = list(PageSection.objects.order_by("pk").values_list("pk", flat=True))
        seed_content()
        self.assertEqual(Page.objects.count(), 8)
        self.assertEqual(Section.objects.count(), 41)
        self.assertEqual(Card.objects.count(), 161)
        self.assertEqual(PageSection.objects.count(), 9)
        self.assertEqual(list(hero.cards.order_by("order").values_list("pk", flat=True)), hero_card_ids)
        self.assertEqual(list(PageSection.objects.order_by("pk").values_list("pk", flat=True)), placement_ids)

        # Extra cards in a seeded section are pruned.
        extra = Card.objects.create(
            section=hero, card_type="home_hero_card", title="Лишняя", value="0", order=99,
        )
        seed_content()
        self.assertFalse(Card.objects.filter(pk=extra.pk).exists())
        self.assertEqual(hero.cards.count(), 5)

    def test_seed_reset_and_user(self):
        seed_content()
        admin = make_user("seed_admin", "admin")
        extra_page = Page.objects.create(title="Extra", slug="extra", path="/extra/")
        out = io.StringIO()
        call_command("seed_dashboard", reset=True, user="seed_admin", stdout=out)
        self.assertFalse(Page.objects.filter(pk=extra_page.pk).exists())
        self.assertEqual(Page.objects.count(), 8)
        self.assertEqual(Section.objects.count(), 41)
        self.assertEqual(Card.objects.count(), 161)
        self.assertEqual(MenuItem.objects.count(), 6)
        self.assertEqual(Page.objects.get(slug="home").created_by, admin)
        self.assertEqual(Page.objects.get(slug="home").updated_by, admin)
        first_card = Card.objects.order_by("pk").first()
        self.assertEqual(first_card.created_by, admin)
        self.assertEqual(first_card.updated_by, admin)
        self.assertIn("Done: 8 pages, 41 sections, 161 cards, 9 placements.", out.getvalue())

    def test_seed_has_all_types_and_required_sections(self):
        seed_content()
        for page in Page.objects.all():
            self.assertTrue(page.seo_title)
            self.assertTrue(page.seo_description)
            self.assertTrue(page.sections.exists() or page.page_sections.exists(), page.slug)
        self.assertEqual(set(Section.objects.filter(is_repeatable=True).values_list("section_type", flat=True)), {"cta", "route_map"})
        self.assertTrue(SECTION_TYPES["cta"].repeatable)
        self.assertTrue(CARD_TYPES["home_hero_card"].section_code == "home_hero")


# ---------------------------------------------------------------------------
# Previews and dashboard screens
# ---------------------------------------------------------------------------

class PreviewAndScreenTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()
        cls.admin = make_user("preview_admin", "admin")
        cls.viewer = make_user("preview_viewer", "viewer")

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.admin)
        self.home = Page.objects.get(slug="home")

    def test_all_page_previews_render_with_real_content(self):
        expected = {
            "home": ["Осетия с теми, кто здесь дома.", "Почему нам доверяют", "Кухня как способ понять дом."],
            "bureau": ["Бюро, которое знает Осетию изнутри.", "Династийность", "Скачать презентацию БЮРО"],
            "ossetia": ["Об Осетии.", "Даргавс", "Парк Отель Владикавказ", "Сыроварня"],
            "dmc-mice": ["DMC и MICE в Северной Осетии.", "Аудит задачи", "Командный формат без шаблонов."],
            "programs": ["Краткосрочные туры", "Осетия за 1 день", "Гастрономическая Осетия"],
            "exclusive": ["Эксклюзив.", "Хранители башен", "Локальные истории"],
            "contacts": ["Контакты.", "+7 (928) 938-40-04", "проспект Коста, 93", "Оставьте заявку"],
            "privacy": ["Политика обработки персональных данных", "1. Общие положения", "9. Контакты оператора", "info@bp15.ru"],
        }
        for page in Page.objects.all():
            response = self.client.get(reverse("dashboard:preview_page", args=[page.id]))
            self.assertEqual(response.status_code, 200, page.slug)
            html = response.content.decode("utf-8")
            self.assertIn(f'data-page="{page.slug}"', html)
            for needle in expected[page.slug]:
                self.assertIn(needle, html, f"{page.slug}: {needle}")
            self.assertIn("/assets/css/styles.css", html)
            if page.slug != "privacy":
                self.assertIn("final-cta", html)
            self.assertIn('class="footer"', html)

    def test_all_section_and_card_previews_render(self):
        for section in Section.objects.all():
            response = self.client.get(reverse("dashboard:section_preview", args=[section.id]))
            self.assertEqual(response.status_code, 200, section.section_type)
        # Every section placement preview renders with effective overrides.
        for placement in PageSection.objects.all():
            response = self.client.get(
                reverse("dashboard:section_preview", args=[placement.section_id]) + f"?placement={placement.pk}"
            )
            self.assertEqual(response.status_code, 200)
        # All card types render at least once (all seeded cards).
        for card in Card.objects.all():
            response = self.client.get(reverse("dashboard:card_preview", args=[card.id]))
            self.assertEqual(response.status_code, 200, card.card_type)

    def test_preview_overrides_and_route_map_placement(self):
        bureau = Page.objects.get(slug="bureau")
        response = self.client.get(reverse("dashboard:preview_page", args=[bureau.id]))
        html = response.content.decode("utf-8")
        self.assertIn("Одна команда. Один регион. Одна ответственность за результат.", html)
        self.assertIn("Обсудить поездку", html)
        self.assertIn("images/route-fiagdon-wide.fb3491edb1.webp", html)

        ossetia = Page.objects.get(slug="ossetia")
        html = self.client.get(reverse("dashboard:preview_page", args=[ossetia.id])).content.decode("utf-8")
        self.assertIn("7 опорных точек", html)
        self.assertIn("Собираем регион как цельную историю.", html)
        self.assertEqual(html.count("atlas-item"), 7)

    def test_previews_annotate_hidden_and_draft_content(self):
        trust = Section.objects.get(page=self.home, section_type="home_trust")
        trust.status = Status.DRAFT
        trust.save()
        card = trust.cards.first()
        card.status = Status.DRAFT
        card.is_visible = False
        card.save()
        bureau = Page.objects.get(slug="bureau")
        placement = PageSection.objects.get(page=bureau, section__section_type="cta")
        placement.is_visible = False
        placement.status = Status.DRAFT
        placement.save()

        html = self.client.get(reverse("dashboard:preview_page", args=[self.home.id])).content.decode("utf-8")
        self.assertIn("Секция в черновике.", html)
        self.assertIn("data-pv-state=\"hidden draft\"", html)

        html = self.client.get(reverse("dashboard:preview_page", args=[bureau.id])).content.decode("utf-8")
        self.assertIn("Секция скрыта на этой странице.", html)
        self.assertIn("Привязка PageSection в черновике.", html)

        html = self.client.get(
            reverse("dashboard:section_preview", args=[placement.section_id]) + f"?placement={placement.pk}"
        ).content.decode("utf-8")
        self.assertIn("Скрыта на странице", html)

    def test_viewer_can_open_previews(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("dashboard:preview_page", args=[self.home.id])).status_code, 200)
        section = Section.objects.get(page=self.home, section_type="home_hero")
        self.assertEqual(self.client.get(reverse("dashboard:section_preview", args=[section.id])).status_code, 200)
        card = section.cards.first()
        self.assertEqual(self.client.get(reverse("dashboard:card_preview", args=[card.id])).status_code, 200)

    def test_dashboard_screens_render(self):
        page = self.home
        section = Section.objects.get(page=page, section_type="home_hero")
        card = section.cards.first()
        placement = PageSection.objects.get(page=page, section__section_type="cta")
        shared = Section.objects.get(section_type="route_map", is_repeatable=True)
        urls = [
            "/dashboard/pages/",
            f"/dashboard/pages/{page.id}/",
            f"/dashboard/pages/{page.id}/?section={section.id}",
            f"/dashboard/pages/{page.id}/edit/",
            "/dashboard/pages/new/",
            f"/dashboard/pages/{page.id}/sections/new/",
            f"/dashboard/sections/{section.id}/edit/",
            f"/dashboard/cards/{card.id}/edit/",
            "/dashboard/shared-sections/",
            f"/dashboard/shared-sections/{shared.id}/",
            "/dashboard/shared-sections/new/",
            f"/dashboard/page-sections/{placement.id}/edit/",
            "/dashboard/media/",
            "/dashboard/api/docs/",
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
        html = self.client.get(f"/dashboard/pages/{page.id}/").content.decode("utf-8")
        self.assertIn("Секции страницы", html)
        self.assertIn("HomeHeroSection", html)
        self.assertIn("HomeHeroCard", html)
        # The card editor shows only fields relevant to the card type.
        card_form = self.client.get(f"/dashboard/cards/{card.id}/edit/").content.decode("utf-8")
        self.assertIn("Показатель hero-экрана", card_form)
        self.assertNotIn("name=\"map_x\"", card_form)
        self.assertNotIn("name=\"price\"", card_form)
        self.assertIn("name=\"value\"", card_form)

    def test_html_page_create_and_edit_flow(self):
        response = self.client.post("/dashboard/pages/new/", {
            "title": "HTML страница", "slug": "html-page", "path": "/html-page/",
            "nav_label": "HTML", "description": "",
            "seo_title": "HTML SEO", "seo_description": "HTML description",
            "og_image": "", "og_image_path": "", "status": "draft", "order": 20,
            "is_visible": "on",
        })
        self.assertEqual(response.status_code, 302)
        page = Page.objects.get(slug="html-page")
        self.assertEqual(page.created_by, self.admin)
        self.assertEqual(page.path, "/html-page/")

        edit = self.client.post(f"/dashboard/pages/{page.id}/edit/", {
            "title": "HTML страница 2", "slug": "html-page", "path": "/html-page/",
            "nav_label": "HTML", "description": "Описание",
            "seo_title": "HTML SEO", "seo_description": "HTML description",
            "og_image": "", "og_image_path": "images/hero-home.ed0604ec69.webp",
            "status": "published", "order": 20, "is_visible": "on",
        })
        self.assertEqual(edit.status_code, 302)
        page.refresh_from_db()
        self.assertEqual(page.title, "HTML страница 2")
        self.assertEqual(page.updated_by, self.admin)

    def test_dashboard_page_editor_html_publish_action(self):
        response = self.client.post(f"/dashboard/pages/{self.home.id}/publish/")
        self.assertEqual(response.status_code, 302)
        response = self.client.post(f"/dashboard/pages/{self.home.id}/draft/")
        self.assertEqual(response.status_code, 302)
        self.home.refresh_from_db()
        self.assertEqual(self.home.status, Status.DRAFT)

    def test_card_form_preserves_hidden_technical_fields(self):
        section = Section.objects.get(page=self.home, section_type="home_hero")
        card = section.cards.order_by("order").first()
        original_config = dict(card.config)
        response = self.client.post(f"/dashboard/cards/{card.id}/edit/", {
            "card_type": "home_hero_card",
            "title": "года в туризме", "value": "32", "label": "года в туризме",
            "status": "draft", "order": "0", "is_visible": "on",
        })
        self.assertEqual(response.status_code, 302)
        card.refresh_from_db()
        self.assertEqual(card.config, original_config)
        self.assertEqual(card.status, "draft")
        self.assertTrue(card.is_visible)

    def test_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True, "status": "ok"})


# ---------------------------------------------------------------------------
# Custom authentication, password reset and user management
# ---------------------------------------------------------------------------

class AuthAndUserManagementTests(TestCase):
    PASSWORD = "test-pass-123"

    def setUp(self):
        self.admin = make_user("admin1", "admin")
        self.admin.email = "admin1@example.com"
        self.admin.save(update_fields=["email"])
        self.editor = make_user("editor1", "editor")
        self.editor.email = "editor1@example.com"
        self.editor.save(update_fields=["email"])
        self.viewer = make_user("viewer1", "viewer")
        self.client = Client()

    def test_custom_login_page_login_by_username_and_email(self):
        response = self.client.get("/login/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")
        self.assertIn("Вход в Dashboard", html)
        self.assertIn("Забыли пароль?", html)
        self.assertIn("dashboard.css", html)
        self.assertNotIn("/admin/login/", html)

        response = self.client.post("/login/", {
            "username": "admin1", "password": self.PASSWORD,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/dashboard/")
        self.assertEqual(self.client.get("/dashboard/pages/").status_code, 200)
        self.client.post("/logout/")

        response = self.client.post("/login/", {
            "username": "admin1@example.com", "password": self.PASSWORD,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/dashboard/")

    def test_login_errors_and_safe_next_redirect(self):
        response = self.client.post("/login/", {
            "username": "admin1", "password": "wrong-password",
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn("Неверный логин или пароль", response.content.decode("utf-8"))
        self.assertFalse(response.wsgi_request.user.is_authenticated)

        response = self.client.post("/login/?next=/dashboard/users/", {
            "username": "admin1", "password": self.PASSWORD, "next": "/dashboard/users/",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/dashboard/users/")

        self.client.post("/logout/")
        response = self.client.post("/login/?next=https://evil.example/", {
            "username": "admin1", "password": self.PASSWORD, "next": "https://evil.example/",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/dashboard/")

    def test_anonymous_dashboard_redirects_to_custom_login(self):
        response = self.client.get("/dashboard/pages/")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/login/?next="))

    def test_logout_requires_post_and_clears_session(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get("/dashboard/pages/").status_code, 200)
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        response = self.client.post("/logout/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/login/")
        self.assertEqual(self.client.get("/dashboard/pages/").status_code, 302)

    def test_admin_user_list_and_create(self):
        self.client.force_login(self.admin)
        response = self.client.get("/dashboard/users/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")
        self.assertIn("admin1", html)
        self.assertIn("editor1", html)
        self.assertIn("Пользователи Dashboard", html)

        response = self.client.post("/dashboard/users/new/", {
            "username": "newuser",
            "email": "newuser@example.com",
            "first_name": "Новый",
            "last_name": "Пользователь",
            "role": "editor",
            "is_active": "on",
            "password1": "StrongPass12345",
            "password2": "StrongPass12345",
        })
        self.assertEqual(response.status_code, 302)
        created = User.objects.get(username="newuser")
        self.assertEqual(created.email, "newuser@example.com")
        self.assertTrue(created.check_password("StrongPass12345"))
        self.assertTrue(created.groups.filter(name="editor").exists())
        self.assertTrue(created.is_active)

        # Duplicate e-mail is rejected.
        response = self.client.post("/dashboard/users/new/", {
            "username": "otheruser",
            "email": "newuser@example.com",
            "role": "viewer",
            "is_active": "on",
            "password1": "StrongPass12345",
            "password2": "StrongPass12345",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="otheruser").exists())
        self.assertIn("Пользователь с таким e-mail уже существует", response.content.decode("utf-8"))

    def test_admin_edits_role_user_and_changes_password(self):
        self.client.force_login(self.admin)
        response = self.client.post(f"/dashboard/users/{self.editor.id}/edit/", {
            "username": "editor1",
            "email": "editor1@example.com",
            "first_name": "Редактор",
            "last_name": "Обновлённый",
            "role": "viewer",
            "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        self.editor.refresh_from_db()
        self.assertEqual(self.editor.first_name, "Редактор")
        self.assertTrue(self.editor.groups.filter(name="viewer").exists())
        self.assertFalse(self.editor.groups.filter(name="editor").exists())

        response = self.client.get(f"/dashboard/users/{self.editor.id}/password/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Новый пароль", response.content.decode("utf-8"))
        response = self.client.post(f"/dashboard/users/{self.editor.id}/password/", {
            "new_password1": "AnotherStrong123",
            "new_password2": "AnotherStrong123",
        })
        self.assertEqual(response.status_code, 302)
        self.editor.refresh_from_db()
        self.assertTrue(self.editor.check_password("AnotherStrong123"))

        self.client.post("/logout/")
        response = self.client.post("/login/", {
            "username": "editor1", "password": "AnotherStrong123",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/dashboard/")

    def test_admin_deletes_user_and_guards_own_account(self):
        self.client.force_login(self.admin)
        # Self-deletion is blocked.
        response = self.client.post(f"/dashboard/users/{self.admin.id}/delete/")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

        response = self.client.get(f"/dashboard/users/{self.viewer.id}/delete/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Удалить пользователя", response.content.decode("utf-8"))
        response = self.client.post(f"/dashboard/users/{self.viewer.id}/delete/")
        self.assertEqual(response.status_code, 302)
        self.assertFalse(User.objects.filter(pk=self.viewer.pk).exists())

    def test_non_superuser_admin_cannot_delete_superuser(self):
        root = make_user("root", superuser=True)
        self.client.force_login(self.admin)
        response = self.client.post(f"/dashboard/users/{root.id}/delete/")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(pk=root.pk).exists())

    def test_user_management_is_admin_only(self):
        for user in (self.editor, self.viewer):
            self.client.force_login(user)
            self.assertEqual(self.client.get("/dashboard/users/").status_code, 403)
            self.assertEqual(self.client.get("/dashboard/users/new/").status_code, 403)
            self.assertEqual(self.client.get(f"/dashboard/users/{self.admin.id}/edit/").status_code, 403)
            self.assertEqual(self.client.get(f"/dashboard/users/{self.admin.id}/password/").status_code, 403)
            self.assertEqual(self.client.get(f"/dashboard/users/{self.admin.id}/delete/").status_code, 403)
            # Every role can change their own password.
            self.assertEqual(self.client.get("/dashboard/account/password/").status_code, 200)
            self.client.post("/logout/")

    def test_current_user_password_change(self):
        self.client.force_login(self.viewer)
        response = self.client.get("/dashboard/account/password/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Смена пароля", response.content.decode("utf-8"))

        response = self.client.post("/dashboard/account/password/", {
            "old_password": "wrong-password",
            "new_password1": "VeryStrongPass123",
            "new_password2": "VeryStrongPass123",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.viewer.check_password("VeryStrongPass123"))

        response = self.client.post("/dashboard/account/password/", {
            "old_password": self.PASSWORD,
            "new_password1": "VeryStrongPass123",
            "new_password2": "VeryStrongPass123",
        })
        self.assertEqual(response.status_code, 302)
        self.viewer.refresh_from_db()
        self.assertTrue(self.viewer.check_password("VeryStrongPass123"))
        # Session stays active after changing the password.
        self.assertEqual(self.client.get("/dashboard/pages/").status_code, 200)

        self.client.post("/logout/")
        self.assertEqual(self.client.post("/login/", {
            "username": "viewer1", "password": self.PASSWORD,
        }).status_code, 200)
        self.assertEqual(self.client.post("/login/", {
            "username": "viewer1", "password": "VeryStrongPass123",
        }).status_code, 302)

    def test_admin_guards_last_admin_and_self_role(self):
        self.client.force_login(self.admin)
        response = self.client.post(f"/dashboard/users/{self.admin.id}/edit/", {
            "username": "admin1",
            "email": "admin1@example.com",
            "first_name": "",
            "last_name": "",
            "role": "viewer",
            "is_active": "on",
        })
        self.assertEqual(response.status_code, 200)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.groups.filter(name="admin").exists())

        response = self.client.post(f"/dashboard/users/{self.admin.id}/edit/", {
            "username": "admin1",
            "email": "admin1@example.com",
            "first_name": "",
            "last_name": "",
            "role": "admin",
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.admin.is_active)

    def test_custom_password_reset_flow(self):
        self.client.post("/password-reset/", {"email": "unknown@example.com"})
        self.assertEqual(len(mail.outbox), 0)
        mail.outbox.clear()

        response = self.client.post("/password-reset/", {"email": "editor1@example.com"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/password-reset/done/")
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertIn("Сброс пароля", message.subject)
        self.assertTrue(message.alternatives, "HTML-версия письма должна быть отправлена")

        match = re.search(r"https?://testserver(/reset/[^\s<\"']+)", message.body)
        self.assertIsNotNone(match)
        link_path = match.group(1).replace("&amp;", "&")

        response = self.client.get(link_path, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Новый пароль", response.content.decode("utf-8"))
        final_path = response.request["PATH_INFO"]

        response = self.client.post(final_path, {
            "new_password1": "ResetStrongPass123",
            "new_password2": "ResetStrongPass123",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/reset/done/")
        self.editor.refresh_from_db()
        self.assertTrue(self.editor.check_password("ResetStrongPass123"))
        self.assertContains(self.client.get(response.url), "Пароль изменён")

        # Invalid or reused token shows the safe error page.
        invalid = self.client.get("/reset/invalid/invalid-token/")
        self.assertEqual(invalid.status_code, 200)
        self.assertIn("Ссылка устарела", invalid.content.decode("utf-8"))

    def test_password_reset_pages_are_branded_and_link_back(self):
        for url, needle in (
            ("/password-reset/", "Забыли пароль?"),
            ("/password-reset/done/", "Проверьте почту"),
            ("/reset/done/", "Пароль изменён"),
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
            html = response.content.decode("utf-8")
            self.assertIn(needle, html)
            self.assertIn("Контент-панель", html)
            self.assertIn("dashboard.css", html)


# ---------------------------------------------------------------------------
# Site inquiries in the dashboard
# ---------------------------------------------------------------------------

class InquiryDashboardTests(TestCase):
    def setUp(self):
        from website.models import Inquiry
        from website.constants import TOKEN_SALT

        self.Inquiry = Inquiry
        self.token_salt = TOKEN_SALT
        self.admin = make_user("inq_admin", "admin")
        self.editor = make_user("inq_editor", "editor")
        self.viewer = make_user("inq_viewer", "viewer")
        self.client = Client()

    def submit_site_request(self, **overrides):
        from website.captcha import make_captcha
        captcha = make_captcha()
        payload = {
            "form-name": "trip-request",
            "source-page": "/",
            "submission-token": signing.dumps(str(uuid.uuid4()), salt=self.token_salt),
            "bot-field": "",
            "name": "Иван Тестов",
            "phone": "+7 (900) 123-45-67",
            "email": "ivan@example.com",
            "format": "Индивидуальная поездка",
            "dates": "12–15 сентября",
            "guests": "3",
            "comment": "Хотим в горы и к башням.",
            "program": "",
            "consent": "yes",
            "captcha_token": captcha["token"],
            "captcha": captcha["answer"],
        }
        payload.update(overrides)
        response = self.client.post(
            "/inquiries/submit/", payload, HTTP_ACCEPT="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        return self.Inquiry.objects.order_by("-pk").first()

    def test_request_from_site_is_visible_in_dashboard_for_admin_and_editor(self):
        inquiry = self.submit_site_request()
        self.client.force_login(self.admin)
        response = self.client.get("/dashboard/inquiries/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")
        self.assertIn("Заявки с сайта", html)
        self.assertIn("Иван Тестов", html)
        self.assertIn("+7 (900) 123-45-67", html)
        self.assertIn("ivan@example.com", html)
        self.assertIn("Индивидуальная поездка", html)
        self.assertIn("Новая", html)
        self.assertIn("dash-nav-count", html)

        detail = self.client.get(f"/dashboard/inquiries/{inquiry.id}/")
        self.assertEqual(detail.status_code, 200)
        detail_html = detail.content.decode("utf-8")
        self.assertIn("Хотим в горы и к башням.", detail_html)
        self.assertIn("12–15 сентября", detail_html)
        self.assertIn("Согласие на обработку персональных данных", detail_html)
        self.assertIn("Подтверждено", detail_html)

        self.client.force_login(self.editor)
        self.assertEqual(self.client.get("/dashboard/inquiries/").status_code, 200)
        self.assertEqual(self.client.get(f"/dashboard/inquiries/{inquiry.id}/").status_code, 200)

    def test_inquiry_status_notes_and_delete_permissions(self):
        inquiry = self.submit_site_request()
        self.client.force_login(self.admin)
        response = self.client.post(f"/dashboard/inquiries/{inquiry.id}/", {
            "status": "in_progress",
            "notes": "Позвонили, ждём подтверждения дат.",
        })
        self.assertEqual(response.status_code, 302)
        inquiry.refresh_from_db()
        self.assertEqual(inquiry.status, "in_progress")
        self.assertEqual(inquiry.notes, "Позвонили, ждём подтверждения дат.")

        # Filtering by status, form and search query.
        self.assertEqual(self.client.get("/dashboard/inquiries/?status=in_progress").status_code, 200)
        self.assertContains(self.client.get("/dashboard/inquiries/?status=in_progress"), "Иван Тестов")
        self.assertNotContains(self.client.get("/dashboard/inquiries/?status=closed"), "Иван Тестов")
        self.assertContains(self.client.get("/dashboard/inquiries/?q=башням"), "Иван Тестов")
        self.assertContains(self.client.get("/dashboard/inquiries/?form_name=contact-request"), "По фильтру заявок не найдено")

        # Viewer cannot access inquiries; editor cannot delete; admin can.
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get("/dashboard/inquiries/").status_code, 403)
        self.assertEqual(self.client.get(f"/dashboard/inquiries/{inquiry.id}/").status_code, 403)
        self.client.force_login(self.editor)
        self.assertEqual(self.client.post(f"/dashboard/inquiries/{inquiry.id}/delete/").status_code, 403)
        self.assertTrue(self.Inquiry.objects.filter(pk=inquiry.pk).exists())
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(f"/dashboard/inquiries/{inquiry.id}/delete/").status_code, 200)
        self.assertEqual(self.client.post(f"/dashboard/inquiries/{inquiry.id}/delete/").status_code, 302)
        self.assertFalse(self.Inquiry.objects.filter(pk=inquiry.pk).exists())

    def test_contact_form_request_also_appears_in_dashboard(self):
        inquiry = self.submit_site_request(**{
            "form-name": "contact-request",
            "source-page": "/contacts/",
            "format": "Частная поездка",
            "name": "Анна Контакт",
            "phone": "+7 (900) 555-44-33",
            "email": "anna@example.com",
        })
        self.client.force_login(self.admin)
        html = self.client.get("/dashboard/inquiries/").content.decode("utf-8")
        self.assertIn("Анна Контакт", html)
        self.assertIn("Форма на странице контактов", html)
        self.assertIn("/dashboard/inquiries/", html)
        detail = self.client.get(f"/dashboard/inquiries/{inquiry.id}/").content.decode("utf-8")
        self.assertIn("Форма на странице контактов", detail)

    def test_anonymous_cannot_view_inquiries(self):
        response = self.client.get("/dashboard/inquiries/")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/login/"))

    def test_opening_inquiry_marks_it_read_and_clears_sidebar_badge(self):
        inquiry = self.submit_site_request(name="Клиент для прочтения")
        self.assertFalse(inquiry.is_read)
        self.client.force_login(self.admin)

        # Before opening there is an unread badge in the sidebar.
        pages_html = self.client.get("/dashboard/pages/").content.decode("utf-8")
        self.assertIn("dash-nav-count", pages_html)
        list_html = self.client.get("/dashboard/inquiries/").content.decode("utf-8")
        self.assertIn("inquiry-new-row", list_html)

        # Opening the inquiry marks it as read and removes the red badge.
        self.assertEqual(self.client.get(f"/dashboard/inquiries/{inquiry.id}/").status_code, 200)
        inquiry.refresh_from_db()
        self.assertTrue(inquiry.is_read)
        pages_html = self.client.get("/dashboard/pages/").content.decode("utf-8")
        self.assertNotIn("dash-nav-count", pages_html)
        list_html = self.client.get("/dashboard/inquiries/").content.decode("utf-8")
        self.assertNotIn("inquiry-new-row", list_html)

        # A new incoming inquiry shows the badge again.
        second = self.submit_site_request(name="Второй клиент")
        self.assertFalse(second.is_read)
        pages_html = self.client.get("/dashboard/pages/").content.decode("utf-8")
        self.assertIn("dash-nav-count", pages_html)
        self.assertIn(">1<", pages_html)


# ---------------------------------------------------------------------------
# Main menu management
# ---------------------------------------------------------------------------
    def test_admin_bulk_delete_inquiries_with_selection_and_guards(self):
        first = self.submit_site_request(name="Первый Клиент", email="first@example.com")
        second = self.submit_site_request(name="Второй Клиент", email="second@example.com")
        third = self.submit_site_request(name="Третий Клиент", email="third@example.com")

        self.client.force_login(self.admin)
        html = self.client.get("/dashboard/inquiries/").content.decode("utf-8")
        self.assertIn('data-select-all', html)
        self.assertIn('name="ids"', html)
        self.assertIn(f'value="{first.id}"', html)
        self.assertIn("/dashboard/inquiries/bulk-delete/", html)
        self.assertIn(f"/dashboard/inquiries/{first.id}/delete/", html)

        # Empty selection is rejected without deleting anything.
        response = self.client.post("/dashboard/inquiries/bulk-delete/", {})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.Inquiry.objects.count(), 3)

        # Admin deletes two selected inquiries in one request.
        response = self.client.post("/dashboard/inquiries/bulk-delete/", {
            "ids": [first.id, second.id],
            "next": "/dashboard/inquiries/?status=new",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/dashboard/inquiries/?status=new")
        self.assertFalse(self.Inquiry.objects.filter(pk=first.pk).exists())
        self.assertFalse(self.Inquiry.objects.filter(pk=second.pk).exists())
        self.assertTrue(self.Inquiry.objects.filter(pk=third.pk).exists())

        # Editor and viewer cannot delete in bulk, and GET is not allowed.
        self.client.force_login(self.editor)
        self.assertEqual(self.client.post("/dashboard/inquiries/bulk-delete/", {
            "ids": [third.id],
        }).status_code, 403)
        self.assertTrue(self.Inquiry.objects.filter(pk=third.pk).exists())
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.post("/dashboard/inquiries/bulk-delete/", {
            "ids": [third.id],
        }).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/dashboard/inquiries/bulk-delete/").status_code, 405)

        # Single deletion from the list opens confirmation and deletes after POST.
        response = self.client.get(f"/dashboard/inquiries/{third.id}/delete/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Удалить заявку", response.content.decode("utf-8"))
        response = self.client.post(f"/dashboard/inquiries/{third.id}/delete/")
        self.assertEqual(response.status_code, 302)
        self.assertFalse(self.Inquiry.objects.filter(pk=third.pk).exists())

class MenuManagementTests(JsonApiMixin, TestCase):
    def setUp(self):
        self.admin = make_user("menu_admin", "admin")
        self.editor = make_user("menu_editor", "editor")
        self.viewer = make_user("menu_viewer", "viewer")
        self.client = Client()

    def test_menu_list_create_edit_toggle_reorder_delete(self):
        self.client.force_login(self.admin)
        response = self.client.get("/dashboard/menu/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Меню сайта", response.content.decode("utf-8"))

        response = self.client.post("/dashboard/menu/new/", {
            "label": "Афиша",
            "url": "/programs/",
            "order": "0",
            "status": "published",
            "is_visible": "on",
        })
        self.assertEqual(response.status_code, 302)
        first = MenuItem.objects.get(label="Афиша")
        self.assertEqual(first.url, "/programs/")
        self.assertEqual(first.created_by, self.admin)
        self.assertTrue(first.is_visible)
        self.assertFalse(first.open_in_new_tab)

        response = self.client.post("/dashboard/menu/new/", {
            "label": "Вторая ссылка",
            "url": "https://example.com",
            "order": "1",
            "status": "published",
            "is_visible": "on",
            "open_in_new_tab": "on",
        })
        self.assertEqual(response.status_code, 302)
        second = MenuItem.objects.get(label="Вторая ссылка")
        self.assertTrue(second.open_in_new_tab)

        # Invalid URL is rejected.
        response = self.client.post("/dashboard/menu/new/", {
            "label": "Плохая ссылка",
            "url": "javascript:alert(1)",
            "order": "2",
            "status": "published",
            "is_visible": "on",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(MenuItem.objects.filter(label="Плохая ссылка").exists())

        # Editing updates label, URL, status, and order.
        response = self.client.post(f"/dashboard/menu/{first.id}/edit/", {
            "label": "Программы и афиша",
            "url": "/programs/",
            "order": "3",
            "status": "draft",
            "is_visible": "on",
        })
        self.assertEqual(response.status_code, 302)
        first.refresh_from_db()
        self.assertEqual(first.label, "Программы и афиша")
        self.assertEqual(first.status, Status.DRAFT)
        self.assertEqual(first.order, 3)
        self.assertEqual(first.updated_by, self.admin)

        # Toggle visibility.
        self.client.post(f"/dashboard/menu/{first.id}/toggle/")
        first.refresh_from_db()
        self.assertFalse(first.is_visible)
        self.client.post(f"/dashboard/menu/{first.id}/toggle/")
        first.refresh_from_db()
        self.assertTrue(first.is_visible)

        # Drag-and-drop reorder.
        ids = list(MenuItem.objects.order_by("order", "id").values_list("pk", flat=True))
        response = self.post_json("/dashboard/menu/reorder/", {"ids": list(reversed(ids))})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.assertEqual(
            list(MenuItem.objects.order_by("order").values_list("pk", flat=True)),
            list(reversed(ids)),
        )
        self.assertEqual(self.post_json("/dashboard/menu/reorder/", {"ids": [first.id]}).status_code, 400)

        # Delete with confirmation.
        self.assertEqual(self.client.get(f"/dashboard/menu/{second.id}/delete/").status_code, 200)
        response = self.client.post(f"/dashboard/menu/{second.id}/delete/")
        self.assertEqual(response.status_code, 302)
        self.assertFalse(MenuItem.objects.filter(pk=second.pk).exists())

    def test_menu_permissions_and_context(self):
        item = MenuItem.objects.create(
            label="Меню из админки", url="/programs/", order=0,
            status=Status.PUBLISHED, is_visible=True,
        )
        self.client.force_login(self.editor)
        self.assertEqual(self.client.get("/dashboard/menu/").status_code, 200)
        self.assertEqual(self.client.post("/dashboard/menu/new/", {
            "label": "Редакторская ссылка", "url": "/contacts/", "order": "1",
            "status": "published", "is_visible": "on",
        }).status_code, 302)
        self.assertTrue(MenuItem.objects.filter(label="Редакторская ссылка").exists())

        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get("/dashboard/menu/").status_code, 403)
        self.assertEqual(self.client.post("/dashboard/menu/new/", {
            "label": "Нельзя", "url": "/", "order": "0", "status": "published", "is_visible": "on",
        }).status_code, 403)

        # Only published and visible items reach the template context.
        MenuItem.objects.create(label="Черновик меню", url="/draft/", order=1, status=Status.DRAFT, is_visible=True)
        MenuItem.objects.create(label="Скрытая ссылка", url="/hidden/", order=2, status=Status.PUBLISHED, is_visible=False)
        from website.context_processors import site_context
        from django.test import RequestFactory
        request = RequestFactory().get("/")
        items = site_context(request)["menu_items"]
        self.assertEqual([entry.label for entry in items], ["Меню из админки", "Редакторская ссылка"])
        self.assertEqual(items[0].pk, item.pk)

