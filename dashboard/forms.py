"""Dashboard forms grouped by model: Page, Section, Card, PageSection, Media."""

from __future__ import annotations

import json
import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    PasswordResetForm,
    SetPasswordForm,
    UserCreationForm,
)
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .content_schema import (
    card_type_choices_for_section,
    get_card_form_layout,
    get_section_type,
    section_types_for_page,
    shared_section_types,
)
from .models import Card, MediaAsset, MenuItem, Page, PageSection, Section, Status
from .permissions import (
    ROLE_ADMIN,
    ROLE_EDITOR,
    ROLE_GROUPS,
    ROLE_LABELS,
    ROLE_VIEWER,
    role_for_user,
)
from .services import attach_section
from website.models import Inquiry

TEXT = forms.TextInput(attrs={"class": "dash-input"})
TEXTAREA = forms.Textarea(attrs={"class": "dash-input dash-textarea", "rows": 4})
SELECT = forms.Select(attrs={"class": "dash-input"})
CHECK = forms.CheckboxInput(attrs={"class": "dash-check"})
NUMBER = forms.NumberInput(attrs={"class": "dash-input"})
FILE = forms.ClearableFileInput(attrs={"class": "dash-input dash-file"})
JSON_AREA = forms.Textarea(attrs={"class": "dash-input dash-json", "rows": 4})


class TagListField(forms.CharField):
    widget = TEXT
    required = False

    def prepare_value(self, value):
        if isinstance(value, (list, tuple)):
            return ", ".join(str(item) for item in value)
        return value or ""

    def clean(self, value):
        value = super().clean(value)
        if not value:
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return [part.strip() for part in re.split(r"[,\n]", value) if part.strip()]


