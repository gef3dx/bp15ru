import json
import re
import uuid
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail, signing
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from website.captcha import make_captcha
from website.constants import PAGE_PATHS, TOKEN_SALT
from website.forms import InquiryForm
from website.models import Inquiry, SubmissionRateBucket
from website.services import notify_inquiry

class TextParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts = []; self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}: self.skip += 1
    def handle_endtag(self, tag):
        if tag in {"script", "style"}: self.skip = max(0, self.skip - 1)
    def handle_data(self, data):
        if not self.skip and data.strip(): self.parts.append(data.strip())

def norm(text):
    return " ".join(text.split())

def token():
    return signing.dumps(str(uuid.uuid4()), salt=TOKEN_SALT)

def payload(**changes):
    captcha = make_captcha()
    data = {"form-name": "trip-request", "source-page": "/", "submission-token": token(),
            "bot-field": "", "name": "Тестовый посетитель", "phone": "+7 (900) 000-00-00",
            "email": "visitor@example.test", "format": "Индивидуальная поездка", "dates": "12–15 сентября",
            "guests": "3", "comment": "Тестовая заявка, без отправки реальной почты.", "program": "", "consent": "yes",
            "captcha_token": captcha["token"], "captcha": captcha["answer"]}
    data.update(changes);return data

class PagesTests(SimpleTestCase):
    def test_all_pages_and_original_texts(self):
        originals = json.loads((settings.BASE_DIR / "docs/original_page_texts.json").read_text(encoding="utf-8"))
        for path in PAGE_PATHS:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                html = response.content.decode()
                self.assertNotIn("data-netlify", html)
                self.assertIn('name="csrfmiddlewaretoken"', html)
                parser = TextParser(); parser.feed(html)
                name = "home" if path == "/" else path.strip("/")
                rendered = norm(" ".join(parser.parts))
                # Captcha image/token is generated on each render; label is checked separately.
                rendered = norm(rendered.replace("Защита от спама", ""))
                self.assertEqual(rendered, norm(originals[name]))
                self.assertIn("no-store", response.headers.get("Cache-Control", ""))

    def test_legacy_and_slash_redirects(self):
        for path in PAGE_PATHS:
            legacy = path + "index.html"
            self.assertRedirects(self.client.get(legacy), path, status_code=301)
        self.assertRedirects(self.client.get("/bureau"), "/bureau/", status_code=301)

    def test_sitemap(self):
        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        for path in PAGE_PATHS:
            self.assertContains(response, "https://example.test" + path)
        self.assertContains(self.client.get("/robots.txt"), "Disallow: /admin/")

    @override_settings(DEBUG=False)
    def test_original_404(self):
        response = self.client.get("/missing-page/")
        self.assertContains(response, "Здесь нет маршрута.", status_code=404)

    def test_success_page(self):
        self.assertContains(self.client.get("/success.html"), "Спасибо.")

    def test_submit_get_not_allowed(self):
        self.assertEqual(self.client.get(reverse("website:inquiry_submit")).status_code, 405)

    def test_privacy_page_and_cookie_notice(self):
        response = self.client.get("/privacy/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Политика обработки персональных данных")
        self.assertContains(response, "cookie")
        self.assertContains(response, "info@bp15.ru")

        home = self.client.get("/")
        self.assertContains(home, 'id="cookie-notice"')
        self.assertContains(home, 'data-cookie-accept')
        self.assertContains(home, 'href="/privacy/"')

    def test_request_forms_are_enabled_with_personal_data_consent(self):
        home = self.client.get("/").content.decode()
        self.assertIn('name="trip-request"', home)
        self.assertNotIn("<!--<div aria-hidden=\"true\" aria-labelledby=\"request-title\"", home)
        self.assertIn('data-consent-submit', home)
        self.assertIn('name="captcha"', home)
        self.assertIn('name="captcha_token"', home)
        self.assertIn("Защита от спама", home)
        self.assertIn("data:image/png;base64,", home)
        self.assertIn('class="captcha-image"', home)
        self.assertIn("Политикой обработки персональных данных", home)
        self.assertIn('href="/privacy/"', home)

        contacts = self.client.get("/contacts/").content.decode()
        self.assertIn('name="contact-request"', contacts)
        self.assertNotIn("<!--<form", contacts)
        self.assertIn('data-consent-submit', contacts)
        self.assertIn('name="captcha"', contacts)
        self.assertIn('name="captcha_token"', contacts)
        self.assertIn("Защита от спама", contacts)
        self.assertIn("Политикой обработки персональных данных", contacts)

