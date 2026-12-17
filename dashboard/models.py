"""Content models for the bp15.ru dashboard.

Hierarchy
---------
Page 1---N Section (unique sections own a page)
Page N---M Section through PageSection (repeatable/shared sections)
Section 1---N Card

All content rows carry the service fields required by the specification:
``id``, ``order``, ``status``, ``created_at``, ``updated_at``, ``created_by``,
``updated_by`` (plus ``is_visible`` for editorial visibility).

Named Section/Card models from ``content_schema`` are generated at the bottom
of this module as Django proxy models.  They are real Django models with the
required names, while the storage stays normalised: cards are separate rows in
``dashboard_card`` linked by ``section_id`` and are never embedded in a Section
as an array.
"""

from __future__ import annotations

import os

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.text import slugify

from .content_schema import (
    CARD_CHOICES,
    CARD_TYPES,
    SECTION_CHOICES,
    SECTION_TYPES,
    get_card_type,
    get_section_type,
)


class Status(models.TextChoices):
    DRAFT = "draft", "Черновик"
    PUBLISHED = "published", "Опубликовано"


THEME_CHOICES = (
    ("paper", "Светлый (paper)"),
    ("stone", "Камень (stone)"),
    ("dark", "Тёмный (dark)"),
    ("bluewash", "Голубой (bluewash)"),
    ("greenwash", "Зелёный (greenwash)"),
    ("terracotta", "Терракота (terracotta)"),
)

LAYOUT_CHOICES = (
    ("hero", "Hero"),
    ("editorial", "Редакционный блок"),
    ("grid", "Сетка карточек"),
    ("dual", "Две широкие карточки"),
    ("route", "Схема маршрута"),
    ("timeline", "Таймлайн"),
    ("list", "Список"),
    ("quote", "Цитата"),
    ("form", "Форма"),
    ("cta", "Финальный CTA"),
)


VALID_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".svg"}
VALID_DOCUMENT_EXTENSIONS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv", ".zip"}


def validate_image_file(value):
    """Lightweight media validation without adding Pillow as a dependency."""
    allowed = VALID_IMAGE_EXTENSIONS | VALID_DOCUMENT_EXTENSIONS
    ext = os.path.splitext(value.name)[1].lower()
    if ext not in allowed:
        raise ValidationError("Допустимы изображения (JPG, PNG, WEBP, GIF, AVIF, SVG) и документы (PDF, DOCX, XLSX, PPTX, TXT, CSV, ZIP).")
    limit = getattr(settings, "MEDIA_MAX_UPLOAD_SIZE", 8 * 1024 * 1024)
    if getattr(value, "size", 0) and value.size > limit:
        raise ValidationError(f"Файл больше {limit // (1024 * 1024)} МБ.")


def media_upload_to(instance, filename):
    return f"library/{slugify(instance.title) or 'asset'}-{filename}"


class AuditModel(models.Model):
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Создал", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Изменил", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )

    class Meta:
        abstract = True