class PageForm(forms.ModelForm):
    class Meta:
        model = Page
        fields = [
            "title", "slug", "path", "nav_label", "description",
            "seo_title", "seo_description", "og_image", "og_image_path",
            "status", "order", "is_visible",
        ]
        widgets = {
            "title": TEXT,
            "slug": TEXT,
            "path": TEXT,
            "nav_label": TEXT,
            "description": TEXTAREA,
            "seo_title": TEXT,
            "seo_description": forms.Textarea(attrs={"class": "dash-input dash-textarea", "rows": 3}),
            "og_image": SELECT,
            "og_image_path": TEXT,
            "status": SELECT,
            "order": NUMBER,
            "is_visible": CHECK,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["og_image"].queryset = MediaAsset.objects.all()
        self.fields["og_image"].required = False
        self.fields["og_image"].empty_label = "— не выбрано —"
        self.fields["title"].help_text = "Название страницы для списка в Dashboard и навигации."
        self.fields["slug"].help_text = "Латинский код страницы, например home или dmc-mice. Используется в ссылках системы."
        self.fields["path"].help_text = "Адрес страницы на сайте, например /bureau/ или /"
        self.fields["nav_label"].help_text = "Как страница называется в меню сайта (если отличается от названия)."
        self.fields["description"].help_text = "Короткое описание для внутренних заметок."
        self.fields["seo_title"].help_text = "Заголовок вкладки браузера и поисковой выдачи."
        self.fields["seo_description"].help_text = "Описание страницы для поисковых систем."
        self.fields["og_image_path"].help_text = "Путь к изображению для соцсетей, например images/hero-home.ed0604ec69.webp"
        self.fields["order"].help_text = "Меньше число — выше страница в списке. Порядок можно менять перетаскиванием."
        self.fields["is_visible"].help_text = "Снимите галочку, чтобы временно скрыть страницу."

    def clean_path(self):
        path = (self.cleaned_data.get("path") or "/").strip()
        if not path.startswith("/"):
            path = "/" + path
        if not path.endswith("/"):
            path += "/"
        return path

    def clean_slug(self):
        slug = (self.cleaned_data.get("slug") or "").strip().lower()
        if not slug:
            raise ValidationError("Укажите латинский код страницы, например home или dmc-mice.")
        return slug


class SectionForm(forms.ModelForm):
    display_settings = forms.JSONField(
        required=False, widget=JSON_AREA, label="Настройки отображения (JSON)",
        help_text='Например: {"align": "left", "show_eyebrow": true}',
    )

    class Meta:
        model = Section
        fields = [
            "eyebrow", "title", "subtitle", "description",
            "cta_label", "cta_url", "secondary_cta_label", "secondary_cta_url",
            "image", "image_path", "image_alt", "background_image", "background_image_path",
            "theme", "layout", "columns", "anchor", "display_settings",
            "status", "order", "is_visible",
        ]
        widgets = {
            "eyebrow": TEXT,
            "title": TEXT,
            "subtitle": forms.Textarea(attrs={"class": "dash-input dash-textarea", "rows": 2}),
            "description": TEXTAREA,
            "cta_label": TEXT,
            "cta_url": TEXT,
            "secondary_cta_label": TEXT,
            "secondary_cta_url": TEXT,
            "image": SELECT,
            "image_path": TEXT,
            "image_alt": TEXT,
            "background_image": SELECT,
            "background_image_path": TEXT,
            "theme": SELECT,
            "layout": SELECT,
            "columns": NUMBER,
            "anchor": TEXT,
            "status": SELECT,
            "order": NUMBER,
            "is_visible": CHECK,
        }

    def __init__(self, *args, section_type=None, page=None, **kwargs):
        self.section_type = section_type or getattr(kwargs.get("instance"), "section_type", None)
        self.page = page
        super().__init__(*args, **kwargs)
        self.fields["image"].queryset = MediaAsset.objects.all()
        self.fields["image"].required = False
        self.fields["image"].empty_label = "— не выбрано —"
        self.fields["background_image"].queryset = MediaAsset.objects.all()
        self.fields["background_image"].required = False
        self.fields["background_image"].empty_label = "— не выбрано —"
        self.fields["columns"].widget.attrs.update({"min": 0, "max": 6})
        self.fields["display_settings"].initial = self.instance.display_settings or {}
        item = get_section_type(self.section_type)
        self.fields["eyebrow"].help_text = "Маленькая подпись над заголовком: «О нас», «Форматы» и т. п."
        self.fields["title"].help_text = "Главный заголовок секции. Показывается на сайте и в списках Dashboard."
        self.fields["subtitle"].help_text = "Короткий вводный текст под заголовком (если предусмотрен дизайном)."
        self.fields["description"].help_text = "Дополнительный текст секции."
        self.fields["cta_label"].help_text = "Текст главной кнопки. Оставьте пустым, если кнопка не нужна."
        self.fields["cta_url"].help_text = "Куда ведёт кнопка: /programs/, #formats, https://… или # для открытия формы."
        self.fields["secondary_cta_label"].help_text = "Текст второй кнопки (необязательно)."
        self.fields["secondary_cta_url"].help_text = "Ссылка второй кнопки."
        self.fields["image_path"].help_text = "Путь к файлу сайта, например images/hero-home.ed0604ec69.webp. Можно выбрать файл из медиатеки выше."
        self.fields["image_alt"].help_text = "Описание изображения для доступности и поиска."
        self.fields["background_image_path"].help_text = "Фоновое изображение hero-секции (static path)."
        self.fields["anchor"].help_text = "Якорь для ссылки вида #formats (латиницей, без #)."
        self.fields["columns"].help_text = "Сколько колонок использовать в сетке (0 — по умолчанию)."
        self.fields["display_settings"].help_text = "Технические настройки отображения. Обычно можно оставить пустым."
        self.fields["order"].help_text = "Позиция секции на странице. Порядок также меняется перетаскиванием."
        self.fields["is_visible"].help_text = "Снимите галочку, чтобы временно скрыть секцию, не удаляя её."
        if item:
            if item.repeatable:
                self.fields["order"].help_text = "Порядок общей секции задаётся отдельно на каждой странице в настройках привязки."
        # Seed discriminator and page before ModelForm._post_clean validates
        # the model (Section.clean needs both values).
        if self.section_type:
            self.instance.section_type = self.section_type
        if self.page is not None:
            self.instance.page = self.page
        if item and item.repeatable:
            self.instance.page = None
            self.instance.is_repeatable = True
        elif item:
            self.instance.is_repeatable = False

    def clean_display_settings(self):
        value = self.cleaned_data.get("display_settings")
        return value or {}

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("title"):
            self.add_error("title", "Укажите заголовок секции.")
        return cleaned


class CardForm(forms.ModelForm):
    tags = TagListField(label="Теги", help_text="Через запятую: центр, деловые группы, комфорт")
    config = forms.JSONField(
        required=False, widget=JSON_AREA, label="Дополнительные настройки (JSON)",
    )

    class Meta:
        model = Card
        fields = [
            "eyebrow", "title", "subtitle", "text",
            "image", "image_path", "image_alt", "icon",
            "value", "label", "price", "price_note",
            "link_label", "link_url",
            "group_label", "duration", "category", "badge", "note",
            "bullets", "tags", "map_x", "map_y", "config",
            "status", "order", "is_visible",
        ]
        widgets = {
            "eyebrow": TEXT,
            "title": TEXT,
            "subtitle": TEXT,
            "text": TEXTAREA,
            "image": SELECT,
            "image_path": TEXT,
            "image_alt": TEXT,
            "icon": TEXT,
            "value": TEXT,
            "label": TEXT,
            "price": forms.NumberInput(attrs={"class": "dash-input", "step": "0.01", "min": "0"}),
            "price_note": TEXT,
            "link_label": TEXT,
            "link_url": TEXT,
            "group_label": TEXT,
            "duration": TEXT,
            "category": TEXT,
            "badge": TEXT,
            "note": TEXT,
            "bullets": forms.Textarea(attrs={"class": "dash-input dash-textarea", "rows": 5}),
            "map_x": forms.NumberInput(attrs={"class": "dash-input", "step": "0.01"}),
            "map_y": forms.NumberInput(attrs={"class": "dash-input", "step": "0.01"}),
            "status": SELECT,
            "order": NUMBER,
            "is_visible": CHECK,
        }

    def __init__(self, *args, section=None, card_type=None, **kwargs):
        self.section = section
        self.card_type = card_type or getattr(kwargs.get("instance"), "card_type", None)
        super().__init__(*args, **kwargs)
        layout = get_card_form_layout(self.card_type)
        allowed = set()
        for _, names in layout:
            allowed.update(names)
        # Hide fields that are not relevant for this card type. Removing them
        # from the form lets ModelForm keep their existing values untouched.
        if self.card_type:
            for name in list(self.fields):
                if name not in allowed:
                    self.fields.pop(name)
        if "image" in self.fields:
            self.fields["image"].queryset = MediaAsset.objects.all()
            self.fields["image"].required = False
            self.fields["image"].empty_label = "— не выбрано —"
            self.fields["image"].help_text = "Выберите изображение из медиатеки или оставьте пустым и укажите путь ниже."
        if "tags" in self.fields:
            self.fields["tags"].initial = self.instance.tag_list
            self.fields["tags"].label = "Теги (через запятую)"
        if "config" in self.fields:
            self.fields["config"].initial = self.instance.config or {}
            self.fields["config"].help_text = "Технические настройки. Обычно менять не нужно."
        if "eyebrow" in self.fields:
            self.fields["eyebrow"].help_text = "Маленькая подпись над заголовком (если есть в дизайне)."
        if "title" in self.fields:
            self.fields["title"].help_text = "Главный текст карточки. Показывается в списках и на сайте."
        if "subtitle" in self.fields:
            self.fields["subtitle"].help_text = "Короткая подпись под заголовком (если нужна)."
        if "text" in self.fields:
            self.fields["text"].help_text = "Основной текст карточки."
        if "image_path" in self.fields:
            self.fields["image_path"].help_text = "Путь к изображению сайта, например images/route-fiagdon.5296db9748.webp"
        if "image_alt" in self.fields:
            self.fields["image_alt"].help_text = "Описание изображения для доступности и поиска."
        if "icon" in self.fields:
            self.fields["icon"].help_text = "Символ или эмодзи, например ↗, ◎ или ✓."
        if "value" in self.fields:
            self.fields["value"].help_text = "Число, номер шага или короткий акцент: 32, 01, 150+."
        if "label" in self.fields:
            self.fields["label"].help_text = "Короткая подпись/категория рядом с числом или названием."
        if "link_label" in self.fields:
            self.fields["link_label"].help_text = "Текст ссылки или кнопки."
        if "link_url" in self.fields:
            self.fields["link_url"].help_text = "Куда ведёт ссылка: /programs/, #, https://…, tel:… или mailto:…"
        if "group_label" in self.fields:
            self.fields["group_label"].help_text = "Название группы, например «Городские отели» или «До поездки»."
        if "bullets" in self.fields:
            self.fields["bullets"].help_text = "Один пункт на строку. Используется в примерах программ."
        if "tags" in self.fields:
            self.fields["tags"].help_text = "Через запятую: центр, деловые группы, комфорт"
        if "map_x" in self.fields:
            self.fields["map_x"].help_text = "Координата X для схемы маршрутов, 0–100."
        if "map_y" in self.fields:
            self.fields["map_y"].help_text = "Координата Y для схемы маршрутов, 0–100."
        if "status" in self.fields:
            self.fields["status"].help_text = "Черновик виден только в Dashboard. Опубликованное — и на сайте."
        if "order" in self.fields:
            self.fields["order"].help_text = "Меньше число — выше карточка. Порядок меняется перетаскиванием."
        if "is_visible" in self.fields:
            self.fields["is_visible"].help_text = "Снимите галочку, чтобы скрыть карточку, не удаляя её."
        if self.section is not None:
            self.instance.section = self.section
        if self.card_type:
            self.instance.card_type = self.card_type

    def field_groups(self):
        """Relevant form fields grouped for the current card type."""
        full_fields = {
            "title", "subtitle", "text", "bullets", "config", "link_url",
            "image_path", "eyebrow", "note",
        }
        groups = []
        for title, names in get_card_form_layout(self.card_type):
            items = []
            for name in names:
                if name in self.fields:
                    items.append({"field": self[name], "full": name in full_fields})
            if items:
                groups.append({"title": title, "fields": items})
        return groups

    def clean_tags(self):
        if "tags" not in self.fields:
            return getattr(self.instance, "tags", []) or []
        value = self.cleaned_data.get("tags")
        if isinstance(value, list):
            return value
        return []

    def clean_config(self):
        if "config" not in self.fields:
            return getattr(self.instance, "config", {}) or {}
        value = self.cleaned_data.get("config")
        return value or {}

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get("title"):
            self.add_error("title", "Укажите заголовок карточки.")
        return cleaned


class PageSectionForm(forms.ModelForm):
    override_title = forms.CharField(
        label="Заголовок на этой странице", required=False, widget=TEXT,
        help_text="Оставьте пустым, чтобы использовать общий заголовок секции.",
    )
    override_subtitle = forms.CharField(
        label="Подзаголовок на этой странице", required=False, widget=TEXT,
        help_text="Оставьте пустым, чтобы использовать общий подзаголовок.",
    )
    override_eyebrow = forms.CharField(
        label="Надзаголовок на этой странице", required=False, widget=TEXT,
        help_text="Маленькая подпись над заголовком. Пусто — общий вариант.",
    )
    override_description = forms.CharField(
        label="Описание на этой странице", required=False,
        widget=forms.Textarea(attrs={"class": "dash-input dash-textarea", "rows": 3}),
        help_text="Оставьте пустым, чтобы использовать общее описание секции.",
    )
    override_cta_label = forms.CharField(
        label="Текст кнопки на этой странице", required=False, widget=TEXT,
        help_text="Например: «Обсудить поездку». Пусто — общая кнопка.",
    )
    override_cta_url = forms.CharField(
        label="Ссылка кнопки на этой странице", required=False, widget=TEXT,
        help_text="Например: #, /contacts/, tel:+79289384004. Пусто — общая ссылка.",
    )
    override_image_path = forms.CharField(
        label="Путь к изображению для этой страницы", required=False, widget=TEXT,
        help_text="Например: images/route-fiagdon-wide.fb3491edb1.webp. Пусто — общее изображение.",
    )

    OVERRIDE_FIELDS = {
        "override_title": "title",
        "override_subtitle": "subtitle",
        "override_eyebrow": "eyebrow",
        "override_description": "description",
        "override_cta_label": "cta_label",
        "override_cta_url": "cta_url",
        "override_image_path": "image_path",
    }

    class Meta:
        model = PageSection
        fields = ["order", "is_visible", "status"]
        widgets = {
            "order": NUMBER,
            "is_visible": CHECK,
            "status": SELECT,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["order"].help_text = "Позиция секции на странице. Порядок также меняется перетаскиванием в редакторе страницы."
        self.fields["status"].help_text = "Публикация именно этой привязки на выбранной странице."
        self.fields["is_visible"].help_text = "Снимите галочку, чтобы скрыть секцию только на этой странице."
        overrides = self.instance.overrides or {}
        for form_field, key in self.OVERRIDE_FIELDS.items():
            self.fields[form_field].initial = overrides.get(key, "")

    def save(self, commit=True):
        placement = super().save(commit=False)
        overrides = dict(placement.overrides or {})
        for form_field, key in self.OVERRIDE_FIELDS.items():
            value = (self.cleaned_data.get(form_field) or "").strip()
            if value:
                overrides[key] = value
            else:
                overrides.pop(key, None)
        placement.overrides = overrides
        if commit:
            placement.save()
        return placement


class MediaAssetForm(forms.ModelForm):
    class Meta:
        model = MediaAsset
        fields = ["title", "file", "kind", "alt", "caption", "folder"]
        widgets = {
            "title": TEXT,
            "file": FILE,
            "kind": SELECT,
            "alt": TEXT,
            "caption": TEXT,
            "folder": TEXT,
        }

    def clean_file(self):
        file = self.cleaned_data.get("file")
        if not file:
            return file
        from django.conf import settings
        max_size = getattr(settings, "MEDIA_MAX_UPLOAD_SIZE", 8 * 1024 * 1024)
        if file.size > max_size:
            raise ValidationError(f"Файл больше {max_size // (1024 * 1024)} МБ.")
        return file


class SectionTypeForm(forms.Form):
    section_type = forms.ChoiceField(label="Тип секции", widget=SELECT)

    def __init__(self, *args, page=None, **kwargs):
        super().__init__(*args, **kwargs)
        types = section_types_for_page(page.slug) if page else shared_section_types()
        self.fields["section_type"].choices = [(item.code, f"{item.label} · {item.model_name}") for item in types]


class AttachSectionForm(forms.Form):
    section = forms.ModelChoiceField(
        label="Общая секция", queryset=Section.objects.none(), widget=SELECT,
    )
    order = forms.IntegerField(label="Порядок", required=False, min_value=0, widget=NUMBER)

    def __init__(self, *args, page=None, **kwargs):
        self.page = page
        super().__init__(*args, **kwargs)
        self.fields["section"].queryset = Section.objects.filter(is_repeatable=True).order_by("title")
        self.fields["section"].empty_label = "— выберите общую секцию —"
        if page is not None:
            self.fields["section"].queryset = self.fields["section"].queryset.exclude(
                placements__page=page
            )

    def save(self, user=None):
        placement, created = attach_section(
            self.page, self.cleaned_data["section"],
            order=self.cleaned_data.get("order"), user=user,
        )
        return placement, created


class SharedSectionAttachForm(forms.Form):
    page = forms.ModelChoiceField(
        label="Страница", queryset=Page.objects.order_by("order", "id"), widget=SELECT,
    )
    order = forms.IntegerField(label="Порядок", required=False, min_value=0, widget=NUMBER)


class CardTypeForm(forms.Form):
    card_type = forms.ChoiceField(label="Тип карточки", widget=SELECT)

    def __init__(self, *args, section=None, **kwargs):
        super().__init__(*args, **kwargs)
        choices = card_type_choices_for_section(section.section_type) if section else ()
        self.fields["card_type"].choices = choices


class PageSearchForm(forms.Form):
    q = forms.CharField(label="Поиск", required=False, widget=TEXT)
    status = forms.ChoiceField(
        label="Статус", required=False,
        choices=[("", "Все статусы")] + list(Status.choices),
        widget=SELECT,
    )


def parse_json(raw, default):
    if raw in (None, ""):
        return default
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Некорректный JSON.") from exc


# ---------------------------------------------------------------------------
# Authentication and user management forms
# ---------------------------------------------------------------------------

ROLE_CHOICES = [
    (ROLE_ADMIN, ROLE_LABELS[ROLE_ADMIN]),
    (ROLE_EDITOR, ROLE_LABELS[ROLE_EDITOR]),
    (ROLE_VIEWER, ROLE_LABELS[ROLE_VIEWER]),
]


def _active_admin_ids():
    User = get_user_model()
    superusers = set(
        User.objects.filter(is_superuser=True, is_active=True).values_list("pk", flat=True)
    )
    admins = set(
        User.objects.filter(groups__name=ROLE_ADMIN, is_active=True).values_list("pk", flat=True)
    )
    return superusers | admins


def _assign_role(user, role):
    groups = Group.objects.filter(name__in=ROLE_GROUPS)
    user.groups.remove(*groups)
    if role in ROLE_GROUPS:
        group, _ = Group.objects.get_or_create(name=role)
        user.groups.add(group)


class DashboardAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label="Логин или e-mail",
        widget=forms.TextInput(attrs={
            "class": "dash-input", "autofocus": True, "autocomplete": "username",
            "placeholder": "admin или info@bp15.ru",
        }),
    )
    password = forms.CharField(
        label="Пароль",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "class": "dash-input", "autocomplete": "current-password",
            "placeholder": "Введите пароль",
        }),
    )
    error_messages = {
        "invalid_login": "Неверный логин или пароль. Проверьте данные и попробуйте снова.",
        "inactive": "Учётная запись отключена. Обратитесь к администратору.",
    }

    def clean(self):
        username = self.cleaned_data.get("username")
        if username and "@" in username:
            User = get_user_model()
            user = User.objects.filter(email__iexact=username).first()
            if user:
                self.cleaned_data["username"] = user.get_username()
        return super().clean()


class DashboardPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["old_password"].label = "Текущий пароль"
        self.fields["new_password1"].label = "Новый пароль"
        self.fields["new_password2"].label = "Повторите новый пароль"
        for field in self.fields.values():
            field.widget.attrs["class"] = "dash-input"
        self.fields["old_password"].widget.attrs.update({"autocomplete": "current-password"})
        self.fields["new_password1"].widget.attrs.update({"autocomplete": "new-password"})
        self.fields["new_password2"].widget.attrs.update({"autocomplete": "new-password"})


class DashboardSetPasswordForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["new_password1"].label = "Новый пароль"
        self.fields["new_password2"].label = "Повторите новый пароль"
        for field in self.fields.values():
            field.widget.attrs["class"] = "dash-input"
            field.widget.attrs["autocomplete"] = "new-password"


class DashboardPasswordResetForm(PasswordResetForm):
    email = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(attrs={
            "class": "dash-input", "autocomplete": "email", "autofocus": True,
            "placeholder": "info@bp15.ru",
        }),
        help_text="Укажите e-mail, который привязан к вашей учётной записи.",
    )


class DashboardUserCreateForm(UserCreationForm):
    role = forms.ChoiceField(label="Роль в Dashboard", choices=ROLE_CHOICES, widget=SELECT)
    first_name = forms.CharField(label="Имя", required=False, max_length=150, widget=TEXT)
    last_name = forms.CharField(label="Фамилия", required=False, max_length=150, widget=TEXT)
    email = forms.EmailField(label="E-mail", required=True, widget=forms.EmailInput(attrs={"class": "dash-input"}))
    is_active = forms.BooleanField(label="Активен", required=False, initial=True, widget=CHECK)

    class Meta:
        model = get_user_model()
        fields = ("username",)
        widgets = {"username": TEXT}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Логин"
        self.fields["username"].help_text = "Латинские буквы, цифры и @/./+/-/_. Используется для входа."
        self.fields["password1"].label = "Пароль"
        self.fields["password1"].widget.attrs["class"] = "dash-input"
        self.fields["password2"].label = "Повторите пароль"
        self.fields["password2"].widget.attrs["class"] = "dash-input"
        self.fields["email"].help_text = "На этот адрес придёт ссылка для восстановления пароля."
        self.fields["role"].help_text = "Администратор управляет пользователями и удаляет любые объекты. Редактор редактирует контент. Наблюдатель только смотрит."
        self.fields["is_active"].help_text = "Снимите галочку, чтобы запретить вход, сохранив пользователя."

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        User = get_user_model()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Пользователь с таким e-mail уже существует.")
        return email

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        if role == ROLE_VIEWER or role == ROLE_EDITOR or role == ROLE_ADMIN:
            pass
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data.get("first_name", "")
        user.last_name = self.cleaned_data.get("last_name", "")
        user.is_active = self.cleaned_data.get("is_active", True)
        if commit:
            user.save()
            _assign_role(user, self.cleaned_data["role"])
        return user