class PublicContentFromDashboardTests(TestCase):
    def test_public_home_blocks_are_rendered_from_dashboard_content(self):
        from dashboard.models import Card, Page, Section, Status

        page = Page.objects.create(
            title="Главная из админки", slug="home", path="/",
            status=Status.PUBLISHED, is_visible=True,
            seo_title="SEO из админки", seo_description="Описание из админки",
        )
        hero = Section.objects.create(
            page=page, section_type="home_hero", order=0, status=Status.PUBLISHED, is_visible=True,
            eyebrow="Надзаголовок из админки",
            title="Заголовок hero из админки",
            subtitle="Подзаголовок hero из админки",
            cta_label="Кнопка из админки", cta_url="#",
            secondary_cta_label="Вторая кнопка", secondary_cta_url="/programs/",
            background_image_path="images/hero-home.ed0604ec69.webp",
        )
        Card.objects.create(
            section=hero, card_type="home_hero_card", order=0,
            title="показателей", value="99", label="тестовых показателей",
            status=Status.PUBLISHED, is_visible=True,
        )
        trust = Section.objects.create(
            page=page, section_type="home_trust", order=1, status=Status.PUBLISHED, is_visible=True,
            eyebrow="Eyebrow доверия", title="Заголовок доверия из админки",
        )
        Card.objects.create(
            section=trust, card_type="home_trust_card", order=0,
            title="Причина из админки", text="Текст причины из админки", value="01",
            status=Status.PUBLISHED, is_visible=True,
        )
        Card.objects.create(
            section=trust, card_type="home_trust_card", order=1,
            title="Черновик карточки", text="Не должен показываться",
            status=Status.DRAFT, is_visible=True,
        )
        Card.objects.create(
            section=trust, card_type="home_trust_card", order=2,
            title="Скрытая карточка", text="Не должна показываться",
            status=Status.PUBLISHED, is_visible=False,
        )

        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Заголовок hero из админки", html)
        self.assertIn("Подзаголовок hero из админки", html)
        self.assertIn("Кнопка из админки", html)
        self.assertIn("Причина из админки", html)
        self.assertIn("Текст причины из админки", html)
        self.assertIn("тестовых показателей", html)
        self.assertNotIn("Осетия с теми, кто здесь дома.", html)
        self.assertNotIn("Черновик карточки", html)
        self.assertNotIn("Скрытая карточка", html)
        self.assertIn('id="cookie-notice"', html)
        self.assertIn('name="trip-request"', html)

        hero.title = "Новый заголовок hero"
        hero.save()
        response = self.client.get("/")
        self.assertIn("Новый заголовок hero", response.content.decode())
        self.assertNotIn("Заголовок hero из админки", response.content.decode())

        trust.status = Status.DRAFT
        trust.save(update_fields=["status"])
        html = self.client.get("/").content.decode()
        self.assertNotIn("Причина из админки", html)

        # Unpublished page falls back to the static template.
        page.status = Status.DRAFT
        page.save(update_fields=["status"])
        html = self.client.get("/").content.decode()
        self.assertIn("Осетия с теми, кто здесь дома.", html)

    def test_contacts_form_block_renders_real_form_from_dashboard(self):
        from dashboard.models import Page, Section, Status

        page = Page.objects.create(
            title="Контакты из админки", slug="contacts", path="/contacts/",
            status=Status.PUBLISHED, is_visible=True,
            seo_title="SEO", seo_description="Описание",
        )
        Section.objects.create(
            page=page, section_type="contacts_form", order=0,
            status=Status.PUBLISHED, is_visible=True,
            eyebrow="Запрос из админки", title="Форма из админки",
        )
        response = self.client.get("/contacts/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Форма из админки", html)
        self.assertIn("Запрос из админки", html)
        self.assertIn('name="contact-request"', html)
        self.assertIn('data-django-form', html)
        self.assertIn('data-consent-submit', html)
        self.assertIn('href="/privacy/"', html)

    def test_contacts_channels_and_form_render_in_single_contact_layout(self):
        from dashboard.models import Card, Page, Section, Status

        page = Page.objects.create(
            title="Контакты", slug="contacts", path="/contacts/",
            status=Status.PUBLISHED, is_visible=True,
            seo_title="SEO", seo_description="Описание",
        )
        channels = Section.objects.create(
            page=page, section_type="contacts_channels", order=0,
            status=Status.PUBLISHED, is_visible=True,
            eyebrow="Связаться с БЮРО", title="Начнем с задачи.",
            subtitle="Можно позвонить или написать.",
        )
        Card.objects.create(
            section=channels, card_type="contact_channel_card", order=0,
            icon="☎", label="Телефон", title="+7 (928) 938-40-04",
            link_url="tel:+79289384004", status=Status.PUBLISHED, is_visible=True,
        )
        Section.objects.create(
            page=page, section_type="contacts_form", order=1,
            status=Status.PUBLISHED, is_visible=True,
            eyebrow="Запрос программы", title="Расскажите о поездке",
        )
        html = self.client.get("/contacts/").content.decode()
        self.assertIn('class="contact-layout"', html)
        self.assertIn("Начнем с задачи.", html)
        self.assertIn("+7 (928) 938-40-04", html)
        self.assertIn("Расскажите о поездке", html)
        self.assertIn('class="contact-card', html)
        self.assertLess(html.index("Начнем с задачи."), html.index("Расскажите о поездке"))
        self.assertEqual(html.count('name="contact-request"'), 1)


