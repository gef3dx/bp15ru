"""Seed content for the bp15.ru dashboard, mapped from the public site templates.

All texts, images, links, orders and shared-section overrides mirror the real
pages of bp15.ru.  The data is intentionally kept declarative so the
``seed_dashboard`` management command can apply it idempotently.
"""

from __future__ import annotations

from .content_schema import get_section_type
from website.privacy_content import PRIVACY_CARDS, PRIVACY_META

# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

PAGES = [
    {
        "title": "Главная",
        "slug": "home",
        "path": "/",
        "nav_label": "Главная",
        "order": 0,
        "description": "Главная страница БЮРО путешествий: hero, доверие, форматы, маршруты, DMC и MICE, команда.",
        "seo_title": "БЮРО путешествий — Осетия с теми, кто здесь дома.",
        "seo_description": "Премиальное локальное бюро путешествий по Осетии и Кавказу. Частные маршруты, DMC и MICE, корпоративные программы.",
        "og_image_path": "images/hero-home.ed0604ec69.webp",
    },
    {
        "title": "О БЮРО",
        "slug": "bureau",
        "path": "/bureau/",
        "nav_label": "БЮРО",
        "order": 1,
        "description": "Страница бюро: команда, династийность, направления, преимущества и презентация.",
        "seo_title": "О БЮРО — БЮРО путешествий",
        "seo_description": "Команда местных экспертов с опытом 30+ лет. Путешествия по Осетии с личной ответственностью за результат.",
        "og_image_path": "images/hero-bureau.5b2de14e90.webp",
    },
    {
        "title": "Об Осетии",
        "slug": "ossetia",
        "path": "/ossetia/",
        "nav_label": "Об Осетии",
        "order": 2,
        "description": "Раздел об Осетии: достопримечательности, маршруты, отели, гастрономия и культурные уникальности.",
        "seo_title": "Об Осетии — БЮРО путешествий",
        "seo_description": "Горы, ущелья, достопримечательности, отели, гастрономия и культурная Осетия.",
        "og_image_path": "images/hero-ossetia.a0a832d4f6.webp",
    },
    {
        "title": "DMC и MICE",
        "slug": "dmc-mice",
        "path": "/dmc-mice/",
        "nav_label": "DMC и MICE",
        "order": 3,
        "description": "Деловые поездки, конференции, incentive и корпоративные события в Северной Осетии.",
        "seo_title": "DMC и MICE в Северной Осетии — БЮРО путешествий",
        "seo_description": "Локальный DMC-партнер для корпоративных поездок, конференций, incentive и событий в Северной Осетии.",
        "og_image_path": "images/hero-dmc.ac761bc3d3.webp",
    },
    {
        "title": "Программы",
        "slug": "programs",
        "path": "/programs/",
        "nav_label": "Программы",
        "order": 4,
        "description": "Каталог форматов и примеров программ путешествий по Осетии и Кавказу.",
        "seo_title": "Программы путешествий по Осетии — БЮРО путешествий",
        "seo_description": "Индивидуальные, культурные, гастрономические, активные и корпоративные программы по Осетии и Кавказу.",
        "og_image_path": "images/hero-programs.4e80009ff5.webp",
    },
    {
        "title": "Эксклюзив",
        "slug": "exclusive",
        "path": "/exclusive/",
        "nav_label": "Эксклюзив",
        "order": 5,
        "description": "Эксклюзивные частные программы, локальные истории, события и форматы вне открытого каталога.",
        "seo_title": "Эксклюзивные путешествия по Осетии — БЮРО путешествий",
        "seo_description": "Частные маршруты, локальные истории, гастрономические события и программы вне открытого каталога.",
        "og_image_path": "images/exclusive-landscape.3c2a0b7288.webp",
    },
    {
        "title": "Контакты",
        "slug": "contacts",
        "path": "/contacts/",
        "nav_label": "Контакты",
        "order": 6,
        "description": "Контакты БЮРО путешествий, форма запроса программы, офис во Владикавказе и шаги старта поездки.",
        "seo_title": "Контакты — БЮРО путешествий",
        "seo_description": "Связаться с БЮРО путешествий во Владикавказе и запросить программу по Осетии.",
        "og_image_path": "images/hero-contacts.13f3e5212f.webp",
    },
    {
        "title": "Политика конфиденциальности",
        "slug": "privacy",
        "path": "/privacy/",
        "nav_label": "Политика конфиденциальности",
        "order": 7,
        "description": "Политика обработки персональных данных и использования cookie на сайте bp15.ru.",
        "seo_title": "Политика обработки персональных данных — БЮРО путешествий",
        "seo_description": "Политика обработки персональных данных и использования cookie на сайте bp15.ru.",
        "og_image_path": "",
    },
]


# ---------------------------------------------------------------------------
# Main navigation menu
# ---------------------------------------------------------------------------

MENU_ITEMS = [
    {"label": "БЮРО", "url": "/bureau/", "order": 0},
    {"label": "Об Осетии", "url": "/ossetia/", "order": 1},
    {"label": "DMC и MICE", "url": "/dmc-mice/", "order": 2},
    {"label": "Программы", "url": "/programs/", "order": 3},
    {"label": "Эксклюзив", "url": "/exclusive/", "order": 4},
    {"label": "Контакты", "url": "/contacts/", "order": 5},
]


# ---------------------------------------------------------------------------
# Shared sections
# ---------------------------------------------------------------------------

SHARED_SECTIONS = [
    {
        "section_type": "route_map",
        "title": "Собираем регион как цельную историю.",
        "eyebrow": "7 опорных точек",
        "subtitle": "",
        "description": "Выберите точку — карта покажет характер места. В реальной программе последовательность и длительность определяем под задачу.",
        "image_path": "images/valley-panorama.ed0604ec69.webp",
        "image_alt": "Панорама долины",
        "cards": [
            {
                "card_type": "route_map_point_card", "title": "Владикавказ", "value": "01",
                "image_path": "images/unique-city.2e2a53228e.webp", "map_x": 90, "map_y": 405,
                "link_url": "/programs/",
                "config": {"route": "vlad", "label": "ВЛАДИКАВКАЗ", "dx": 14, "dy": 4, "anchor": "start"},
            },
            {
                "card_type": "route_map_point_card", "title": "Фиагдон", "value": "02",
                "image_path": "images/route-fiagdon-wide.fb3491edb1.webp", "map_x": 370, "map_y": 230,
                "link_url": "/programs/",
                "config": {"route": "fiag", "label": "ФИАГДОН", "dx": 14, "dy": 4, "anchor": "start"},
            },
            {
                "card_type": "route_map_point_card", "title": "Даргавс", "value": "03",
                "image_path": "images/dargavs-wide.5f6d5b4f35.webp", "map_x": 565, "map_y": 128,
                "link_url": "/programs/",
                "config": {"route": "darg", "label": "ДАРГАВС", "dx": -14, "dy": 4, "anchor": "end"},
            },
            {
                "card_type": "route_map_point_card", "title": "Куртатинское ущелье", "value": "04",
                "image_path": "images/attraction-kurtat.fd03c54dbd.webp", "map_x": 490, "map_y": 180,
                "link_url": "/programs/",
                "config": {"route": "kurt", "label": "КУРТАТ", "dx": -12, "dy": -16, "anchor": "end"},
            },
            {
                "card_type": "route_map_point_card", "title": "Цей", "value": "05",
                "image_path": "images/route-tsey.6b4106880a.webp", "map_x": 245, "map_y": 300,
                "link_url": "/programs/",
                "config": {"route": "tsey", "label": "ЦЕЙ", "dx": 14, "dy": 4, "anchor": "start"},
            },
            {
                "card_type": "route_map_point_card", "title": "Алагир", "value": "06",
                "image_path": "images/attraction-alagir.369d2ffff9.webp", "map_x": 172, "map_y": 325,
                "link_url": "/programs/",
                "config": {"route": "alagir", "label": "АЛАГИР", "dx": 14, "dy": 4, "anchor": "start"},
            },
            {
                "card_type": "route_map_point_card", "title": "Дигория", "value": "07",
                "image_path": "images/map-digoria.9476c4415a.webp", "map_x": 620, "map_y": 95,
                "link_url": "/programs/",
                "config": {"route": "dig", "label": "ДИГОРИЯ", "dx": -52, "dy": -22, "anchor": "start"},
            },
        ],
    },
    {
        "section_type": "cta",
        "title": "Соберем Ваше путешествие по Осетии.",
        "eyebrow": "",
        "subtitle": "",
        "description": "",
        "cta_label": "Оставить заявку",
        "cta_url": "#",
        "image_path": "images/exclusive-towers.d640f79bf3.webp",
        "image_alt": "Горы Северной Осетии",
        "cards": [],
    },
]