class DashboardUserEditForm(forms.ModelForm):
    role = forms.ChoiceField(label="Роль в Dashboard", choices=ROLE_CHOICES, widget=SELECT)

    class Meta:
        model = get_user_model()
        fields = ("username", "first_name", "last_name", "email", "is_active")
        widgets = {
            "username": TEXT,
            "first_name": TEXT,
            "last_name": TEXT,
            "email": forms.EmailInput(attrs={"class": "dash-input"}),
            "is_active": CHECK,
        }

    def __init__(self, *args, current_user=None, **kwargs):
        self.current_user = current_user
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Логин"
        self.fields["first_name"].label = "Имя"
        self.fields["last_name"].label = "Фамилия"
        self.fields["email"].label = "E-mail"
        self.fields["email"].required = True
        self.fields["is_active"].label = "Активен"
        self.fields["is_active"].help_text = "Снимите галочку, чтобы запретить вход, сохранив пользователя."
        self.fields["role"].initial = role_for_user(self.instance) or ROLE_VIEWER
        self.fields["role"].help_text = "Роль определяет доступ к разделам Dashboard."

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        User = get_user_model()
        qs = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("Пользователь с таким e-mail уже существует.")
        return email

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        is_active = cleaned.get("is_active", False)
        target = self.instance
        if self.current_user and target.pk == self.current_user.pk:
            if not is_active:
                self.add_error("is_active", "Нельзя отключить собственную учётную запись.")
            if role != ROLE_ADMIN:
                self.add_error("role", "Нельзя изменить роль собственной административной учётной записи.")
        current_role = role_for_user(target)
        if target.pk in _active_admin_ids() and (role != ROLE_ADMIN or not is_active):
            remaining = _active_admin_ids() - {target.pk}
            if not remaining:
                self.add_error("role", "Нельзя оставить систему без администратора.")
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
            _assign_role(user, self.cleaned_data["role"])
        return user