class MenuContentFromDashboardTests(TestCase):
    def test_public_header_mobile_and_footer_use_menu_items_from_dashboard(self):
        from dashboard.models import Card, MenuItem, Page, Section, Status

        page = Page.objects.create(
            title="Главная", slug="home", path="/",
            status=Status.PUBLISHED, is_visible=True,
            seo_title="SEO", seo_description="Описание",
        )
        hero = Section.objects.create(
            page=page, section_type="home_hero", order=0,
            status=Status.PUBLISHED, is_visible=True,
            title="Заголовок", subtitle="Подзаголовок",
        )
        Card.objects.create(
            section=hero, card_type="home_hero_card", order=0,
            title="гостей", value="10", label="гостей",
            status=Status.PUBLISHED, is_visible=True,
        )
        MenuItem.objects.create(label="Главная ссылка", url="/programs/", order=0, status=Status.PUBLISHED, is_visible=True)
        MenuItem.objects.create(label="Внешняя ссылка", url="https://example.com", order=1, status=Status.PUBLISHED, is_visible=True, open_in_new_tab=True)
        MenuItem.objects.create(label="Черновик меню", url="/draft/", order=2, status=Status.DRAFT, is_visible=True)
        MenuItem.objects.create(label="Скрытая меню", url="/hidden/", order=3, status=Status.PUBLISHED, is_visible=False)

        html = self.client.get("/").content.decode()
        self.assertIn("Главная ссылка", html)
        self.assertIn('href="/programs/"', html)
        self.assertIn("Внешняя ссылка", html)
        self.assertIn('href="https://example.com"', html)
        self.assertIn('target="_blank"', html)
        self.assertNotIn("Черновик меню", html)
        self.assertNotIn("Скрытая меню", html)
        # Header, mobile menu and footer each contain the visible menu links.
        self.assertGreaterEqual(html.count('href="/programs/"'), 3)
        self.assertGreaterEqual(html.count('href="https://example.com"'), 3)

        # Privacy page uses the same menu too.
        privacy = self.client.get("/privacy/").content.decode()
        self.assertIn("Главная ссылка", privacy)
        self.assertIn("Внешняя ссылка", privacy)
        self.assertNotIn("Черновик меню", privacy)