PLACEMENTS = [
    ("home", "route_map", 4, {}),
    ("home", "cta", 8, {
        "eyebrow": "Ваша Осетия",
        "title": "Соберем Ваше путешествие по Осетии.",
        "subtitle": "Без шаблонов: под даты, интересы, состав группы и желаемый ритм.",
        "cta_label": "Оставить заявку",
        "image_path": "images/exclusive-towers.d640f79bf3.webp",
    }),
    ("bureau", "cta", 6, {
        "title": "Одна команда. Один регион. Одна ответственность за результат.",
        "cta_label": "Обсудить поездку",
        "image_path": "images/route-fiagdon-wide.fb3491edb1.webp",
    }),
    ("ossetia", "route_map", 3, {}),
    ("ossetia", "cta", 7, {
        "title": "Покажем Осетию в правильном ритме.",
        "cta_label": "Подобрать маршрут",
        "image_path": "images/route-fiagdon.5296db9748.webp",
    }),
    ("dmc-mice", "cta", 5, {
        "title": "Соберем проект, который спокойно выдержит реальность.",
        "cta_label": "Запросить DMC предложение",
        "image_path": "images/dmc-show.f6f3bbcf15.webp",
    }),
    ("programs", "cta", 3, {
        "title": "Расскажите, какой должна быть поездка. Маршрут соберем мы.",
        "cta_label": "Запросить программу",
        "image_path": "images/horses-valley.cf0e02aa1b.webp",
    }),
    ("exclusive", "cta", 6, {
        "title": "Доступ начинается с доверия.",
        "subtitle": "Расскажите, что для Вас действительно важно в поездке.",
        "cta_label": "Оставить запрос",
        "image_path": "images/towers-atmosphere.a23ba57553.webp",
    }),
    ("contacts", "cta", 5, {
        "title": "Соберем Ваше путешествие по Осетии.",
        "cta_label": "Оставить заявку",
        "image_path": "images/map-digoria.9476c4415a.webp",
    }),
]


# ---------------------------------------------------------------------------
# Unique page sections + cards
# ---------------------------------------------------------------------------