class MediaAsset(AuditModel):
    class Kind(models.TextChoices):
        IMAGE = "image", "Изображение"
        DOCUMENT = "document", "Документ"

    title = models.CharField("Название", max_length=180)
    file = models.FileField("Файл", upload_to=media_upload_to, validators=[validate_image_file])
    kind = models.CharField("Тип", max_length=16, choices=Kind.choices, default=Kind.IMAGE)
    alt = models.CharField("Alt-текст", max_length=255, blank=True)
    caption = models.CharField("Подпись", max_length=255, blank=True)
    folder = models.CharField("Папка", max_length=80, blank=True, default="Общие")
    width = models.PositiveIntegerField("Ширина, px", null=True, blank=True)
    height = models.PositiveIntegerField("Высота, px", null=True, blank=True)
    size = models.PositiveIntegerField("Размер, байт", null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "Медиафайл"
        verbose_name_plural = "Медиатека"

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if self.file and not self.size:
            try:
                self.size = self.file.size
            except (OSError, ValueError):
                pass
        super().save(*args, **kwargs)

    @property
    def is_image(self):
        return self.kind == self.Kind.IMAGE


class Page(AuditModel):
    title = models.CharField("Название", max_length=180)
    slug = models.SlugField("Код страницы", max_length=80, unique=True)
    path = models.CharField("URL-путь", max_length=180, unique=True, default="/")
    nav_label = models.CharField("Название в навигации", max_length=80, blank=True)
    seo_title = models.CharField("SEO title", max_length=255, blank=True)
    seo_description = models.TextField("SEO description", max_length=500, blank=True)
    og_image = models.ForeignKey(
        MediaAsset, verbose_name="OG-изображение", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="pages",
    )
    og_image_path = models.CharField("OG-изображение (static path)", max_length=255, blank=True)
    status = models.CharField("Статус", max_length=16, choices=Status.choices, default=Status.DRAFT)
    order = models.PositiveIntegerField("Порядок", default=0, db_index=True)
    is_visible = models.BooleanField("Видима", default=True)
    description = models.TextField("Краткое описание", blank=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Страница"
        verbose_name_plural = "Страницы"

    def __str__(self):
        return f"{self.title} ({self.path})"

    def clean(self):
        super().clean()
        if not self.slug:
            raise ValidationError({"slug": "Укажите код страницы."})
        path = (self.path or "/").strip()
        if not path.startswith("/"):
            path = "/" + path
        if not path.endswith("/"):
            path += "/"
        self.path = path
        if self.path != "/" and "//" in self.path:
            raise ValidationError({"path": "URL-путь не должен содержать двойные слеши."})

    def save(self, *args, **kwargs):
        path = (self.path or "/").strip()
        if not path.startswith("/"):
            path = "/" + path
        if not path.endswith("/"):
            path += "/"
        self.path = path
        super().save(*args, **kwargs)

    @property
    def public_url(self):
        return self.path

    def publish_errors(self):
        errors = []
        if not self.title:
            errors.append("У страницы нет названия.")
        if not self.path:
            errors.append("У страницы нет URL-пути.")
        if not self.seo_title:
            errors.append("Заполните SEO title.")
        if not self.seo_description:
            errors.append("Заполните SEO description.")
        if not self.page_sections.exists() and not self.sections.filter(is_repeatable=False).exists():
            errors.append("Добавьте хотя бы одну секцию.")
        return errors


class Section(AuditModel):
    page = models.ForeignKey(
        Page, verbose_name="Страница", null=True, blank=True,
        on_delete=models.CASCADE, related_name="sections",
        help_text="Заполняется только для уникальной секции. У общей (repeatable) секции страницы нет.",
    )
    section_type = models.CharField(
        "Тип секции", max_length=64, choices=SECTION_CHOICES, db_index=True,
    )
    title = models.CharField("Заголовок", max_length=255)
    subtitle = models.CharField("Подзаголовок", max_length=500, blank=True)
    description = models.TextField("Описание", blank=True)
    eyebrow = models.CharField("Надзаголовок / eyebrow", max_length=180, blank=True)

    cta_label = models.CharField("CTA: текст", max_length=120, blank=True)
    cta_url = models.CharField("CTA: ссылка", max_length=500, blank=True)
    secondary_cta_label = models.CharField("Вторая CTA: текст", max_length=120, blank=True)
    secondary_cta_url = models.CharField("Вторая CTA: ссылка", max_length=500, blank=True)

    image = models.ForeignKey(
        MediaAsset, verbose_name="Изображение", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="sections",
    )
    image_path = models.CharField("Изображение (static path)", max_length=255, blank=True)
    image_alt = models.CharField("Alt-текст изображения", max_length=255, blank=True)
    background_image = models.ForeignKey(
        MediaAsset, verbose_name="Фоновое изображение", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="section_backgrounds",
    )
    background_image_path = models.CharField("Фон (static path)", max_length=255, blank=True)

    theme = models.CharField("Тема", max_length=20, choices=THEME_CHOICES, default="paper")
    layout = models.CharField("Макет", max_length=20, choices=LAYOUT_CHOICES, default="grid")
    columns = models.PositiveSmallIntegerField("Колонок", default=0)
    anchor = models.SlugField("Якорь", max_length=80, blank=True)
    display_settings = models.JSONField("Настройки отображения", default=dict, blank=True)

    is_repeatable = models.BooleanField("Общая (repeatable)", default=False, db_index=True)
    status = models.CharField("Статус", max_length=16, choices=Status.choices, default=Status.DRAFT)
    order = models.PositiveIntegerField("Порядок", default=0, db_index=True)
    is_visible = models.BooleanField("Видима", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Секция"
        verbose_name_plural = "Секции"
        indexes = [
            models.Index(fields=["page", "order"], name="section_page_order_idx"),
            models.Index(fields=["section_type", "status"], name="section_type_status_idx"),
        ]

    def __str__(self):
        return f"{self.model_name}: {self.title}"

    @property
    def section_type_info(self):
        return get_section_type(self.section_type)

    @property
    def model_name(self):
        item = get_section_type(self.section_type)
        return item.model_name if item else "Section"

    @property
    def type_label(self):
        item = get_section_type(self.section_type)
        return item.label if item else self.section_type

    @property
    def has_cards(self):
        item = get_section_type(self.section_type)
        return bool(item and item.card_types)

    @property
    def published_cards(self):
        return self.cards.filter(status=Status.PUBLISHED, is_visible=True)

    def clean(self):
        super().clean()
        item = get_section_type(self.section_type)
        if item is None:
            raise ValidationError({"section_type": "Неизвестный тип секции."})
        if item.repeatable:
            if self.page_id:
                raise ValidationError({"page": "Общая секция не может быть привязана к одной странице напрямую. Используйте PageSection."})
        else:
            if not self.page_id:
                raise ValidationError({"page": "Уникальная секция обязательно должна быть привязана к странице."})
            if item.page_slug and self.page and self.page.slug != item.page_slug:
                raise ValidationError({"page": f"Секция {item.model_name} принадлежит странице «{item.page_slug}»."})
            duplicate = Section.objects.filter(
                page_id=self.page_id, section_type=self.section_type,
            ).exclude(pk=self.pk)
            if duplicate.exists():
                raise ValidationError({"section_type": "На этой странице уже есть секция такого типа."})

    def save(self, *args, **kwargs):
        item = get_section_type(self.section_type)
        if item:
            self.is_repeatable = item.repeatable
            if not self.theme:
                self.theme = item.theme
            if not self.layout:
                self.layout = item.layout
        super().save(*args, **kwargs)

    def publish_errors(self):
        errors = []
        item = get_section_type(self.section_type)
        if not self.title:
            errors.append("У секции нет заголовка.")
        if item is None:
            errors.append("Неизвестный тип секции.")
            return errors
        if item.repeatable:
            if not self.placements.exists():
                errors.append("Общая секция не привязана ни к одной странице (PageSection).")
        elif not self.page_id:
            errors.append("Уникальная секция не привязана к странице.")
        if item.card_types and not self.cards.exists():
            errors.append("Добавьте хотя бы одну карточку в секцию.")
        return errors

    def effective(self, placement=None):
        """Return a dictionary with PageSection overrides applied."""
        data = {
            "title": self.title,
            "subtitle": self.subtitle,
            "description": self.description,
            "eyebrow": self.eyebrow,
            "cta_label": self.cta_label,
            "cta_url": self.cta_url,
            "secondary_cta_label": self.secondary_cta_label,
            "secondary_cta_url": self.secondary_cta_url,
            "image_path": self.image_path,
            "image_alt": self.image_alt,
            "anchor": self.anchor,
        }
        if placement is not None:
            for key, value in (placement.overrides or {}).items():
                if value not in (None, ""):
                    data[key] = value
        return data


class PageSection(AuditModel):
    """Placement of a repeatable Section on a Page."""

    page = models.ForeignKey(Page, verbose_name="Страница", on_delete=models.CASCADE, related_name="page_sections")
    section = models.ForeignKey(Section, verbose_name="Общая секция", on_delete=models.CASCADE, related_name="placements")
    order = models.PositiveIntegerField("Порядок на странице", default=0, db_index=True)
    is_visible = models.BooleanField("Видима на странице", default=True)
    status = models.CharField("Статус", max_length=16, choices=Status.choices, default=Status.DRAFT)
    overrides = models.JSONField("Переопределения для страницы", default=dict, blank=True)

    class Meta:
        ordering = ["page", "order", "id"]
        verbose_name = "Привязка общей секции"
        verbose_name_plural = "Привязки общих секций"
        constraints = [
            models.UniqueConstraint(fields=["page", "section"], name="unique_page_section"),
        ]
        indexes = [models.Index(fields=["page", "order"], name="pagesection_page_order_idx")]

    def __str__(self):
        return f"{self.page.title} → {self.section.title} (#{self.order})"

    def clean(self):
        super().clean()
        if self.section_id and not self.section.is_repeatable:
            raise ValidationError({"section": "Через PageSection можно привязывать только общие (repeatable) секции."})
        if self.section_id and self.section.page_id:
            raise ValidationError({"section": "У общей секции не должно быть собственной страницы."})

    def save(self, *args, **kwargs):
        if self.section_id and self.status == Status.DRAFT and self.section.status == Status.PUBLISHED:
            # Placement starts as draft until explicitly published.
            pass
        super().save(*args, **kwargs)

    def effective(self):
        return self.section.effective(self)

    @property
    def effective_title(self):
        return self.overrides.get("title") or self.section.title

    def publish_errors(self):
        errors = []
        if not self.section_id:
            errors.append("Не выбрана общая секция.")
        if not self.page_id:
            errors.append("Не выбрана страница.")
        if self.section_id and not self.section.is_repeatable:
            errors.append("Секция не является общей.")
        return errors


class Card(AuditModel):
    section = models.ForeignKey(
        Section, verbose_name="Секция", on_delete=models.CASCADE, related_name="cards",
    )
    card_type = models.CharField("Тип карточки", max_length=64, choices=CARD_CHOICES, db_index=True)
    title = models.CharField("Заголовок", max_length=255)
    subtitle = models.CharField("Подзаголовок", max_length=500, blank=True)
    text = models.TextField("Текст", blank=True)
    eyebrow = models.CharField("Надзаголовок", max_length=180, blank=True)

    image = models.ForeignKey(
        MediaAsset, verbose_name="Изображение", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="cards",
    )
    image_path = models.CharField("Изображение (static path)", max_length=255, blank=True)
    image_alt = models.CharField("Alt-текст изображения", max_length=255, blank=True)

    icon = models.CharField("Иконка", max_length=16, blank=True)
    value = models.CharField("Значение / число", max_length=80, blank=True)
    label = models.CharField("Подпись / категория", max_length=120, blank=True)
    price = models.DecimalField(
        "Цена", max_digits=12, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    price_note = models.CharField("Примечание к цене", max_length=120, blank=True)

    link_label = models.CharField("Ссылка: текст", max_length=120, blank=True)
    link_url = models.CharField("Ссылка: URL", max_length=500, blank=True)

    group_label = models.CharField("Группа", max_length=120, blank=True)
    duration = models.CharField("Длительность", max_length=80, blank=True)
    category = models.CharField("Категория", max_length=120, blank=True)
    badge = models.CharField("Бейдж", max_length=80, blank=True)
    note = models.CharField("Примечание", max_length=255, blank=True)
    bullets = models.TextField("Список пунктов (по одному в строке)", blank=True)
    tags = models.JSONField("Теги", default=list, blank=True)
    map_x = models.FloatField("Координата X", null=True, blank=True)
    map_y = models.FloatField("Координата Y", null=True, blank=True)
    config = models.JSONField("Дополнительные настройки", default=dict, blank=True)

    status = models.CharField("Статус", max_length=16, choices=Status.choices, default=Status.DRAFT)
    order = models.PositiveIntegerField("Порядок", default=0, db_index=True)
    is_visible = models.BooleanField("Видима", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Карточка"
        verbose_name_plural = "Карточки"
        indexes = [
            models.Index(fields=["section", "order"], name="card_section_order_idx"),
            models.Index(fields=["card_type", "status"], name="card_type_status_idx"),
        ]

    def __str__(self):
        return f"{self.model_name}: {self.title}"

    @property
    def card_type_info(self):
        return get_card_type(self.card_type)

    @property
    def model_name(self):
        item = get_card_type(self.card_type)
        return item.model_name if item else "Card"

    @property
    def type_label(self):
        item = get_card_type(self.card_type)
        return item.label if item else self.card_type

    @property
    def tag_list(self):
        if isinstance(self.tags, list):
            return [str(tag) for tag in self.tags if str(tag).strip()]
        return []

    @property
    def bullet_list(self):
        return [line.strip() for line in (self.bullets or "").splitlines() if line.strip()]

    def clean(self):
        super().clean()
        item = get_card_type(self.card_type)
        if item is None:
            raise ValidationError({"card_type": "Неизвестный тип карточки."})
        if self.section_id:
            section_item = get_section_type(self.section.section_type)
            if section_item and self.card_type not in section_item.card_types:
                raise ValidationError({
                    "card_type": f"Карточка {item.model_name} не может находиться в секции {section_item.model_name}."
                })
        if not self.title:
            raise ValidationError({"title": "У карточки должен быть заголовок."})
        if self.link_url:
            allowed_prefixes = ("/", "#", "http://", "https://", "tel:", "mailto:")
            if not self.link_url.startswith(allowed_prefixes):
                raise ValidationError({"link_url": "Ссылка должна начинаться с /, #, http://, https://, tel: или mailto:."})

    def publish_errors(self):
        errors = []
        if not self.title:
            errors.append("У карточки нет заголовка.")
        if not self.section_id:
            errors.append("Карточка не привязана к секции.")
        return errors


class MenuItem(AuditModel):
    """Пункт главного меню сайта (шапка и мобильное меню)."""

    label = models.CharField("Название пункта", max_length=100)
    url = models.CharField(
        "Ссылка", max_length=500,
        help_text="Например: /bureau/, #formats, https://bp15.ru, tel:+79289384004 или mailto:info@bp15.ru",
    )
    order = models.PositiveIntegerField("Порядок", default=0, db_index=True)
    is_visible = models.BooleanField("Показывать в меню", default=True)
    open_in_new_tab = models.BooleanField("Открывать в новой вкладке", default=False)
    status = models.CharField("Статус", max_length=16, choices=Status.choices, default=Status.PUBLISHED)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Пункт меню"
        verbose_name_plural = "Меню сайта"
        indexes = [models.Index(fields=["status", "is_visible", "order"], name="menuitem_status_order_idx")]

    def __str__(self):
        return f"{self.label} → {self.url}"

    def clean(self):
        super().clean()
        label = (self.label or "").strip()
        url = (self.url or "").strip()
        if not label:
            raise ValidationError({"label": "Укажите название пункта меню."})
        if not url:
            raise ValidationError({"url": "Укажите ссылку."})
        allowed = ("/", "#", "http://", "https://", "tel:", "mailto:")
        if not url.startswith(allowed):
            raise ValidationError({"url": "Ссылка должна начинаться с /, #, http://, https://, tel: или mailto:."})
        if url.startswith("//"):
            raise ValidationError({"url": "Ссылка не должна начинаться с двойного слеша."})

    def save(self, *args, **kwargs):
        self.label = (self.label or "").strip()
        self.url = (self.url or "").strip()
        super().save(*args, **kwargs)


# ---------------------------------------------------------------------------
# Named proxy models required by the content architecture
# ---------------------------------------------------------------------------

def _make_manager(base_manager, section_type=None, card_type=None):
    if section_type is not None:
        class _SectionManager(base_manager):
            def get_queryset(self):
                return super().get_queryset().filter(section_type=section_type)
        return _SectionManager()
    class _CardManager(base_manager):
        def get_queryset(self):
            return super().get_queryset().filter(card_type=card_type)
    return _CardManager()


def _install_section_proxies():
    for item in SECTION_TYPES.values():
        def save(self, *args, _code=item.code, **kwargs):
            self.section_type = _code
            self.is_repeatable = item.repeatable
            return Section.save(self, *args, **kwargs)

        meta = type("Meta", (), {
            "proxy": True,
            "app_label": "dashboard",
            "verbose_name": item.label,
            "verbose_name_plural": item.label,
            "ordering": ["order", "id"],
        })
        attrs = {
            "__module__": __name__,
            "__qualname__": item.model_name,
            "__doc__": item.description,
            "Meta": meta,
            "objects": _make_manager(Section.objects.__class__, section_type=item.code),
            "save": save,
            "section_type_code": item.code,
        }
        proxy = type(item.model_name, (Section,), attrs)
        globals()[item.model_name] = proxy


def _install_card_proxies():
    for item in CARD_TYPES.values():
        def save(self, *args, _code=item.code, **kwargs):
            self.card_type = _code
            return Card.save(self, *args, **kwargs)

        meta = type("Meta", (), {
            "proxy": True,
            "app_label": "dashboard",
            "verbose_name": item.label,
            "verbose_name_plural": item.label,
            "ordering": ["order", "id"],
        })
        attrs = {
            "__module__": __name__,
            "__qualname__": item.model_name,
            "__doc__": item.description,
            "Meta": meta,
            "objects": _make_manager(Card.objects.__class__, card_type=item.code),
            "save": save,
            "card_type_code": item.code,
        }
        proxy = type(item.model_name, (Card,), attrs)
        globals()[item.model_name] = proxy


_install_section_proxies()
_install_card_proxies()

__all__ = [
    "Status", "MediaAsset", "Page", "Section", "PageSection", "Card", "MenuItem",
    "SECTION_TYPES", "CARD_TYPES",
] + [item.model_name for item in SECTION_TYPES.values()] + [item.model_name for item in CARD_TYPES.values()]