class PrivacyPageContentTests(TestCase):
    def test_privacy_page_uses_published_dashboard_content(self):
        from dashboard.models import Card, Page, Section, Status

        page = Page.objects.create(
            title="Политика конфиденциальности", slug="privacy", path="/privacy/",
            status=Status.PUBLISHED, is_visible=True,
            seo_title="SEO", seo_description="Описание",
        )
        section = Section.objects.create(
            page=page, section_type="privacy_policy",
            title="Редактируемая политика", subtitle="Подзаголовок из Dashboard",
            description="Редакция от сегодня",
            status=Status.PUBLISHED, is_visible=True,
        )
        Card.objects.create(
            section=section, card_type="privacy_policy_card",
            title="1. Тестовый раздел", text="Текст из Dashboard.",
            bullets="Пункт один\nПункт два", status=Status.PUBLISHED, is_visible=True,
        )
        response = self.client.get("/privacy/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Редактируемая политика", html)
        self.assertIn("Подзаголовок из Dashboard", html)
        self.assertIn("1. Тестовый раздел", html)
        self.assertIn("Текст из Dashboard.", html)
        self.assertIn("Пункт два", html)
        self.assertIn("Редакция от сегодня", html)

        # Draft content is not shown publicly; the default policy is used.
        section.status = Status.DRAFT
        section.save(update_fields=["status"])
        response = self.client.get("/privacy/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Политика обработки персональных данных", html)
        self.assertNotIn("Редактируемая политика", html)