SECTIONS = [
    # --- Home -------------------------------------------------------------
    {
        "page_slug": "home", "section_type": "home_hero", "order": 0,
        "eyebrow": "БЮРО путешествий · Северная Осетия",
        "title": "Осетия с теми, кто здесь дома.",
        "subtitle": "Авторские маршруты, деловые программы и частные путешествия по Кавказу от команды с опытом 30+ лет.",
        "cta_label": "Подобрать программу", "cta_url": "#",
        "secondary_cta_label": "Смотреть программы", "secondary_cta_url": "/programs/",
        "background_image_path": "images/hero-home.ed0604ec69.webp",
        "image_alt": "Горы Северной Осетии",
        "cards": [
            {"card_type": "home_hero_card", "title": "года в туризме", "value": "32", "label": "года в туризме", "config": {"key": "years"}},
            {"card_type": "home_hero_card", "title": "реализованных проектов", "value": "1 000+", "label": "реализованных проектов", "config": {"key": "projects"}},
            {"card_type": "home_hero_card", "title": "DMC проектов", "value": "150+", "label": "DMC проектов", "config": {"key": "dmc"}},
            {"card_type": "home_hero_card", "title": "гостей", "value": "24 000+", "label": "гостей", "config": {"key": "guests"}},
            {"card_type": "home_hero_card", "title": "маршрутов", "value": "30+", "label": "маршрутов", "config": {"key": "routes"}},
        ],
    },
    {
        "page_slug": "home", "section_type": "home_trust", "order": 1,
        "eyebrow": "Почему нам доверяют",
        "title": "Мы знаем не только маршрут. Мы знаем, как он живет.",
        "subtitle": "Дороги, сезоны, люди, ритм группы и десятки незаметных деталей — из них складывается спокойная поездка.",
        "cards": [
            {"card_type": "home_trust_card", "title": "Местные корни", "value": "01", "text": "Для нас Осетия — не направление в каталоге, а дом."},
            {"card_type": "home_trust_card", "title": "Знание региона", "value": "02", "text": "Понимаем логистику, погоду, сезонность и контекст каждого места."},
            {"card_type": "home_trust_card", "title": "Опыт 30+ лет", "value": "03", "text": "Организуем частные, групповые и деловые поездки разного масштаба."},
            {"card_type": "home_trust_card", "title": "Надежные партнеры", "value": "04", "text": "Работаем с проверенными водителями, гидами, отелями и площадками."},
            {"card_type": "home_trust_card", "title": "Разные форматы", "value": "05", "text": "От одного дня до MICE-проекта с полной координацией на месте."},
        ],
    },
    {
        "page_slug": "home", "section_type": "home_formats", "order": 2,
        "eyebrow": "Форматы путешествий",
        "title": "Выберите ритм. Остальное соберем вокруг Вас.",
        "subtitle": "Базовые форматы — не готовые пакеты, а отправная точка для персональной программы.",
        "cards": [
            {"card_type": "home_format_card", "title": "Короткое знакомство с Осетией", "label": "1–2 дня", "duration": "1–2 дня", "image_path": "images/route-fiagdon.5296db9748.webp", "link_url": "/programs/"},
            {"card_type": "home_format_card", "title": "Горы, город и история", "label": "3–4 дня", "duration": "3–4 дня", "image_path": "images/program-2.28a0716470.webp", "link_url": "/programs/"},
            {"card_type": "home_format_card", "title": "Осетия в полном ритме", "label": "5–7 дней", "duration": "5–7 дней", "image_path": "images/format-active.76f89eb700.webp", "link_url": "/programs/"},
            {"card_type": "home_format_card", "title": "Маршрут только для Вас", "label": "Индивидуально", "duration": "Индивидуально", "image_path": "images/service-couple.f06da98618.webp", "link_url": "#"},
            {"card_type": "home_format_card", "title": "Поездки и события под ключ", "label": "Корпоративно", "duration": "Корпоративно", "image_path": "images/dmc-show.f6f3bbcf15.webp", "link_url": "/dmc-mice/"},
            {"card_type": "home_format_note_card", "title": "Индивидуально", "icon": "↗", "text": "Ваши даты, интересы, темп и уровень комфорта."},
            {"card_type": "home_format_note_card", "title": "Корпоративно", "icon": "◎", "text": "Деловая часть, логистика, размещение и впечатления — в одной программе."},
            {"card_type": "home_format_note_card", "title": "Эксклюзивно", "icon": "✦", "text": "Люди, места и форматы, которых нет в открытом каталоге."},
        ],
    },
    {
        "page_slug": "home", "section_type": "home_routes", "order": 3,
        "eyebrow": "Популярные маршруты",
        "title": "Не набор точек на карте, а цельная поездка.",
        "subtitle": "Каждый маршрут учитывает дорогу, сезон, погоду, состав группы и запас времени.",
        "anchor": "routes",
        "cards": [
            {"card_type": "home_route_card", "title": "Владикавказ — Фиагдон — Даргавс", "label": "Классика", "image_path": "images/route-fiagdon-wide.fb3491edb1.webp", "link_url": "/programs/"},
            {"card_type": "home_route_card", "title": "Дигория и горные ущелья", "label": "Горы", "image_path": "images/route-digoria.2eacb25d3c.webp", "link_url": "/programs/"},
            {"card_type": "home_route_card", "title": "Цей, Алагир и водопады", "label": "Природа", "image_path": "images/route-tsey.6b4106880a.webp", "link_url": "/programs/"},
            {"card_type": "home_route_card", "title": "Гастрономическая Осетия", "label": "Вкус", "image_path": "images/route-gastro.d76047379d.webp", "link_url": "/programs/"},
        ],
    },
    {
        "page_slug": "home", "section_type": "home_dmc", "order": 5,
        "eyebrow": "DMC & MICE",
        "title": "Надежный локальный партнер в Осетии.",
        "subtitle": "Деловые поездки, incentive-программы, конференции и корпоративные выезды под ключ.",
        "cta_label": "DMC и MICE", "cta_url": "/dmc-mice/",
        "image_path": "images/home-dmc-service.0089e7f953.webp",
        "image_alt": "Корпоративная программа в Осетии",
        "cards": [
            {"card_type": "home_dmc_card", "title": "Логистика", "text": "Трансферы, размещение, тайминг и резервные сценарии."},
            {"card_type": "home_dmc_card", "title": "Координация", "text": "Один ответственный партнер на месте на протяжении всей программы."},
            {"card_type": "home_dmc_card", "title": "Деловая часть", "text": "Площадки, предприятия, эксперты и протокольные задачи."},
            {"card_type": "home_dmc_card", "title": "Впечатления", "text": "Гастрономия, активные форматы и закрытые локации."},
        ],
    },
    {
        "page_slug": "home", "section_type": "home_highlights", "order": 6,
        "title": "Гастрономия и эксклюзив",
        "cards": [
            {
                "card_type": "home_highlight_card", "eyebrow": "Гастрономия",
                "title": "Кухня как способ понять дом.",
                "text": "Трапезы в горных селениях, пироги, сыр и локальные продукты становятся частью маршрута.",
                "image_path": "images/gastro-picnic.9ae04213f2.webp",
                "link_url": "/ossetia/#gastronomy", "link_label": "Открыть гастрономию",
                "image_alt": "Гастрономическая программа",
            },
            {
                "card_type": "home_highlight_card", "eyebrow": "Эксклюзив",
                "title": "Осетия, которую показывают своим.",
                "text": "Частные маршруты, локальные истории, нестандартные локации и события вне каталога.",
                "image_path": "images/hero-exclusive.f8733355e3.webp",
                "link_url": "/exclusive/", "link_label": "Узнать больше",
                "image_alt": "Эксклюзивная поездка",
            },
        ],
    },
    {
        "page_slug": "home", "section_type": "home_team", "order": 7,
        "eyebrow": "Команда",
        "title": "Люди, которые отвечают за Вашу поездку.",
        "subtitle": "Мы показываем Осетию так, как показывают свой дом.",
        "description": "Одна команда. Один регион. Одна ответственность за результат — от первого маршрута до последнего трансфера.",
        "cta_label": "О БЮРО", "cta_url": "/bureau/",
        "image_path": "images/team-main.2ba26aa772.webp",
        "image_alt": "Команда БЮРО путешествий",
        "cards": [],
    },

    # --- Bureau -----------------------------------------------------------
    {
        "page_slug": "bureau", "section_type": "bureau_hero", "order": 0,
        "eyebrow": "БЮРО путешествий · Северная Осетия",
        "title": "Бюро, которое знает Осетию изнутри.",
        "subtitle": "Команда местных экспертов, гидов и организаторов. Осетия для нас — дом, семейная история и территория ответственности.",
        "cta_label": "Подобрать программу", "cta_url": "#",
        "secondary_cta_label": "Смотреть программы", "secondary_cta_url": "/programs/",
        "background_image_path": "images/hero-bureau.5b2de14e90.webp",
        "cards": [
            {"card_type": "bureau_hero_badge_card", "title": "Живем в Осетии", "value": "Живем в Осетии"},
            {"card_type": "bureau_hero_badge_card", "title": "Династия в туризме", "value": "Династия в туризме"},
            {"card_type": "bureau_hero_badge_card", "title": "Знание региона", "value": "Знание региона"},
            {"card_type": "bureau_hero_badge_card", "title": "Личная ответственность", "value": "Личная ответственность"},
        ],
    },
    {
        "page_slug": "bureau", "section_type": "bureau_about", "order": 1,
        "eyebrow": "О нас",
        "title": "Более 30 лет организуем путешествия, деловые программы и частные маршруты.",
        "subtitle": "Мы отвечаем за Вашу встречу с Осетией — от первого маршрута до последнего трансфера.",
        "image_path": "images/team-alt.0cf922ce3e.webp",
        "image_alt": "Команда в горах",
        "cards": [
            {"card_type": "bureau_stat_card", "title": "года в туризме", "value": "32", "label": "года в туризме"},
            {"card_type": "bureau_stat_card", "title": "гостей", "value": "24 000+", "label": "гостей"},
            {"card_type": "bureau_stat_card", "title": "проектов", "value": "1 000+", "label": "проектов"},
            {"card_type": "bureau_stat_card", "title": "DMC проектов", "value": "150+", "label": "DMC проектов"},
        ],
    },
    {
        "page_slug": "bureau", "section_type": "bureau_dynasty", "order": 2,
        "eyebrow": "Династийность",
        "title": "«Знание региона передается через опыт, личные связи, семейные истории и уважение к месту».",
        "subtitle": "Опыт — это не количество маршрутов в базе.",
        "description": "Это умение понимать людей, предвидеть изменение дороги и погоды, знать, где не стоит торопиться, а где важен точный тайминг. Такое знание невозможно собрать за сезон — оно передается и накапливается годами.",
        "cards": [],
    },
    {
        "page_slug": "bureau", "section_type": "bureau_directions", "order": 3,
        "eyebrow": "Наши направления",
        "title": "Четыре масштаба одной Осетии.",
        "cards": [
            {"card_type": "bureau_direction_card", "title": "Экскурсии по Владикавказу", "label": "Город", "image_path": "images/unique-city.2e2a53228e.webp", "link_url": "/ossetia/", "image_alt": "Владикавказ"},
            {"card_type": "bureau_direction_card", "title": "Горные маршруты", "label": "Горы", "image_path": "images/route-digoria.2eacb25d3c.webp", "link_url": "/ossetia/", "image_alt": "Горные маршруты"},
            {"card_type": "bureau_direction_card", "title": "Приключенческие туры", "label": "Движение", "image_path": "images/format-active.76f89eb700.webp", "link_url": "/programs/", "image_alt": "Приключенческие туры"},
            {"card_type": "bureau_direction_card", "title": "Корпоративный туризм", "label": "Business", "image_path": "images/dmc-show.f6f3bbcf15.webp", "link_url": "/dmc-mice/", "image_alt": "Корпоративный туризм"},
        ],
    },
    {
        "page_slug": "bureau", "section_type": "bureau_advantages", "order": 4,
        "eyebrow": "Почему БЮРО",
        "title": "Сервис, который держится на ответственности.",
        "subtitle": "Комфорт и безопасность — не отдельная опция, а базовая часть каждого проекта.",
        "cards": [
            {"card_type": "bureau_advantage_card", "title": "Опыт", "icon": "30+", "text": "Три десятилетия работы в регионе."},
            {"card_type": "bureau_advantage_card", "title": "Местные эксперты", "icon": "⌂", "text": "Живем здесь и работаем с людьми, которых знаем лично."},
            {"card_type": "bureau_advantage_card", "title": "Контекст", "icon": "↝", "text": "Маршруты имеют логику, ритм и смысл."},
            {"card_type": "bureau_advantage_card", "title": "Комфорт", "icon": "✓", "text": "Проверяем детали до поездки и во время нее."},
            {"card_type": "bureau_advantage_card", "title": "Под задачу", "icon": "◌", "text": "Перестраиваем программу под людей, а не наоборот."},
        ],
    },
    {
        "page_slug": "bureau", "section_type": "bureau_presentation", "order": 5,
        "title": "Презентация БЮРО",
        "cta_label": "Скачать презентацию БЮРО",
        "cta_url": "downloads/Buro_travel_presentation.pdf",
        "cards": [],
    },

    # --- Ossetia ----------------------------------------------------------
    {
        "page_slug": "ossetia", "section_type": "ossetia_hero", "order": 0,
        "eyebrow": "БЮРО путешествий · Северная Осетия",
        "title": "Об Осетии.",
        "subtitle": "Горы, башни, городская культура, аланское наследие, гастрономия и гостеприимство.",
        "cta_label": "Подобрать программу", "cta_url": "#",
        "secondary_cta_label": "Смотреть программы", "secondary_cta_url": "/programs/",
        "background_image_path": "images/hero-ossetia.a0a832d4f6.webp",
        "cards": [
            {"card_type": "ossetia_hero_badge_card", "title": "Горы и ущелья", "value": "Горы и ущелья"},
            {"card_type": "ossetia_hero_badge_card", "title": "Аланское наследие", "value": "Аланское наследие"},
            {"card_type": "ossetia_hero_badge_card", "title": "Владикавказ", "value": "Владикавказ"},
            {"card_type": "ossetia_hero_badge_card", "title": "Гастрономия", "value": "Гастрономия"},
        ],
    },
    {
        "page_slug": "ossetia", "section_type": "ossetia_attractions", "order": 1,
        "eyebrow": "Достопримечательности",
        "title": "Пять образов Осетии, с которых стоит начать.",
        "subtitle": "История, башни, склепы, водопады, источники и виды — без гонки по чек-листу.",
        "cards": [
            {"card_type": "ossetia_attraction_card", "title": "Даргавс", "label": "История", "image_path": "images/attraction-dargavs.11e7e627e8.webp"},
            {"card_type": "ossetia_attraction_card", "title": "Цейское ущелье", "label": "Горы", "image_path": "images/attraction-tsey.eddb0ac381.webp"},
            {"card_type": "ossetia_attraction_card", "title": "Куртатинское ущелье", "label": "Башни", "image_path": "images/attraction-kurtat.fd03c54dbd.webp"},
            {"card_type": "ossetia_attraction_card", "title": "Алагирское ущелье", "label": "Скалы", "image_path": "images/attraction-alagir.369d2ffff9.webp"},
            {"card_type": "ossetia_attraction_card", "title": "Дигория", "label": "Природа", "image_path": "images/attraction-digoria.d430467813.webp"},
        ],
    },
    {
        "page_slug": "ossetia", "section_type": "ossetia_routes", "order": 2,
        "eyebrow": "Маршруты",
        "title": "Маршруты с понятной логикой.",
        "subtitle": "Дорога, сезон, погода, состав группы и темп — все учитывается до выезда.",
        "anchor": "routes",
        "cards": [
            {"card_type": "ossetia_route_stop_card", "title": "Владикавказ", "value": "01", "text": "Городская отправная точка.", "image_path": "images/unique-city.2e2a53228e.webp", "config": {"route": "vlad"}},
            {"card_type": "ossetia_route_stop_card", "title": "Фиагдон", "value": "02", "text": "Куртатинское ущелье и башенная архитектура.", "image_path": "images/route-fiagdon-wide.fb3491edb1.webp", "config": {"route": "fiag", "routes": "fiag kurt"}},
            {"card_type": "ossetia_route_stop_card", "title": "Даргавс", "value": "03", "text": "История и горный ландшафт.", "image_path": "images/dargavs-wide.5f6d5b4f35.webp", "config": {"route": "darg"}},
            {"card_type": "ossetia_route_stop_card", "title": "Цей / Алагир", "value": "04", "text": "Природа, каньоны и высокогорье.", "image_path": "images/route-tsey.6b4106880a.webp", "config": {"route": "tsey", "routes": "tsey alagir"}},
            {"card_type": "ossetia_route_stop_card", "title": "Дигория", "value": "05", "text": "Финальный акцент для многодневной программы.", "image_path": "images/map-digoria.9476c4415a.webp", "config": {"route": "dig"}},
        ],
    },
    {
        "page_slug": "ossetia", "section_type": "ossetia_hotels", "order": 4,
        "eyebrow": "Объекты размещения",
        "title": "Город или горы — подберем правильную базу.",
        "subtitle": "Смотрим не только на категорию отеля, но и на логистику всей программы.",
        "cards": [
            {"card_type": "ossetia_hotel_card", "group_label": "Городские отели", "title": "Парк Отель Владикавказ", "image_path": "images/hotel-park.b234b409d2.webp", "tags": ["центр", "деловые группы", "комфорт"]},
            {"card_type": "ossetia_hotel_card", "group_label": "Городские отели", "title": "Владикавказ", "image_path": "images/hotel-vladikavkaz.31e1e83336.webp", "tags": ["панорама", "центр", "группы"]},
            {"card_type": "ossetia_hotel_card", "group_label": "Городские отели", "title": "Империал", "image_path": "images/hotel-imperial.0caaa5e666.webp", "tags": ["исторический центр", "камерность"]},
            {"card_type": "ossetia_hotel_card", "group_label": "Городские отели", "title": "Планета Люкс", "image_path": "images/hotel-planeta.fdee015639.webp", "tags": ["город", "логистика", "комфорт"]},
            {"card_type": "ossetia_hotel_card", "group_label": "Горные отели", "title": "Роза Ветров", "image_path": "images/hotel-wind.acfffee450.webp", "tags": ["горы", "виды", "тишина"]},
            {"card_type": "ossetia_hotel_card", "group_label": "Горные отели", "title": "Forrest Terrace Hotel", "image_path": "images/hotel-forrest.a7da1b5b9a.webp", "tags": ["терраса", "горы", "вечер"]},
            {"card_type": "ossetia_hotel_card", "group_label": "Горные отели", "title": "Тана Парк", "image_path": "images/hotel-taana.e6bae9da5d.webp", "tags": ["природа", "пространство", "группы"]},
            {"card_type": "ossetia_hotel_card", "group_label": "Горные отели", "title": "Харес", "image_path": "images/hotel-pushkin.32a298b5a3.webp", "tags": ["горный формат", "маршруты рядом"]},
        ],
    },
    {
        "page_slug": "ossetia", "section_type": "ossetia_gastronomy", "order": 5,
        "eyebrow": "Гастрономия",
        "title": "Осетинская кухня как часть маршрута.",
        "subtitle": "Кухня здесь не дополнение к маршруту, а способ понять дом, семью и традицию.",
        "image_path": "images/gastro-cover.44b67412a8.webp",
        "image_alt": "Осетинская гастрономия",
        "anchor": "gastronomy",
        "cards": [
            {"card_type": "ossetia_gastronomy_card", "title": "Обед в этно-ауле", "text": "Традиционная кухня в контексте места.", "image_path": "images/exclusive-table.260daab324.webp"},
            {"card_type": "ossetia_gastronomy_card", "title": "Трапеза у горца", "text": "Камерная встреча и живой разговор.", "image_path": "images/gastro-local.0648987a8d.webp"},
            {"card_type": "ossetia_gastronomy_card", "title": "Сыроварня", "text": "Локальный продукт и ремесло.", "image_path": "images/gastro-cheese.05e43b4a59.webp"},
            {"card_type": "ossetia_gastronomy_card", "title": "Пироги с историей", "text": "Не мастер-класс ради фото, а знакомство с традицией.", "image_path": "images/gastro-pies.ff1f2ed934.webp"},
            {"card_type": "ossetia_gastronomy_card", "title": "Аланский вечер", "text": "Музыка, кухня и ритуал гостеприимства.", "image_path": "images/gastro-evening.be5af96256.webp"},
            {"card_type": "ossetia_gastronomy_card", "title": "Панорамный пикник", "text": "Сервировка и гастрономия там, где главным остается пейзаж.", "image_path": "images/gastro-table.a8ef38b805.webp"},
        ],
    },
    {
        "page_slug": "ossetia", "section_type": "ossetia_uniqueness", "order": 6,
        "eyebrow": "Уникальности",
        "title": "Осетия — это не только горы.",
        "subtitle": "Городская культура, театр, музыка, архитектура и аланское наследие дают поездке глубину.",
        "cards": [
            {"card_type": "ossetia_unique_card", "title": "Архитектурный город", "label": "Проспект Мира", "image_path": "images/unique-city.2e2a53228e.webp", "image_alt": "Владикавказ"},
            {"card_type": "ossetia_unique_card", "title": "Театральная культура", "label": "Театры", "image_path": "images/unique-art.ee0dae8610.webp", "image_alt": "Культурное пространство"},
            {"card_type": "ossetia_unique_card", "title": "Ритм города и традиции", "label": "Музыка", "image_path": "images/unique-dance.06e4129fe7.webp", "image_alt": "Осетинский танец"},
            {"card_type": "ossetia_unique_card", "title": "Живая история", "label": "Музей и наследие", "image_path": "images/unique-mountains.f8a45cec5d.webp", "image_alt": "Аланское наследие"},
        ],
    },

    # --- DMC & MICE -------------------------------------------------------
    {
        "page_slug": "dmc-mice", "section_type": "dmc_hero", "order": 0,
        "eyebrow": "БЮРО путешествий · Северная Осетия",
        "title": "DMC и MICE в Северной Осетии.",
        "subtitle": "Локальный партнер для деловых поездок, корпоративных программ, incentive-туров, конференций и событий.",
        "cta_label": "Подобрать программу", "cta_url": "#",
        "secondary_cta_label": "Смотреть программы", "secondary_cta_url": "/programs/",
        "background_image_path": "images/hero-dmc.ac761bc3d3.webp",
        "cards": [
            {"card_type": "dmc_hero_badge_card", "title": "150+ DMC проектов", "value": "150+ DMC проектов"},
            {"card_type": "dmc_hero_badge_card", "title": "Один координатор", "value": "Один координатор"},
            {"card_type": "dmc_hero_badge_card", "title": "Резервные сценарии", "value": "Резервные сценарии"},
            {"card_type": "dmc_hero_badge_card", "title": "Прозрачная отчетность", "value": "Прозрачная отчетность"},
        ],
    },
    {
        "page_slug": "dmc-mice", "section_type": "dmc_service", "order": 1,
        "eyebrow": "Сервис",
        "title": "До поездки думаем о рисках. На месте — о результате.",
        "subtitle": "Берем на себя детали, от которых зависит репутация всего проекта.",
        "cards": [
            {"card_type": "dmc_service_card", "group_label": "До поездки", "title": "Аудит задачи", "text": "Цель, аудитория, бюджет, ограничения."},
            {"card_type": "dmc_service_card", "group_label": "До поездки", "title": "Подбор локаций", "text": "Отели, площадки, предприятия, маршруты."},
            {"card_type": "dmc_service_card", "group_label": "До поездки", "title": "Логистика", "text": "Трансферы, тайминг, схема движения."},
            {"card_type": "dmc_service_card", "group_label": "До поездки", "title": "Резерв", "text": "Альтернативы на случай погоды и изменений."},
            {"card_type": "dmc_service_card", "group_label": "Во время мероприятия", "title": "Сопровождение", "text": "Команда БЮРО рядом с группой."},
            {"card_type": "dmc_service_card", "group_label": "Во время мероприятия", "title": "Координатор", "text": "Один контакт для всех оперативных вопросов."},
            {"card_type": "dmc_service_card", "group_label": "Во время мероприятия", "title": "Обратная связь", "text": "Контроль хода программы и быстрые корректировки."},
            {"card_type": "dmc_service_card", "group_label": "Во время мероприятия", "title": "Фото и видео", "text": "Организация контента по задаче проекта."},
        ],
    },
    {
        "page_slug": "dmc-mice", "section_type": "dmc_capabilities", "order": 2,
        "eyebrow": "Возможности",
        "title": "Девять способов упростить Ваш проект.",
        "cards": [
            {"card_type": "dmc_capability_card", "title": "Быстрая разработка", "icon": "↯", "text": "Собираем рабочую программу без лишних циклов согласований."},
            {"card_type": "dmc_capability_card", "title": "Гибкая цена", "icon": "₽", "text": "Разные уровни решения под бюджет и приоритеты."},
            {"card_type": "dmc_capability_card", "title": "Деловая программа", "icon": "▣", "text": "Площадки, встречи, конференции и протокол."},
            {"card_type": "dmc_capability_card", "title": "Логистика", "icon": "→", "text": "Транспорт, рассадки, маршруты, тайминг."},
            {"card_type": "dmc_capability_card", "title": "Гиды и эксперты", "icon": "◎", "text": "Проверенные люди с контекстом и опытом."},
            {"card_type": "dmc_capability_card", "title": "Профильные предприятия", "icon": "⌂", "text": "Организация деловых и отраслевых визитов."},
            {"card_type": "dmc_capability_card", "title": "Разные форматы", "icon": "◫", "text": "От 10 человек до крупной корпоративной группы."},
            {"card_type": "dmc_capability_card", "title": "Комплексный сервис", "icon": "✓", "text": "Одна команда на всей цепочке."},
            {"card_type": "dmc_capability_card", "title": "Уникальные локации", "icon": "✦", "text": "Горные площадки, гастроформаты, локальные встречи."},
        ],
    },
    {
        "page_slug": "dmc-mice", "section_type": "dmc_events", "order": 3,
        "title": "События и incentive",
        "cards": [
            {
                "card_type": "dmc_event_card", "eyebrow": "События",
                "title": "Площадка становится частью впечатления.",
                "text": "Горный пикник, закрытый ужин или корпоративная площадка — с сервисом, соответствующим задаче.",
                "image_path": "images/dmc-catering.ef0971e977.webp", "image_alt": "Фуршет на мероприятии",
            },
            {
                "card_type": "dmc_event_card", "eyebrow": "Incentive",
                "title": "Командный формат без шаблонов.",
                "text": "Активные сценарии, культурная программа и гастрономия в одном ритме.",
                "image_path": "images/dmc-quads.ca4968d68c.webp", "image_alt": "Активная корпоративная программа",
            },
        ],
    },
    {
        "page_slug": "dmc-mice", "section_type": "dmc_partnership", "order": 4,
        "eyebrow": "Партнерство",
        "title": "Надежный DMC партнер для MICE-агентств.",
        "subtitle": "Знаем Кавказ изнутри. Работаем как партнеры. Бережем репутацию.",
        "cta_label": "Запросить DMC предложение", "cta_url": "#",
        "secondary_cta_label": "Связаться с координатором", "secondary_cta_url": "tel:+79289384004",
        "cards": [
            {"card_type": "dmc_partnership_card", "title": "Локальная экспертиза", "text": "Решения основаны на реальном знании региона."},
            {"card_type": "dmc_partnership_card", "title": "Партнерская модель", "text": "Уважаем роли и коммуникацию агентства с клиентом."},
            {"card_type": "dmc_partnership_card", "title": "Прозрачность", "text": "Понятные сметы, изменения и отчетность."},
            {"card_type": "dmc_partnership_card", "title": "Ответственность", "text": "Один контур управления на месте."},
        ],
    },

    # --- Programs ---------------------------------------------------------
    {
        "page_slug": "programs", "section_type": "programs_hero", "order": 0,
        "eyebrow": "БЮРО путешествий · Северная Осетия",
        "title": "Программы путешествий по Осетии и Кавказу.",
        "subtitle": "Маршруты под даты, состав группы, сезон и желаемый ритм.",
        "cta_label": "Подобрать программу", "cta_url": "#",
        "secondary_cta_label": "Смотреть программы", "secondary_cta_url": "#formats",
        "background_image_path": "images/hero-programs.4e80009ff5.webp",
        "cards": [
            {"card_type": "programs_hero_badge_card", "title": "1–2 дня", "value": "1–2 дня"},
            {"card_type": "programs_hero_badge_card", "title": "3–7 дней", "value": "3–7 дней"},
            {"card_type": "programs_hero_badge_card", "title": "Культура", "value": "Культура"},
            {"card_type": "programs_hero_badge_card", "title": "Гастрономия", "value": "Гастрономия"},
            {"card_type": "programs_hero_badge_card", "title": "Активный отдых", "value": "Активный отдых"},
            {"card_type": "programs_hero_badge_card", "title": "Бизнес", "value": "Бизнес"},
        ],
    },
    {
        "page_slug": "programs", "section_type": "programs_formats", "order": 1,
        "eyebrow": "Форматы",
        "title": "Программа начинается не с шаблона, а с Вашей задачи.",
        "subtitle": "Ниже — семь отправных точек. Любую из них можно перестроить по датам, группе и темпу.",
        "anchor": "formats",
        "cards": [
            {
                "card_type": "program_format_card", "duration": "1–2 дня", "category": "культура",
                "title": "Краткосрочные туры",
                "text": "Город, одно ущелье, ключевая история и правильная гастрономическая остановка.",
                "link_label": "Смотреть пример", "link_url": "#sample-1",
                "image_path": "images/program-1.93d05daca2.webp", "image_alt": "Короткая программа",
                "config": {"categories": "short culture"},
            },
            {
                "card_type": "program_format_card", "duration": "3–7 дней", "category": "",
                "title": "Продолжительные программы",
                "text": "Несколько ущелий, город, отдых и время для более глубокого знакомства.",
                "link_label": "Смотреть пример", "link_url": "#sample-2",
                "image_path": "images/program-2.28a0716470.webp", "image_alt": "Продолжительная программа",
                "config": {"categories": "long"},
            },
            {
                "card_type": "program_format_card", "duration": "", "category": "культура",
                "title": "Культурно-исторические",
                "text": "Аланское наследие, город, башни, театр, музыка и локальные истории.",
                "link_label": "Собрать программу", "link_url": "#",
                "image_path": "images/format-culture.c73c1f445b.webp", "image_alt": "Культурная программа",
                "config": {"categories": "culture"},
            },
            {
                "card_type": "program_format_card", "duration": "", "category": "гастрономия",
                "title": "Гастрономические",
                "text": "Пироги, сыр, локальные продукты, пикник и встречи вокруг стола.",
                "link_label": "Собрать программу", "link_url": "#",
                "image_path": "images/program-3.fc4b0734bf.webp", "image_alt": "Гастрономическая программа",
                "config": {"categories": "gastro"},
            },
            {
                "card_type": "program_format_card", "duration": "", "category": "активный отдых",
                "title": "Активный отдых",
                "text": "Рафтинг, квадроциклы, горные прогулки и приключенческие форматы.",
                "link_label": "Собрать программу", "link_url": "#",
                "image_path": "images/format-active.76f89eb700.webp", "image_alt": "Активный отдых",
                "config": {"categories": "active"},
            },
            {
                "card_type": "program_format_card", "duration": "", "category": "бизнес",
                "title": "Бизнес-форматы",
                "text": "Конференции, деловые визиты, корпоративные выезды и incentive.",
                "link_label": "DMC и MICE", "link_url": "/dmc-mice/",
                "image_path": "images/program-4.81ac1d00aa.webp", "image_alt": "Бизнес программа",
                "config": {"categories": "business"},
            },
            {
                "card_type": "program_format_card", "duration": "", "category": "специальные",
                "title": "Специальные предложения",
                "text": "Сезонные события, закрытые площадки и локальные форматы вне каталога.",
                "link_label": "Эксклюзив", "link_url": "/exclusive/",
                "image_path": "images/exclusive-horses.a262ff4e0e.webp", "image_alt": "Специальные форматы",
                "config": {"categories": "special"},
            },
        ],
    },
    {
        "page_slug": "programs", "section_type": "programs_examples", "order": 2,
        "eyebrow": "Примеры программ",
        "title": "Четыре сценария, которые можно перестроить под Вас.",
        "cta_label": "Запросить программу под задачу",
        "cta_url": "#",
        "anchor": "samples",
        "cards": [
            {
                "card_type": "program_example_card", "eyebrow": "Пример 01 · 1 день",
                "title": "Осетия за 1 день",
                "text": "Плотный, но спокойный маршрут для первого знакомства.",
                "bullets": "Владикавказ\nКуртатинское ущелье\nФиагдон\nДаргавс\nОбед с локальной кухней",
                "image_path": "images/route-fiagdon.5296db9748.webp", "image_alt": "Осетия за один день",
            },
            {
                "card_type": "program_example_card", "eyebrow": "Пример 02 · 3 дня",
                "title": "Горная Осетия за 3 дня",
                "text": "Баланс города, ущелий и времени без спешки.",
                "bullets": "Владикавказ\nФиагдон и Даргавс\nЦей или Алагир\nГорное размещение",
                "image_path": "images/route-tsey.6b4106880a.webp", "image_alt": "Горная Осетия за три дня",
            },
            {
                "card_type": "program_example_card", "eyebrow": "Пример 03 · гастрономия",
                "title": "Гастрономическая Осетия",
                "text": "Маршрут, в котором еда становится способом узнать регион.",
                "bullets": "Пироги с историей\nТрапеза\nСыроварня\nАланский вечер\nПанорамный пикник",
                "image_path": "images/gastro-pies.ff1f2ed934.webp", "image_alt": "Гастрономическая Осетия",
            },
            {
                "card_type": "program_example_card", "eyebrow": "Пример 04 · MICE",
                "title": "Корпоративная Осетия",
                "text": "Деловая часть и сильное впечатление от региона — в одной логике.",
                "bullets": "Конференция\nТрансферы и размещение\nТимбилдинг\nГастровечер\nКоординатор БЮРО",
                "image_path": "images/dmc-banquet.5ddc396baf.webp", "image_alt": "Корпоративная Осетия",
            },
        ],
    },

    # --- Exclusive --------------------------------------------------------
    {
        "page_slug": "exclusive", "section_type": "exclusive_hero", "order": 0,
        "eyebrow": "БЮРО путешествий · Северная Осетия",
        "title": "Эксклюзив.",
        "subtitle": "Личный доступ к Осетии: людям, историям, традициям, местам и форматам вне открытого каталога.",
        "cta_label": "Подобрать программу", "cta_url": "#",
        "secondary_cta_label": "Смотреть программы", "secondary_cta_url": "/programs/",
        "background_image_path": "images/exclusive-landscape.3c2a0b7288.webp",
        "cards": [
            {"card_type": "exclusive_hero_badge_card", "title": "Частный подход", "value": "Частный подход"},
            {"card_type": "exclusive_hero_badge_card", "title": "Локальные истории", "value": "Локальные истории"},
            {"card_type": "exclusive_hero_badge_card", "title": "Программы вне каталога", "value": "Программы вне каталога"},
        ],
    },
    {
        "page_slug": "exclusive", "section_type": "exclusive_story", "order": 1,
        "eyebrow": "Проекты от исторических осетин",
        "title": "История региона звучит иначе, когда ее рассказывают изнутри.",
        "subtitle": "Доступ к людям и историям, которые невозможно собрать поиском.",
        "description": "Мы не превращаем традицию в декорацию. Встреча появляется в программе только тогда, когда она уместна, уважительна и действительно добавляет контекст.",
        "cards": [],
    },
    {
        "page_slug": "exclusive", "section_type": "exclusive_projects", "order": 2,
        "title": "Проекты от исторических осетин",
        "cards": [
            {"card_type": "exclusive_project_card", "title": "Хранители башен", "label": "История", "image_path": "images/exclusive-towers.d640f79bf3.webp", "image_alt": "Башни Осетии"},
            {"card_type": "exclusive_project_card", "title": "Мастера традиций", "label": "Традиции", "image_path": "images/exclusive-host.2d380e5fab.webp", "image_alt": "Традиции Осетии"},
            {"card_type": "exclusive_project_card", "title": "Потомки известных родов", "label": "Люди", "image_path": "images/service-local.1b575a4552.webp", "image_alt": "Локальная встреча"},
        ],
    },
    {
        "page_slug": "exclusive", "section_type": "exclusive_experience", "order": 3,
        "eyebrow": "Реальный опыт",
        "title": "Локальные встречи, сезонные события, традиции и гастрономия.",
        "subtitle": "Эксклюзив — не «дороже». Это точнее, ближе и глубже.",
        "description": "Программа строится вокруг доступа и контекста: место может быть открытым для всех, но опыт — только Вашим.",
        "image_path": "images/exclusive-dinner.77579ab432.webp",
        "image_alt": "Частный гастрономический формат",
        "cards": [],
    },
    {
        "page_slug": "exclusive", "section_type": "exclusive_formats", "order": 4,
        "eyebrow": "Уникальные форматы",
        "title": "Четыре направления для программы вне каталога.",
        "cards": [
            {"card_type": "exclusive_format_card", "title": "Локальные истории", "text": "Встречи, разговоры и человеческий контекст региона.", "image_path": "images/service-people.d01f7663fe.webp", "image_alt": "Локальные истории", "link_url": "#"},
            {"card_type": "exclusive_format_card", "title": "Частные маршруты", "text": "Маршрут под Ваш ритм, без группы и стандартной сетки.", "image_path": "images/route-digoria.2eacb25d3c.webp", "image_alt": "Частный маршрут", "link_url": "#"},
            {"card_type": "exclusive_format_card", "title": "Гастрономические события", "text": "Сервировка, локация и сценарий, собранные в один опыт.", "image_path": "images/gastro-table.a8ef38b805.webp", "image_alt": "Гастрономическое событие", "link_url": "#"},
            {"card_type": "exclusive_format_card", "title": "Программы вне каталога", "text": "События и форматы, которые возникают под конкретную задачу.", "image_path": "images/exclusive-horses.a262ff4e0e.webp", "image_alt": "Программа вне каталога", "link_url": "#"},
        ],
    },
    {
        "page_slug": "exclusive", "section_type": "exclusive_quote", "order": 5,
        "title": "«Эксклюзив — это подлинность, доверие и Осетия, которую показывают только своим».",
        "cta_label": "Обсудить частную программу", "cta_url": "#",
        "cards": [],
    },

    # --- Contacts ---------------------------------------------------------
    {
        "page_slug": "contacts", "section_type": "contacts_hero", "order": 0,
        "eyebrow": "БЮРО путешествий · Северная Осетия",
        "title": "Контакты.",
        "subtitle": "Поможем подобрать маршрут, рассчитать программу или обсудить DMC и MICE запрос.",
        "cta_label": "Подобрать программу", "cta_url": "#",
        "secondary_cta_label": "Смотреть программы", "secondary_cta_url": "/programs/",
        "background_image_path": "images/hero-contacts.13f3e5212f.webp",
        "cards": [
            {"card_type": "contacts_hero_badge_card", "title": "Владикавказ", "value": "Владикавказ"},
            {"card_type": "contacts_hero_badge_card", "title": "Ежедневная связь", "value": "Ежедневная связь"},
            {"card_type": "contacts_hero_badge_card", "title": "Частные поездки", "value": "Частные поездки"},
            {"card_type": "contacts_hero_badge_card", "title": "DMC & MICE", "value": "DMC & MICE"},
        ],
    },
    {
        "page_slug": "contacts", "section_type": "contacts_channels", "order": 1,
        "eyebrow": "Связаться с БЮРО",
        "title": "Начнем с задачи.",
        "subtitle": "Можно позвонить, написать или сразу оставить параметры поездки.",
        "cards": [
            {"card_type": "contact_channel_card", "icon": "☎", "label": "Телефон", "title": "+7 (928) 938-40-04", "link_label": "+7 (928) 938-40-04", "link_url": "tel:+79289384004"},
            {"card_type": "contact_channel_card", "icon": "✉", "label": "E-mail", "title": "info@bp15.ru", "link_label": "info@bp15.ru", "link_url": "mailto:info@bp15.ru"},
            {"card_type": "contact_channel_card", "icon": "◎", "label": "Сайт", "title": "bp15.ru", "link_label": "bp15.ru", "link_url": "https://bp15.ru"},
            {"card_type": "contact_channel_card", "icon": "⌖", "label": "Офис", "title": "г. Владикавказ, проспект Коста, 93, офис 202-1", "link_label": "", "link_url": ""},
        ],
    },
    {
        "page_slug": "contacts", "section_type": "contacts_form", "order": 2,
        "eyebrow": "Запрос программы",
        "title": "Расскажите о поездке",
        "cards": [],
    },
    {
        "page_slug": "contacts", "section_type": "contacts_office", "order": 3,
        "eyebrow": "Карта и офис",
        "title": "Наш офис во Владикавказе.",
        "image_path": "images/team-main.2ba26aa772.webp",
        "image_alt": "Команда БЮРО путешествий",
        "cards": [
            {
                "card_type": "contact_office_card", "eyebrow": "Владикавказ", "label": "Владикавказ",
                "title": "проспект Коста, 93",
                "note": "офис 202-1 · открыть на карте →",
                "link_url": "https://yandex.ru/maps/?text=%D0%92%D0%BB%D0%B0%D0%B4%D0%B8%D0%BA%D0%B0%D0%B2%D0%BA%D0%B0%D0%B7%2C%20%D0%BF%D1%80%D0%BE%D1%81%D0%BF%D0%B5%D0%BA%D1%82%20%D0%9A%D0%BE%D1%81%D1%82%D0%B0%2C%2093",
            },
        ],
    },
    {
        "page_slug": "contacts", "section_type": "contacts_steps", "order": 4,
        "eyebrow": "Как начать поездку",
        "title": "Пять шагов от запроса до встречи в Осетии.",
        "cards": [
            {"card_type": "contact_step_card", "value": "01", "title": "Оставьте заявку", "text": "Формат, даты, состав группы."},
            {"card_type": "contact_step_card", "value": "02", "title": "Уточним задачу", "text": "Соберем важные детали и приоритеты."},
            {"card_type": "contact_step_card", "value": "03", "title": "Подготовим предложение", "text": "Маршрут, сервис и бюджет."},
            {"card_type": "contact_step_card", "value": "04", "title": "Согласуем детали", "text": "Фиксируем программу и сценарий."},
            {"card_type": "contact_step_card", "value": "05", "title": "Организуем поездку", "text": "Встречаем, сопровождаем, отвечаем."},
        ],
    },

    # --- Политика обработки персональных данных ---------------------------
    {
        "page_slug": "privacy", "section_type": "privacy_policy", "order": 0,
        "eyebrow": PRIVACY_META["eyebrow"],
        "title": PRIVACY_META["title"],
        "subtitle": PRIVACY_META["subtitle"],
        "description": PRIVACY_META["description"],
        "cards": [
            {
                "card_type": "privacy_policy_card",
                "title": item["title"],
                "text": item.get("text", ""),
                "bullets": "\n".join(item.get("bullets", [])),
            }
            for item in PRIVACY_CARDS
        ],
    },
]


