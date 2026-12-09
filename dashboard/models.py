from django.db import models


class SiteSettings(models.Model):
    """Глобальные настройки сайта.

    Синглтон: в базе хранится одна строка (pk = 1). Редактируется через
    админку приложения dashboard. Все значения по умолчанию совпадают с тем,
    что сейчас захардкожено в шаблонах.
    """

    site_title = models.CharField("Название сайта", max_length=200, default="БЮРО путешествий")
    tagline = models.CharField(
        "Теглайн (слоган)", max_length=300, blank=True,
        default="Путешествия по Осетии и Кавказу от команды, которая здесь дома.",
    )
    meta_description = models.TextField("Мета-описание сайта (SEO)", blank=True)
    theme_color = models.CharField("Цвет темы браузера (theme-color)", max_length=20, default="#16222B")
    logo = models.ImageField("Логотип сайта", upload_to="site/logo/", blank=True, null=True)
    favicon = models.ImageField("Favicon", upload_to="site/favicon/", blank=True, null=True)
    phone = models.CharField("Телефон", max_length=40, default="+7 (928) 938-40-04")
    email = models.EmailField("E-mail", default="info@bp15.ru")
    address = models.CharField("Адрес офиса", max_length=255, default="г. Владикавказ, проспект Коста, 93, оф. 202-1")
    office_room = models.CharField("Кабинет офиса", max_length=50, blank=True, default="офис 202-1")
    yandex_maps_url = models.URLField("Ссылка на Яндекс.Карты", blank=True)
    copyright_text = models.CharField("Копирайт подвала", max_length=200, default="© 2026 БЮРО путешествий и экскурсий")
    region_text = models.CharField("Регион подвала", max_length=100, default="Северная Осетия — Алания")
    is_maintenance = models.BooleanField("Технические работы (сайт недоступен)", default=False)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        verbose_name = "Настройки сайта"
        verbose_name_plural = "Настройки сайта"

    def save(self, *args, **kwargs):
        self.pk = 1  # принудительный сингルトн
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return "Настройки сайта"


class NavigationItem(models.Model):
    """Пункт основного навигационного меню (шапка и мобильное меню)."""

    label = models.CharField("Текст ссылки", max_length=100)
    url = models.CharField("URL", max_length=200, help_text="Например: /bureau/")
    order = models.PositiveIntegerField("Порядок", default=0)
    is_active = models.BooleanField("Показывать в меню", default=True)
    opens_new_tab = models.BooleanField("Открывать в новой вкладке", default=False)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "Пункт меню"
        verbose_name_plural = "Пункты меню"

    def __str__(self):
        return self.label