class InquiryTests(TestCase):
    def post(self, data=None, **kwargs):
        return self.client.post(reverse("website:inquiry_submit"), payload() if data is None else data, HTTP_ACCEPT="application/json", **kwargs)

    def test_manager_email_is_always_in_recipients(self):
        self.assertIn("manager@bp15.ru", settings.INQUIRY_RECIPIENTS)

    @override_settings(INQUIRY_EMAIL_ENABLED=True, INQUIRY_RECIPIENTS=["manager@bp15.ru"])
    def test_new_inquiry_is_emailed_to_manager(self):
        mail.outbox.clear()
        data = payload()
        response = self.post(data)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertIn("manager@bp15.ru", sent.to)
        self.assertIn("новая заявка", sent.subject.lower())
        self.assertIn(data["name"], sent.body)

    def test_captcha_blocks_missing_and_wrong_answer(self):
        from website.models import Inquiry

        missing = payload(**{"captcha": ""})
        response = self.client.post(reverse("website:inquiry_submit"), missing, HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("captcha", response.json()["errors"])
        self.assertEqual(Inquiry.objects.count(), 0)

        wrong = make_captcha()
        bad_answer = "999" if wrong["answer"] != "999" else "998"
        response = self.client.post(
            reverse("website:inquiry_submit"),
            payload(**{"captcha_token": wrong["token"], "captcha": bad_answer}),
            HTTP_ACCEPT="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("captcha", response.json()["errors"])
        self.assertEqual(Inquiry.objects.count(), 0)

        bad_token = self.client.post(
            reverse("website:inquiry_submit"),
            payload(**{"captcha_token": "broken-token", "captcha": "5"}),
            HTTP_ACCEPT="application/json",
        )
        self.assertEqual(bad_token.status_code, 400)
        self.assertIn("captcha", bad_token.json()["errors"])
        self.assertEqual(Inquiry.objects.count(), 0)


    def test_save_trip(self):
        response = self.post()
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()["ok"])
        self.assertEqual(response.json()["redirect_url"], "/success.html")
        item = Inquiry.objects.get()
        self.assertEqual(item.name, "Тестовый посетитель")
        self.assertEqual(item.guests, 3)
        self.assertTrue(item.consent)
        self.assertEqual(item.email_status, "disabled")

    def test_contact_form(self):
        response = self.post(payload(**{"form-name": "contact-request", "source-page": "/contacts/", "format": "Частная поездка"}))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Inquiry.objects.get().form_name, "contact-request")

    def test_empty_optional_fields(self):
        self.assertEqual(self.post(payload(email="", dates="", guests="", comment="")).status_code, 201)
        self.assertIsNone(Inquiry.objects.get().guests)

    def test_validation(self):
        bad = [{"name": "   "}, {"phone": "abc"}, {"email": "invalid"}, {"guests": "0"},
               {"guests": "1.5"}, {"consent": "false"}, {"comment": "a" * 4001},
               {"format": "unknown"}, {"source-page": "https://untrusted.example/"}, {"form-name": "unknown"}]
        for changes in bad:
            with self.subTest(changes=list(changes)):
                self.assertEqual(self.post(payload(**changes)).status_code, 400)
        self.assertFalse(Inquiry.objects.exists())

    def test_honeypot(self):
        self.assertEqual(self.post(payload(**{"bot-field": "filled"})).status_code, 400)
        self.assertFalse(Inquiry.objects.exists())

    def test_invalid_token(self):
        self.assertEqual(self.post(payload(**{"submission-token": "tampered"})).status_code, 400)
        self.assertFalse(Inquiry.objects.exists())

    def test_expired_token(self):
        with patch("django.core.signing.time.time", return_value=1):
            expired = token()
        self.assertEqual(self.post(payload(**{"submission-token": expired})).status_code, 400)

    def test_idempotent_retry(self):
        data = payload()
        self.assertEqual(self.post(data).status_code, 201)
        self.assertEqual(self.post(data).status_code, 200)
        self.assertEqual(Inquiry.objects.count(), 1)

    def test_reused_token_changed_payload(self):
        data = payload(); self.post(data); data["name"] = "Другое имя"
        self.assertEqual(self.post(data).status_code, 409)
        self.assertEqual(Inquiry.objects.count(), 1)

    @override_settings(INQUIRY_RATE_LIMIT=2)
    def test_rate_limit(self):
        self.assertEqual(self.post().status_code, 201)
        self.assertEqual(self.post().status_code, 201)
        limited = self.post()
        self.assertEqual(limited.status_code, 429)
        self.assertIn("Retry-After", limited.headers)
        self.assertEqual(Inquiry.objects.count(), 2)

    def test_no_javascript_success(self):
        response = self.client.post(reverse("website:inquiry_submit"), payload())
        self.assertRedirects(response, "/success.html")

    def test_no_javascript_invalid_preserves_values(self):
        response = self.client.post(reverse("website:inquiry_submit"), payload(email="bad-email"))
        self.assertContains(response, "bad-email", status_code=400)
        self.assertContains(response, "Тестовый посетитель", status_code=400)

    def test_csrf_required(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(reverse("website:inquiry_submit"), payload(), HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Inquiry.objects.exists())

    def test_csrf_valid(self):
        client = Client(enforce_csrf_checks=True)
        html = client.get("/").content.decode()
        csrf = unescape(re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html).group(1))
        data = payload();data["csrfmiddlewaretoken"] = csrf
        response = client.post(reverse("website:inquiry_submit"), data, HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 201)

    def test_database_error_does_not_report_success(self):
        from django.db import DatabaseError
        with patch("website.views.save_inquiry", side_effect=DatabaseError):
            response = self.post()
        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.json()["ok"])

    def test_payload_type_rejected(self):
        response = self.client.post(reverse("website:inquiry_submit"), "{}", content_type="application/json", HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 415)

    def test_large_payload_rejected(self):
        response = self.client.post(reverse("website:inquiry_submit"), "comment=" + "a" * 70000, content_type="application/x-www-form-urlencoded", HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 413)

    def test_anonymous_admin_redirect(self):
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_admin_inquiries(self):
        self.post()
        user = get_user_model().objects.create_superuser(username="admin-test", email="admin@example.test", password="test-only")
        self.client.force_login(user)
        self.assertContains(self.client.get("/admin/website/inquiry/"), "Тестовый посетитель")

    @override_settings(INQUIRY_EMAIL_ENABLED=True, INQUIRY_RECIPIENTS=["owner@example.test"], DEFAULT_FROM_EMAIL="site@example.test")
    def test_notification_uses_test_backend(self):
        data = payload(); self.assertEqual(self.post(data).status_code, 201)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["owner@example.test"])
        self.assertEqual(mail.outbox[0].reply_to, ["visitor@example.test"])
        self.assertEqual(Inquiry.objects.get().email_status, "sent")
        self.post(data)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(INQUIRY_EMAIL_ENABLED=True, INQUIRY_RECIPIENTS=["owner@example.test"], DEFAULT_FROM_EMAIL="site@example.test")
    def test_smtp_failure_keeps_inquiry_and_can_retry(self):
        with patch("website.services.EmailMessage.send", side_effect=OSError("test")):
            self.assertEqual(self.post().status_code, 201)
        item = Inquiry.objects.get(); self.assertEqual(item.email_status, "failed")
        self.assertTrue(notify_inquiry(item.pk))
        item.refresh_from_db(); self.assertEqual(item.email_status, "sent")
        self.assertEqual(len(mail.outbox), 1)