SECTION_FIELDS = (
    "title", "subtitle", "description", "eyebrow",
    "cta_label", "cta_url", "secondary_cta_label", "secondary_cta_url",
    "image_path", "image_alt", "background_image_path", "anchor",
)

CARD_TEXT_FIELDS = (
    "title", "subtitle", "text", "eyebrow",
    "image_path", "image_alt", "icon", "value", "label",
    "link_label", "link_url", "group_label", "duration", "category",
    "badge", "note", "bullets",
)

CARD_FIELDS = CARD_TEXT_FIELDS + ("price", "price_note", "tags", "map_x", "map_y", "config")


def section_defaults(data):
    section_type = get_section_type(data["section_type"])
    defaults = {field: data.get(field, "") for field in SECTION_FIELDS}
    defaults.update({
        "theme": data.get("theme") or (section_type.theme if section_type else "paper"),
        "layout": data.get("layout") or (section_type.layout if section_type else "grid"),
        "columns": data.get("columns", 0),
        "display_settings": data.get("display_settings") or {},
        "status": "published",
        "is_visible": True,
        "order": data.get("order", 0),
    })
    return defaults


def card_defaults(data):
    defaults = {field: data.get(field, "") for field in CARD_TEXT_FIELDS}
    defaults.update({
        "tags": data.get("tags") or [],
        "config": data.get("config") or {},
        "map_x": data.get("map_x"),
        "map_y": data.get("map_y"),
        "price": data.get("price"),
        "price_note": data.get("price_note", ""),
        "status": "published",
        "is_visible": True,
    })
    return defaults
