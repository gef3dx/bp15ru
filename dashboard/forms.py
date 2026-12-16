"""Dashboard forms grouped by model: Page, Section, Card, PageSection, Media."""

from __future__ import annotations

import json
import re

from django import forms
from django.core.exceptions import ValidationError

from .content_schema import (
    card_type_choices_for_section,
    get_card_form_layout,
    get_section_type,
    section_types_for_page,
    shared_section_types,
)
from .models import Card, MediaAsset, Page, PageSection, Section, Status
from .services import attach_section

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
