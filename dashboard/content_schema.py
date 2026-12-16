"""Content-model registry for bp15.ru.

The registry is the single source of truth for:

* which Section models exist;
* which Page owns a unique Section;
* which Sections are repeatable (shared between pages);
* which Card models belong to a Section.

Section/Card classes in ``dashboard.models`` are generated from this registry as
Django proxy models.  That keeps the public model names required by the content
architecture (``HomeHeroSection``, ``HomeHeroCard``, ...) while storing all
instances in two normalised tables (``dashboard_section`` / ``dashboard_card``)
with a discriminator column.  Cards are always separate rows and are never
embedded into a Section as an array.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SectionType:
    code: str
    model_name: str
    label: str
    page_slug: str | None
    repeatable: bool
    description: str
    card_types: tuple[str, ...] = ()
    layout: str = "grid"
    theme: str = "paper"
    required: bool = False

    @property
    def is_shared(self) -> bool:
        return self.repeatable or self.page_slug is None

    @property
    def preview_group(self) -> str:
        """Layout group used by the dashboard preview renderer."""
        allowed = {"hero", "editorial", "grid", "dual", "route", "timeline", "list", "quote", "form", "cta"}
        return self.layout if self.layout in allowed else "grid"

    @property
    def preview_template(self) -> str:
        return f"dashboard/previews/sections/{self.preview_group}.html"


@dataclass(frozen=True)
class CardType:
    code: str
    model_name: str
    label: str
    section_code: str
    description: str


# ---------------------------------------------------------------------------
# Section registry
# ---------------------------------------------------------------------------

SECTION_TYPES: dict[str, SectionType] = {}


def _section(
    code: str,
    model_name: str,
    label: str,
    page_slug: str | None,
    repeatable: bool,
    description: str,
    card_types: tuple[str, ...] = (),
    layout: str = "grid",
    theme: str = "paper",
    required: bool = False,
) -> None:
    SECTION_TYPES[code] = SectionType(
        code=code,
        model_name=model_name,
        label=label,
        page_slug=page_slug,
        repeatable=repeatable,
        description=description,
        card_types=card_types,
        layout=layout,
        theme=theme,
        required=required,
    )


# --- Главная ---------------------------------------------------------------
_section(
    "home_hero", "HomeHeroSection", "Главная · Hero", "home", False,
    "Первый экран главной: фон, заголовок, подзаголовок, две CTA и строка показателей.",
    ("home_hero_card",), layout="hero", theme="dark", required=True,
)
_section(
    "home_trust", "HomeTrustSection", "Главная · Почему нам доверяют", "home", False,
    "Пять причин доверия к бюро: местные корни, знание региона, опыт, партнёры, форматы.",
    ("home_trust_card",), layout="grid", theme="paper", required=True,
)
_section(
    "home_formats", "HomeFormatsSection", "Главная · Форматы путешествий", "home", False,
    "Пять базовых форматов поездок и три коротких пояснения к индивидуальному, корпоративному и эксклюзивному формату.",
    ("home_format_card", "home_format_note_card"), layout="grid", theme="stone", required=True,
)
_section(
    "home_routes", "HomePopularRoutesSection", "Главная · Популярные маршруты", "home", False,
    "Четыре популярных маршрута: Владикавказ — Фиагдон — Даргавс, Дигория, Цей, гастрономия.",
    ("home_route_card",), layout="grid", theme="paper", required=True,
)
_section(
    "route_map", "RouteMapSection", "Общая · Схема маршрутов", None, True,
    "Интерактивная схема семи опорных точек Осетии. Повторяется на главной и на странице «Об Осетии».",
    ("route_map_point_card",), layout="route", theme="greenwash", required=False,
)
_section(
    "home_dmc", "HomeDmcMiceSection", "Главная · DMC и MICE", "home", False,
    "Редакционный блок о деловых поездках, incentive, конференциях и корпоративных выездах.",
    ("home_dmc_card",), layout="editorial", theme="bluewash", required=True,
)
_section(
    "home_highlights", "HomeHighlightsSection", "Главная · Гастрономия и эксклюзив", "home", False,
    "Две широкие карточки-акцента: гастрономия и эксклюзивные поездки.",
    ("home_highlight_card",), layout="dual", theme="paper", required=True,
)
_section(
    "home_team", "HomeTeamSection", "Главная · Команда", "home", False,
    "Блок о команде бюро, ответственности за поездку и переходе на страницу «БЮРО».",
    ("home_team_card",), layout="editorial", theme="stone", required=True,
)

# --- БЮРО ------------------------------------------------------------------
_section(
    "bureau_hero", "BureauHeroSection", "БЮРО · Hero", "bureau", False,
    "Первый экран страницы «БЮРО» с четырьмя короткими тезисами.",
    ("bureau_hero_badge_card",), layout="hero", theme="dark", required=True,
)
_section(
    "bureau_about", "BureauAboutSection", "БЮРО · О нас", "bureau", False,
    "Блок «Более 30 лет организуем путешествия» с четырьмя показателями и фотографией команды.",
    ("bureau_stat_card",), layout="editorial", theme="paper", required=True,
)
_section(
    "bureau_dynasty", "BureauDynastySection", "БЮРО · Династийность", "bureau", False,
    "Текст о династии, передаче знания региона и личной ответственности.",
    (), layout="editorial", theme="bluewash", required=True,
)
_section(
    "bureau_directions", "BureauDirectionsSection", "БЮРО · Наши направления", "bureau", False,
    "Четыре масштаба одной Осетии: город, горы, движение, бизнес.",
    ("bureau_direction_card",), layout="grid", theme="stone", required=True,
)
_section(
    "bureau_advantages", "BureauAdvantagesSection", "БЮРО · Почему БЮРО", "bureau", False,
    "Пять преимуществ: опыт, местные эксперты, контекст, комфорт, работа под задачу.",
    ("bureau_advantage_card",), layout="grid", theme="paper", required=True,
)
_section(
    "bureau_presentation", "BureauPresentationSection", "БЮРО · Презентация", "bureau", False,
    "Блок скачивания PDF-презентации бюро.",
    (), layout="editorial", theme="paper", required=False,
)

# --- Об Осетии -------------------------------------------------------------
_section(
    "ossetia_hero", "OssetiaHeroSection", "Об Осетии · Hero", "ossetia", False,
    "Первый экран раздела «Об Осетии» с четырьмя тезисами.",
    ("ossetia_hero_badge_card",), layout="hero", theme="dark", required=True,
)
_section(
    "ossetia_attractions", "OssetiaAttractionsSection", "Об Осетии · Достопримечательности", "ossetia", False,
    "Пять образов Осетии: Даргавс, Цей, Куртатинское ущелье, Алагирское ущелье, Дигория.",
    ("ossetia_attraction_card",), layout="grid", theme="paper", required=True,
)
_section(
    "ossetia_routes", "OssetiaRoutesSection", "Об Осетии · Маршруты", "ossetia", False,
    "Пять опорных точек маршрута с пояснениями.",
    ("ossetia_route_stop_card",), layout="route", theme="greenwash", required=True,
)
_section(
    "ossetia_hotels", "OssetiaHotelsSection", "Об Осетии · Объекты размещения", "ossetia", False,
    "Восемь отелей и баз размещения с делением на городские и горные.",
    ("ossetia_hotel_card",), layout="grid", theme="stone", required=True,
)
_section(
    "ossetia_gastronomy", "OssetiaGastronomySection", "Об Осетии · Гастрономия", "ossetia", False,
    "Шесть гастрономических форматов: этно-аул, трапеза, сыроварня, пироги, аланский вечер, пикник.",
    ("ossetia_gastronomy_card",), layout="grid", theme="terracotta", required=True,
)
_section(
    "ossetia_uniqueness", "OssetiaUniquenessSection", "Об Осетии · Уникальности", "ossetia", False,
    "Четыре культурных акцента: архитектура, театр, музыка и традиции, наследие.",
    ("ossetia_unique_card",), layout="grid", theme="paper", required=True,
)

# --- DMC и MICE ------------------------------------------------------------
_section(
    "dmc_hero", "DmcHeroSection", "DMC и MICE · Hero", "dmc-mice", False,
    "Первый экран DMC/MICE с четырьмя тезисами.",
    ("dmc_hero_badge_card",), layout="hero", theme="dark", required=True,
)
_section(
    "dmc_service", "DmcServiceSection", "DMC и MICE · Сервис", "dmc-mice", False,
    "Восемь сервисных пунктов в двух группах: до поездки и во время мероприятия.",
    ("dmc_service_card",), layout="grid", theme="paper", required=True,
)
_section(
    "dmc_capabilities", "DmcCapabilitiesSection", "DMC и MICE · Возможности", "dmc-mice", False,
    "Девять возможностей локального DMC-партнёра.",
    ("dmc_capability_card",), layout="grid", theme="stone", required=True,
)
_section(
    "dmc_events", "DmcEventsSection", "DMC и MICE · События и incentive", "dmc-mice", False,
    "Две широкие карточки: площадка события и командный incentive-формат.",
    ("dmc_event_card",), layout="dual", theme="paper", required=True,
)
_section(
    "dmc_partnership", "DmcPartnershipSection", "DMC и MICE · Партнерство", "dmc-mice", False,
    "Блок для MICE-агентств с четырьмя принципами партнёрства.",
    ("dmc_partnership_card",), layout="editorial", theme="dark", required=True,
)

# --- Программы -------------------------------------------------------------
_section(
    "programs_hero", "ProgramsHeroSection", "Программы · Hero", "programs", False,
    "Первый экран каталога программ с шестью фильтрами-тезисами.",
    ("programs_hero_badge_card",), layout="hero", theme="dark", required=True,
)
_section(
    "programs_formats", "ProgramsFormatsSection", "Программы · Форматы", "programs", False,
    "Семь форматов программ с категориями, длительностью и ссылками.",
    ("program_format_card",), layout="grid", theme="paper", required=True,
)
_section(
    "programs_examples", "ProgramsExamplesSection", "Программы · Примеры программ", "programs", False,
    "Четыре примера программ с маршрутными точками.",
    ("program_example_card",), layout="list", theme="stone", required=True,
)

# --- Эксклюзив -------------------------------------------------------------
_section(
    "exclusive_hero", "ExclusiveHeroSection", "Эксклюзив · Hero", "exclusive", False,
    "Первый экран эксклюзивных программ с тремя тезисами.",
    ("exclusive_hero_badge_card",), layout="hero", theme="dark", required=True,
)
_section(
    "exclusive_story", "ExclusiveStorySection", "Эксклюзив · История региона", "exclusive", False,
    "Вводный текст о доступе к людям, историям и традициям.",
    (), layout="editorial", theme="paper", required=True,
)
_section(
    "exclusive_projects", "ExclusiveProjectsSection", "Эксклюзив · Проекты", "exclusive", False,
    "Три проекта от исторических осетин: хранители башен, мастера традиций, потомки родов.",
    ("exclusive_project_card",), layout="grid", theme="dark", required=True,
)
_section(
    "exclusive_experience", "ExclusiveExperienceSection", "Эксклюзив · Реальный опыт", "exclusive", False,
    "Текст о локальных встречах, сезонных событиях, традициях и гастрономии.",
    (), layout="editorial", theme="stone", required=True,
)
_section(
    "exclusive_formats", "ExclusiveFormatsSection", "Эксклюзив · Уникальные форматы", "exclusive", False,
    "Четыре направления программ вне каталога.",
    ("exclusive_format_card",), layout="grid", theme="bluewash", required=True,
)
_section(
    "exclusive_quote", "ExclusiveQuoteSection", "Эксклюзив · Цитата", "exclusive", False,
    "Отдельный акцент-цитата об эксклюзиве.",
    ("exclusive_quote_card",), layout="quote", theme="paper", required=False,
)

# --- Контакты --------------------------------------------------------------
_section(
    "contacts_hero", "ContactsHeroSection", "Контакты · Hero", "contacts", False,
    "Первый экран контактов с четырьмя тезисами.",
    ("contacts_hero_badge_card",), layout="hero", theme="dark", required=True,
)
_section(
    "contacts_channels", "ContactsChannelsSection", "Контакты · Каналы связи", "contacts", False,
    "Четыре канала связи: телефон, e-mail, сайт, офис.",
    ("contact_channel_card",), layout="grid", theme="paper", required=True,
)
_section(
    "contacts_form", "ContactsFormSection", "Контакты · Форма запроса", "contacts", False,
    "Блок формы запроса программы. Сама форма остаётся в публичном шаблоне сайта.",
    (), layout="form", theme="stone", required=True,
)
_section(
    "contacts_office", "ContactsOfficeSection", "Контакты · Офис и карта", "contacts", False,
    "Карта, адрес офиса и ссылка на Яндекс.Карты.",
    ("contact_office_card",), layout="editorial", theme="paper", required=True,
)
_section(
    "contacts_steps", "ContactsStepsSection", "Контакты · Пять шагов", "contacts", False,
    "Пять шагов от запроса до встречи в Осетии.",
    ("contact_step_card",), layout="timeline", theme="paper", required=True,
)

# --- Политика персональных данных -----------------------------------------
_section(
    "privacy_policy", "PrivacyPolicySection", "Политика · Текст документа", "privacy", False,
    "Редактируемый текст страницы «Политика обработки персональных данных»: вводный блок и разделы документа.",
    ("privacy_policy_card",), layout="list", theme="paper", required=True,
)

# --- Общая CTA, повторяется на всех страницах ------------------------------
_section(
    "cta", "CtaSection", "Общая · Финальный CTA", None, True,
    "Финальный призыв к действию. Одна общая модель; текст, изображение и кнопки переопределяются для каждой страницы через PageSection.overrides.",
    (), layout="cta", theme="dark", required=True,
)


# ---------------------------------------------------------------------------
# Card registry
# ---------------------------------------------------------------------------

CARD_TYPES: dict[str, CardType] = {}


def _card(code: str, model_name: str, label: str, section_code: str, description: str) -> None:
    CARD_TYPES[code] = CardType(
        code=code,
        model_name=model_name,
        label=label,
        section_code=section_code,
        description=description,
    )


_card("home_hero_card", "HomeHeroCard", "Показатель hero-экрана", "home_hero",
      "Число и подпись в строке показателей: 32 года, 1 000+ проектов, 150+ DMC, 24 000+ гостей, 30+ маршрутов.")
_card("home_trust_card", "HomeTrustCard", "Причина доверия", "home_trust",
      "Номер, заголовок и текст причины доверия.")
_card("home_format_card", "HomeFormatCard", "Формат путешествия", "home_formats",
      "Длительность, заголовок, изображение и ссылка на формат.")
_card("home_format_note_card", "HomeFormatNoteCard", "Пояснение формата", "home_formats",
      "Короткое пояснение к индивидуальному, корпоративному или эксклюзивному формату.")
_card("home_route_card", "HomeRouteCard", "Популярный маршрут", "home_routes",
      "Категория, название, изображение и ссылка на маршрут.")
_card("route_map_point_card", "RouteMapPointCard", "Точка на схеме маршрутов", "route_map",
      "Порядковый номер, название, координаты и изображение точки.")
_card("home_dmc_card", "HomeDmcMiceCard", "Пункт DMC-блока", "home_dmc",
      "Заголовок и текст одного из четырёх направлений DMC/MICE.")
_card("home_highlight_card", "HomeHighlightCard", "Акцентная карточка", "home_highlights",
      "Гастрономия или эксклюзив: изображение, заголовок, текст и ссылка.")
_card("home_team_card", "HomeTeamCard", "Карточка команды", "home_team",
      "Фотография команды, заголовок и текст.")
_card("bureau_hero_badge_card", "BureauHeroBadgeCard", "Тезис hero БЮРО", "bureau_hero",
      "Короткий тезис на первом экране.")
_card("bureau_stat_card", "BureauStatCard", "Показатель БЮРО", "bureau_about",
      "Число и подпись показателя.")
_card("bureau_direction_card", "BureauDirectionCard", "Направление БЮРО", "bureau_directions",
      "Город, горы, движение или бизнес: категория, заголовок, изображение, ссылка.")
_card("bureau_advantage_card", "BureauAdvantageCard", "Преимущество БЮРО", "bureau_advantages",
      "Иконка, заголовок и текст преимущества.")
_card("ossetia_hero_badge_card", "OssetiaHeroBadgeCard", "Тезис hero Осетии", "ossetia_hero",
      "Короткий тезис на первом экране.")
_card("ossetia_attraction_card", "OssetiaAttractionCard", "Достопримечательность", "ossetia_attractions",
      "Категория, название и изображение достопримечательности.")
_card("ossetia_route_stop_card", "OssetiaRouteStopCard", "Точка маршрута", "ossetia_routes",
      "Номер, название и пояснение точки маршрута.")
_card("ossetia_hotel_card", "OssetiaHotelCard", "Отель / база размещения", "ossetia_hotels",
      "Название, изображение, теги и группа: городские или горные отели.")
_card("ossetia_gastronomy_card", "OssetiaGastronomyCard", "Гастрономический формат", "ossetia_gastronomy",
      "Название, изображение и описание гастрономического опыта.")
_card("ossetia_unique_card", "OssetiaUniqueCard", "Культурная уникальность", "ossetia_uniqueness",
      "Категория, название и изображение культурного акцента.")
_card("dmc_hero_badge_card", "DmcHeroBadgeCard", "Тезис hero DMC", "dmc_hero",
      "Короткий тезис на первом экране.")
_card("dmc_service_card", "DmcServiceCard", "Сервисный пункт DMC", "dmc_service",
      "Группа, заголовок и текст сервисного пункта.")
_card("dmc_capability_card", "DmcCapabilityCard", "Возможность DMC", "dmc_capabilities",
      "Иконка, заголовок и текст возможности.")
_card("dmc_event_card", "DmcEventCard", "Событие / incentive", "dmc_events",
      "Категория, заголовок, текст и изображение.")
_card("dmc_partnership_card", "DmcPartnershipCard", "Принцип партнерства", "dmc_partnership",
      "Заголовок и текст принципа.")
_card("programs_hero_badge_card", "ProgramsHeroBadgeCard", "Тезис hero Программ", "programs_hero",
      "Короткий тезис или фильтр на первом экране.")
_card("program_format_card", "ProgramFormatCard", "Формат программы", "programs_formats",
      "Категория, длительность, заголовок, текст, изображение и ссылка.")
_card("program_example_card", "ProgramExampleCard", "Пример программы", "programs_examples",
      "Пример маршрута с изображением и списком точек.")
_card("exclusive_hero_badge_card", "ExclusiveHeroBadgeCard", "Тезис hero Эксклюзива", "exclusive_hero",
      "Короткий тезис на первом экране.")
_card("exclusive_project_card", "ExclusiveProjectCard", "Эксклюзивный проект", "exclusive_projects",
      "Категория, название и изображение проекта.")
_card("exclusive_format_card", "ExclusiveFormatCard", "Эксклюзивный формат", "exclusive_formats",
      "Заголовок, текст, изображение и ссылка.")
_card("exclusive_quote_card", "ExclusiveQuoteCard", "Цитата об эксклюзиве", "exclusive_quote",
      "Текст цитаты и подпись.")
_card("contacts_hero_badge_card", "ContactsHeroBadgeCard", "Тезис hero Контактов", "contacts_hero",
      "Короткий тезис на первом экране.")
_card("contact_channel_card", "ContactChannelCard", "Канал связи", "contacts_channels",
      "Иконка, подпись, значение и ссылка.")
_card("contact_office_card", "ContactOfficeCard", "Офис", "contacts_office",
      "Адрес, подпись и ссылка на карту.")
_card("contact_step_card", "ContactStepCard", "Шаг до поездки", "contacts_steps",
      "Номер, заголовок и текст шага.")
_card("privacy_policy_card", "PrivacyPolicyCard", "Раздел политики", "privacy_policy",
      "Заголовок раздела, текст и список пунктов страницы политики персональных данных.")


# ---------------------------------------------------------------------------
# Card editor layout: which field groups make sense for each card type
# ---------------------------------------------------------------------------

_LAYOUT_PUBLISH = ("Публикация", ("status", "order", "is_visible"))
_LAYOUT_MEDIA = ("Изображение", ("image", "image_path", "image_alt"))
_LAYOUT_LINK = ("Ссылка", ("link_label", "link_url"))

CARD_FORM_LAYOUT: dict[str, tuple[tuple[str, tuple[str, ...]], ...]] = {
    "home_hero_card": (
        ("Название в списке", ("title",)),
        ("Число и подпись", ("value", "label")),
        _LAYOUT_PUBLISH,
    ),
    "home_trust_card": (
        ("Причина доверия", ("value", "title", "text")),
        _LAYOUT_PUBLISH,
    ),
    "home_format_card": (
        ("Формат путешествия", ("title", "label", "duration")),
        _LAYOUT_MEDIA,
        _LAYOUT_LINK,
        _LAYOUT_PUBLISH,
    ),
    "home_format_note_card": (
        ("Пояснение к формату", ("icon", "title", "text")),
        _LAYOUT_PUBLISH,
    ),
    "home_route_card": (
        ("Маршрут", ("label", "title")),
        _LAYOUT_MEDIA,
        _LAYOUT_LINK,
        _LAYOUT_PUBLISH,
    ),
    "route_map_point_card": (
        ("Точка на схеме", ("value", "title", "label")),
        _LAYOUT_MEDIA,
        _LAYOUT_LINK,
        ("Координаты", ("map_x", "map_y")),
        ("Дополнительные настройки", ("config",)),
        _LAYOUT_PUBLISH,
    ),
    "home_dmc_card": (
        ("Пункт DMC-блока", ("title", "text")),
        _LAYOUT_PUBLISH,
    ),
    "home_highlight_card": (
        ("Акцентная карточка", ("eyebrow", "title", "text")),
        _LAYOUT_MEDIA,
        _LAYOUT_LINK,
        _LAYOUT_PUBLISH,
    ),
    "home_team_card": (
        ("Карточка команды", ("title", "text")),
        _LAYOUT_MEDIA,
        _LAYOUT_PUBLISH,
    ),
    "bureau_hero_badge_card": (
        ("Тезис на первом экране", ("title",)),
        _LAYOUT_PUBLISH,
    ),
    "bureau_stat_card": (
        ("Показатель", ("value", "title", "label")),
        _LAYOUT_PUBLISH,
    ),
    "bureau_direction_card": (
        ("Направление", ("label", "title")),
        _LAYOUT_MEDIA,
        _LAYOUT_LINK,
        _LAYOUT_PUBLISH,
    ),
    "bureau_advantage_card": (
        ("Преимущество", ("icon", "title", "text")),
        _LAYOUT_PUBLISH,
    ),
    "ossetia_hero_badge_card": (
        ("Тезис на первом экране", ("title",)),
        _LAYOUT_PUBLISH,
    ),
    "ossetia_attraction_card": (
        ("Достопримечательность", ("label", "title")),
        _LAYOUT_MEDIA,
        _LAYOUT_PUBLISH,
    ),
    "ossetia_route_stop_card": (
        ("Точка маршрута", ("value", "title", "text")),
        _LAYOUT_MEDIA,
        ("Дополнительные настройки", ("config",)),
        _LAYOUT_PUBLISH,
    ),
    "ossetia_hotel_card": (
        ("Отель", ("group_label", "title")),
        _LAYOUT_MEDIA,
        ("Теги", ("tags",)),
        _LAYOUT_PUBLISH,
    ),
    "ossetia_gastronomy_card": (
        ("Гастрономический формат", ("title", "text")),
        _LAYOUT_MEDIA,
        _LAYOUT_PUBLISH,
    ),
    "ossetia_unique_card": (
        ("Культурный акцент", ("label", "title")),
        _LAYOUT_MEDIA,
        _LAYOUT_PUBLISH,
    ),
    "dmc_hero_badge_card": (
        ("Тезис на первом экране", ("title",)),
        _LAYOUT_PUBLISH,
    ),
    "dmc_service_card": (
        ("Сервисный пункт", ("group_label", "title", "text")),
        _LAYOUT_PUBLISH,
    ),
    "dmc_capability_card": (
        ("Возможность", ("icon", "title", "text")),
        _LAYOUT_PUBLISH,
    ),
    "dmc_event_card": (
        ("Событие или incentive", ("eyebrow", "title", "text")),
        _LAYOUT_MEDIA,
        _LAYOUT_PUBLISH,
    ),
    "dmc_partnership_card": (
        ("Принцип партнёрства", ("title", "text")),
        _LAYOUT_PUBLISH,
    ),
    "programs_hero_badge_card": (
        ("Тезис на первом экране", ("title",)),
        _LAYOUT_PUBLISH,
    ),
    "program_format_card": (
        ("Формат программы", ("duration", "category", "title", "text")),
        _LAYOUT_MEDIA,
        _LAYOUT_LINK,
        ("Фильтры формата (JSON)", ("config",)),
        _LAYOUT_PUBLISH,
    ),
    "program_example_card": (
        ("Пример программы", ("eyebrow", "title", "text")),
        ("Список пунктов", ("bullets",)),
        _LAYOUT_MEDIA,
        _LAYOUT_PUBLISH,
    ),
    "exclusive_hero_badge_card": (
        ("Тезис на первом экране", ("title",)),
        _LAYOUT_PUBLISH,
    ),
    "exclusive_project_card": (
        ("Проект", ("label", "title")),
        _LAYOUT_MEDIA,
        _LAYOUT_PUBLISH,
    ),
    "exclusive_format_card": (
        ("Формат", ("title", "text")),
        _LAYOUT_MEDIA,
        _LAYOUT_LINK,
        _LAYOUT_PUBLISH,
    ),
    "exclusive_quote_card": (
        ("Цитата", ("title", "text", "subtitle")),
        _LAYOUT_PUBLISH,
    ),
    "contacts_hero_badge_card": (
        ("Тезис на первом экране", ("title",)),
        _LAYOUT_PUBLISH,
    ),
    "contact_channel_card": (
        ("Канал связи", ("icon", "label", "title", "link_label", "link_url")),
        _LAYOUT_PUBLISH,
    ),
    "contact_office_card": (
        ("Офис", ("eyebrow", "label", "title", "note")),
        _LAYOUT_LINK,
        _LAYOUT_PUBLISH,
    ),
    "contact_step_card": (
        ("Шаг до поездки", ("value", "title", "text")),
        _LAYOUT_PUBLISH,
    ),
    "privacy_policy_card": (
        ("Раздел политики", ("title", "text")),
        ("Список пунктов", ("bullets",)),
        _LAYOUT_PUBLISH,
    ),
}

CARD_FORM_DEFAULT_LAYOUT = (
    ("Основное", ("eyebrow", "title", "subtitle", "text")),
    _LAYOUT_MEDIA,
    ("Число и подпись", ("value", "label", "icon")),
    _LAYOUT_LINK,
    ("Категории", ("group_label", "duration", "category", "badge", "note")),
    ("Список пунктов", ("bullets",)),
    ("Теги", ("tags",)),
    ("Цена", ("price", "price_note")),
    ("Координаты", ("map_x", "map_y")),
    ("Дополнительные настройки", ("config",)),
    _LAYOUT_PUBLISH,
)


def get_card_form_layout(code: str | None):
    return CARD_FORM_LAYOUT.get(code or "", CARD_FORM_DEFAULT_LAYOUT)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SECTION_CHOICES = tuple((code, item.label) for code, item in SECTION_TYPES.items())
CARD_CHOICES = tuple((code, item.label) for code, item in CARD_TYPES.items())


def get_section_type(code: str) -> SectionType | None:
    return SECTION_TYPES.get(code)


def get_card_type(code: str) -> CardType | None:
    return CARD_TYPES.get(code)


def section_types_for_page(page_slug: str) -> list[SectionType]:
    """Unique section types owned by a page plus all repeatable section types."""
    result = [
        item for item in SECTION_TYPES.values()
        if item.page_slug == page_slug or item.repeatable
    ]
    return result


def unique_section_types_for_page(page_slug: str) -> list[SectionType]:
    return [item for item in SECTION_TYPES.values() if item.page_slug == page_slug and not item.repeatable]


def shared_section_types() -> list[SectionType]:
    return [item for item in SECTION_TYPES.values() if item.repeatable]


def card_types_for_section(section_code: str) -> list[CardType]:
    section = get_section_type(section_code)
    if section is None:
        return []
    return [CARD_TYPES[code] for code in section.card_types if code in CARD_TYPES]


def card_type_choices_for_section(section_code: str) -> tuple[tuple[str, str], ...]:
    return tuple((item.code, item.label) for item in card_types_for_section(section_code))


def section_model_names() -> list[str]:
    return [item.model_name for item in SECTION_TYPES.values()]


def card_model_names() -> list[str]:
    return [item.model_name for item in CARD_TYPES.values()]


def page_slug_for_section_type(code: str) -> str | None:
    item = get_section_type(code)
    return item.page_slug if item else None