class Page(models.Model):
    """Страница сайта: SEO-поля и блок героя."""

    slug = models.SlugField("Ярлык (URL)", unique=True, help_text="Например: home, bureau, contacts")
    title = models.CharField("Заголовок страницы (h1)", max_length=200, blank=True)
    meta_title = models.CharField("Title (SEO)", max_length=200, blank=True)
    meta_description = models.TextField("Description (SEO)", blank=True)
    hero_image = models.ImageField("Изображение героя", upload_to="pages/hero/", blank=True, null=True)
    hero_eyebrow = models.CharField("Бровь героя", max_length=200, blank=True)
    hero_heading = models.CharField("Заголовок героя (h1)", max_length=300, blank=True)
    hero_lead = models.TextField("Лид героя", blank=True)
    hero_cta_label = models.CharField("Текст кнопки CTA героя", max_length=100, blank=True, default="Подобрать программу")
    hero_cta_url = models.CharField("URL кнопки CTA героя", max_length=200, blank=True, default="#")
    is_active = models.BooleanField("Опубликовано", default=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        ordering = ["slug"]
        verbose_name = "Страница"
        verbose_name_plural = "Страницы"

    def __str__(self):
        return self.slug


class Section(models.Model):
    """Контентный блок на странице."""

    class Kind(models.TextChoices):
        HERO = "hero", "Герой"
        FEATURES = "features", "Сетка преимуществ / карточек"
        TEXT = "text", "Текстовый блок"
        HOTELS = "hotels", "Отели"
        ATLAS = "atlas", "Схема маршрутов (атлас)"
        TIMELINE = "timeline", "Хронология / шаги"
        CONTACT = "contact", "Контактный блок"
        MAP = "map", "Карта и офис"
        FORM = "form", "Форма заявки"

    page = models.ForeignKey(
        Page, on_delete=models.CASCADE, related_name="sections", verbose_name="Страница",
    )
    kind = models.CharField("Тип блока", max_length=30, choices=Kind.choices)
    eyebrow = models.CharField("Бровь (предзаголовок)", max_length=200, blank=True)
    heading = models.CharField("Заголовок (h2/h3)", max_length=300, blank=True)
    lead = models.TextField("Ведущий текст", blank=True)
    css_class = models.CharField("CSS-класс секции", max_length=100, blank=True)
    order = models.PositiveIntegerField("Порядок", default=0)
    is_active = models.BooleanField("Показывать", default=True)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "Блок контента"
        verbose_name_plural = "Блоки контента"

    def __str__(self):
        return f"{self.page.slug} · {self.get_kind_display()}"


class FeatureItem(models.Model):
    """Элемент сетки преимуществ/услуг (заголовок + текст + ссылка)."""

    section = models.ForeignKey(
        Section, on_delete=models.CASCADE, related_name="features", verbose_name="Блок",
    )
    heading = models.CharField("Заголовок карточки", max_length=200)
    text = models.TextField("Текст карточки", blank=True)
    link_label = models.CharField("Текст ссылки", max_length=100, blank=True)
    link_url = models.CharField("URL ссылки", max_length=200, blank=True)
    image = models.ImageField("Изображение", upload_to="features/", blank=True, null=True)
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "Элемент сетки"
        verbose_name_plural = "Элементы сетки"

    def __str__(self):
        return self.heading


class Hotel(models.Model):
    """Отель / объект размещения."""

    class Category(models.TextChoices):
        CITY = "city", "Городские отели"
        MOUNTAIN = "mountain", "Горные отели"

    section = models.ForeignKey(
        Section, on_delete=models.CASCADE, related_name="hotels", verbose_name="Блок",
        limit_choices_to={"kind": Section.Kind.HOTELS},
    )
    category = models.CharField("Категория", max_length=20, choices=Category.choices)
    name = models.CharField("Название отеля", max_length=200)
    image = models.ImageField("Изображение", upload_to="hotels/", blank=True, null=True)
    chips = models.TextField("Теги (через запятую)", blank=True, help_text="Например: центр, деловые группы, комфорт")
    description = models.TextField("Описание", blank=True)
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["category", "order", "pk"]
        verbose_name = "Отель"
        verbose_name_plural = "Отели"

    def __str__(self):
        return self.name


class RouteNode(models.Model):
    """Узел схемы маршрутов (атлас)."""

    section = models.ForeignKey(
        Section, on_delete=models.CASCADE, related_name="route_nodes", verbose_name="Блок",
        limit_choices_to={"kind": Section.Kind.ATLAS},
    )
    title = models.CharField("Название точки", max_length=200)
    route_key = models.CharField("Ключ маршрута", max_length=50, help_text="Например: vlad, alagir, tsey")
    image = models.ImageField("Изображение точки", upload_to="routes/", blank=True, null=True)
    x = models.PositiveIntegerField("Координата X")
    y = models.PositiveIntegerField("Координата Y")
    is_active = models.BooleanField("Активная точка", default=True)
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "Точка маршрута"
        verbose_name_plural = "Точки маршрута"

    def __str__(self):
        return self.title


class TripFormat(models.Model):
    """Формат поездки — варианты выбора в формах заявок."""

    name = models.CharField(
        "Название формата", max_length=100, unique=True,
        help_text="Например: Индивидуальная поездка, Группа, DMC / MICE",
    )
    order = models.PositiveIntegerField("Порядок", default=0)
    is_active = models.BooleanField("Показывать в формах", default=True)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "Формат поездки"
        verbose_name_plural = "Форматы поездок"

    def __str__(self):
        return self.name


class TimelineStep(models.Model):
    """Шаг хронологии (например, «Пять шагов от запроса до встречи»)."""

    section = models.ForeignKey(
        Section, on_delete=models.CASCADE, related_name="timeline_steps", verbose_name="Блок",
        limit_choices_to={"kind": Section.Kind.TIMELINE},
    )
    number = models.PositiveIntegerField("Номер шага")
    title = models.CharField("Заголовок шага", max_length=200)
    description = models.TextField("Описание шага", blank=True)
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "Шаг хронологии"
        verbose_name_plural = "Шаги хронологии"

    def __str__(self):
        return f"{self.number}. {self.title}"


class FooterLink(models.Model):
    """Ссылка подвала."""

    class Group(models.TextChoices):
        SECTIONS = "sections", "Разделы"
        CONTACT = "contact", "Связаться"
        OFFICE = "office", "Офис"

    label = models.CharField("Текст ссылки", max_length=100)
    url = models.CharField("URL", max_length=200)
    group = models.CharField("Группа подвала", max_length=20, choices=Group.choices, default=Group.SECTIONS)
    order = models.PositiveIntegerField("Порядок", default=0)
    opens_new_tab = models.BooleanField("Открывать в новой вкладке", default=False)

    class Meta:
        ordering = ["group", "order", "pk"]
        verbose_name = "Ссылка подвала"
        verbose_name_plural = "Ссылки подвала"

    def __str__(self):
        return self.label


class SocialLink(models.Model):
    """Социальная ссылка / контакт (подвал, шапка)."""

    platform = models.CharField("Платформа", max_length=50, help_text="Например: Telegram, WhatsApp, VK")
    url = models.URLField("Ссылка")
    icon = models.CharField("Иконка (имя класса / эмодзи)", max_length=50, blank=True)
    order = models.PositiveIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "Социальная ссылка"
        verbose_name_plural = "Социальные ссылки"

    def __str__(self):
        return f"{self.platform}: {self.url}"