class InquiryUpdateForm(forms.ModelForm):
    class Meta:
        model = Inquiry
        fields = ["status", "notes"]
        widgets = {
            "status": SELECT,
            "notes": forms.Textarea(attrs={
                "class": "dash-input dash-textarea", "rows": 7,
                "placeholder": "Заметки для команды: договорённости, даты, ответственный…",
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].label = "Статус заявки"
        self.fields["status"].help_text = "Новая → В работе → Завершена. Спам скрывает заявку из рабочего списка."
        self.fields["notes"].label = "Внутренние заметки"
        self.fields["notes"].help_text = "Видны только сотрудникам в Dashboard и не отправляются клиенту."


class MenuItemForm(forms.ModelForm):
    class Meta:
        model = MenuItem
        fields = ["label", "url", "order", "status", "is_visible", "open_in_new_tab"]
        widgets = {
            "label": TEXT,
            "url": TEXT,
            "order": NUMBER,
            "status": SELECT,
            "is_visible": CHECK,
            "open_in_new_tab": CHECK,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["label"].label = "Название пункта"
        self.fields["label"].help_text = "Текст ссылки в шапке и мобильном меню, например «БЮРО» или «Программы»."
        self.fields["url"].label = "Ссылка"
        self.fields["url"].help_text = "Куда ведёт пункт: /bureau/, /programs/, https://…, tel:+7…, mailto:… или #якорь."
        self.fields["order"].label = "Порядок"
        self.fields["order"].help_text = "Меньше число — левее пункт в меню. Порядок также можно менять перетаскиванием в списке."
        self.fields["status"].label = "Статус"
        self.fields["status"].help_text = "Опубликованный и видимый пункт показывается на сайте."
        self.fields["is_visible"].label = "Показывать в меню"
        self.fields["is_visible"].help_text = "Снимите галочку, чтобы временно скрыть пункт, не удаляя его."
        self.fields["open_in_new_tab"].label = "Открывать в новой вкладке"
        self.fields["open_in_new_tab"].help_text = "Обычно не требуется — оставьте выключенным для внутренних страниц."
