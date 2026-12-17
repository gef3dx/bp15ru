# Контент-панель bp15.ru (Dashboard)

Документ описывает модель контента **Page → Section → Card**, экраны и маршруты Dashboard, роли, превью и JSON API. Публичные шаблоны сайта (`templates/website/`) не изменялись: Dashboard и его превью используют те же CSS-классы и разметку, что и действующий сайт.

## 1. Запуск

```bash
python manage.py migrate
python manage.py seed_dashboard
python manage.py seed_dashboard --user admin   # заполнить created_by/updated_by
python manage.py seed_dashboard --reset        # пересоздать контент с нуля
python manage.py setup_roles                   # группы admin/editor/viewer (уже создаются миграцией 0002_roles)
python manage.py runserver
```

- Вход в Dashboard: `/login/` — собственная страница входа в стиле Dashboard (не Django admin). После входа открывается `/dashboard/`.
- На странице входа есть ссылка «Забыли пароль?» и полный сценарий восстановления: `/password-reset/` → письмо со ссылкой → `/reset/<uidb64>/<token>/` → `/reset/done/`.
- Выход: POST на `/logout/` (кнопка «Выйти» в боковой панели).
- Для отправки писем восстановления используется `EMAIL_BACKEND`, `EMAIL_HOST` и `DEFAULT_FROM_EMAIL`. Если `EMAIL_HOST` не задан, письма выводятся в консоль/лог сервера (удобно для локальной проверки). Для реальной отправки укажите SMTP-настройки в `.env`.
- Роли хранятся в группах Django `admin`, `editor`, `viewer` и назначаются пользователям в Dashboard (раздел «Пользователи») или в `/admin/`.
- Для production необходимы переменные окружения из `README_RU.md` (`DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` и т. д.).

### Наполнение из реального сайта

`python manage.py seed_dashboard` заполняет базу контентом, перенесённым из 7 публичных страниц bp15.ru:

| Сущность | Кол-во |
| --- | --- |
| Page | 8 (`/`, `/bureau/`, `/ossetia/`, `/dmc-mice/`, `/programs/`, `/exclusive/`, `/contacts/`, `/privacy/`) |
| Section всего | 41: 39 уникальных + 2 общие (`RouteMapSection`, `CtaSection`) |
| Card | 161 |
| PageSection | 9: `CtaSection` на всех 7 страницах + `RouteMapSection` на главной и «Об Осетии» |
| MenuItem | 6: БЮРО, Об Осетии, DMC и MICE, Программы, Эксклюзив, Контакты |

Команда идемпотентна: повторный запуск обновляет записи на месте, сохраняет `id`, подчищает лишние карточки в засеянных секциях и выставляет статус `published` / видимость `true`. Все тексты, изображения, ссылки, порядок и SEO-поля соответствуют реальным шаблонам сайта. Для общей CTA базовый контент — главная страница, а заголовок, подзаголовок, кнопка и изображение переопределяются для каждой страницы через `PageSection.overrides`.

## 2. Модель контента

### Иерархия

```
Page 1 ─── N Section        (уникальная секция, page_id заполнен)
Page N ─── M Section        (общая/повторяемая секция через PageSection)
Section 1 ─── N Card        (card.section_id, отдельная таблица)
```

### Page (категория)

- `id`, `title`, `slug`, `path`, `nav_label`, `description`
- SEO: `seo_title`, `seo_description`, `og_image` (MediaAsset) и `og_image_path` (static path)
- `status` (`draft` / `published`), `order`, `is_visible`
- служебные: `created_at`, `updated_at`, `created_by`, `updated_by`
- `Page.publish_errors()` проверяет название, путь, SEO title/description и наличие хотя бы одной секции/привязки.

### Section

- Уникальная секция обязательно принадлежит одной странице (`page_id`) и имеет тип из registry (`section_type`).
- Имена Django-моделей уникальных секций: `<Page>_<Section>` — `HomeHeroSection`, `BureauDynastySection`, `OssetiaHotelsSection`, `DmcPartnershipSection`, `ProgramsExamplesSection`, `ExclusiveQuoteSection`, `ContactsStepsSection`, `PrivacyPolicySection` и т. д. (всего 39).
- Общие (повторяемые) секции не принадлежат странице (`page_id = NULL`) и размещаются через `PageSection`: `RouteMapSection` и `CtaSection`.
- Поля контента: `eyebrow`, `title`, `subtitle`, `description`, `cta_label/url`, `secondary_cta_label/url`, `image`/`image_path`/`image_alt`, `background_image`/`background_image_path`, `theme`, `layout`, `columns`, `anchor`, `display_settings`, `status`, `order`, `is_visible` + служебные поля.
- `Section.clean()` не даёт создать уникальную секцию без страницы или с чужой страницей, запрещает дубликат типа на одной странице и запрещает общей секции иметь `page_id`.

### PageSection (размещение общей секции)

- Поля: `page_id`, `section_id`, `order`, `is_visible`, `status`, `overrides` + служебные поля.
- Ограничение `UniqueConstraint(page, section)` — одну общую секцию нельзя привязать к странице дважды.
- `order` уникальных секций и `order` привязок `PageSection` образуют единое пространство порядка страницы: Dashboard показывает одну ленту секций с drag-and-drop.
- `overrides` (JSON) переопределяет для конкретной страницы `title`, `subtitle`, `description`, `eyebrow`, `cta_label`, `cta_url`, `secondary_cta_label`, `secondary_cta_url`, `image_path`, `image_alt`, `anchor`. `Section.effective(placement)` возвращает итоговые значения.

### Card

- Карточки всегда хранятся отдельными строками таблицы `dashboard_card` со ссылкой `section_id` и не являются JSON-массивом внутри Section.
- Имена моделей карточек соответствуют секциям: `HomeHeroCard`, `HomeTrustCard`, `OssetiaHotelCard`, `ProgramExampleCard`, `ContactStepCard`, `PrivacyPolicyCard` и т. д. (36 типов).
- Поля: `card_type`, `title`, `subtitle`, `text`, `eyebrow`, `image`/`image_path`/`image_alt`, `icon`, `value`, `label`, `price`/`price_note`, `link_label`/`link_url`, `group_label`, `duration`, `category`, `badge`, `note`, `bullets`, `tags`, `map_x`/`map_y`, `config`, `status`, `order`, `is_visible` + служебные поля.
- `Card.clean()` проверяет, что тип карточки допустим для секции и ссылка начинается с `/`, `#`, `http://`, `https://`, `tel:` или `mailto:`.

### Registry и proxy-модели

Единый источник истины — `dashboard/content_schema.py`:

- 41 описание `SectionType` (код, имя модели, страница, repeatable, layout, theme, список типов карточек);
- 36 описаний `CardType` (код, имя модели, секция, описание);
- `preview_group` / `preview_template` определяют, какой шаблон превью использовать (`hero`, `editorial`, `grid`, `dual`, `route`, `timeline`, `list`, `quote`, `form`, `cta`);
- в `dashboard/models.py` из registry генерируются Django proxy-модели с требуемыми именами (`HomeHeroSection`, `HomeHeroCard`, …), менеджеры которых фильтруют по `section_type` / `card_type`. Хранение остаётся нормализованным: таблицы `dashboard_section`, `dashboard_card`, `dashboard_pagesection`, `dashboard_page`, `dashboard_mediaasset`.

### Валидация и публикация

- `Page.publish_errors()` — название, путь, SEO title/description, наличие секций.
- `Section.publish_errors()` — заголовок, привязка к странице (или наличие `PageSection` у общей), наличие карточек, если тип секции их предусматривает.
- `publish_page()` — атомарно публикует страницу, все её уникальные секции, видимые карточки и привязки `PageSection`. Скрытые карточки остаются в `draft`.
- `publish_section()` — публикует секцию и её видимые карточки, предварительно проверяя все карточки.
- `publish_placement()` — публикует привязку только для одной страницы; общая секция должна быть уже опубликована.
- `draft_placement()` / кнопки «В черновик» снимают публикацию с привязки/секции/карточки/страницы.
- `publish_card()` проверяет карточку и переводит её в `published`.

## 3. Экраны и HTML-маршруты Dashboard

Все HTML-экраны требуют роль `admin`, `editor` или `viewer` (иначе 403); для анонимных пользователей — редирект на `/admin/login/`. Мутирующие действия доступны только `admin`/`editor`.

| Экран | Маршрут | Назначение |
| --- | --- | --- |
| Страницы | `/dashboard/pages/` | Статистика, поиск/фильтр по статусу, список страниц, drag-and-drop порядка страниц, быстрые действия |
| Новая страница | `/dashboard/pages/new/` | Создание Page (контент, URL, SEO, статус, порядок, видимость) |
| Настройки страницы | `/dashboard/pages/<page_id>/edit/` | Редактирование Page и SEO |
| Редактор страницы | `/dashboard/pages/<page_id>/` | Иерархический редактор: слева секции страницы (уникальные и общие в одном порядке, drag-and-drop), справа карточки выбранной секции (drag-and-drop), кнопки publish/draft/скрыть/удалить/превью |
| Удаление страницы | `/dashboard/pages/<page_id>/delete/` | Подтверждение (admin) |
| Новая секция | `/dashboard/pages/<page_id>/sections/new/` | Выбор типа секции для страницы; для общей секции — привязка существующей или создание новой |
| Редактор секции | `/dashboard/sections/<section_id>/edit/` | Редактирование уникальной секции |
| Новая карточка | `/dashboard/sections/<section_id>/cards/new/` | Выбор допустимого типа карточки и создание |
| Редактор карточки | `/dashboard/cards/<card_id>/edit/` | Редактирование полей карточки, тегов, JSON-настроек |
| Общие секции | `/dashboard/shared-sections/` | Список repeatable-секций, число карточек и привязок, создание общей секции |
| Новая общая секция | `/dashboard/shared-sections/new/` | Создание `RouteMapSection` / `CtaSection` |
| Общая секция | `/dashboard/shared-sections/<section_id>/` | Контент общей секции, её карточки, список привязок `PageSection`, привязка к странице |
| Привязка PageSection | `/dashboard/page-sections/<placement_id>/edit/` | Порядок, видимость, статус привязки и переопределения текста/изображения для страницы |
| Медиатека | `/dashboard/media/` | Поиск, просмотр, загрузка файлов, alt/caption/папка; удаление (admin) для неиспользуемых |
| Превью страницы | `/dashboard/preview/pages/<page_id>/` | Полная страница на публичных CSS с toolbar, скрытыми/черновыми пометками |
| Превью секции | `/dashboard/sections/<section_id>/preview/` | Секция в публичном дизайне; для общей можно передать `?placement=<id>` |
| Превью карточки | `/dashboard/cards/<card_id>/preview/` | Карточка в публичном дизайне |
| Документация API | `/dashboard/api/docs/` | Справка по endpoint'ам и ролям |
| Меню сайта | `/dashboard/menu/` | Отдельная вкладка для ссылок главного меню: добавление, редактирование, скрытие, порядок перетаскиванием, удаление; изменения попадают в шапку, мобильное меню и футер «Разделы» |
| Заявки с сайта | `/dashboard/inquiries/` | Все заявки из форм на сайте: поиск, фильтр по статусу/форме, счётчики новых; видят admin и editor. Admin может удалить одну заявку или массово удалить выбранные (чекбоксы + «Удалить выбранные») |
| Карточка заявки | `/dashboard/inquiries/<id>/` | Контакты клиента, параметры поездки, комментарий, согласие, смена статуса и внутренние заметки; удаление — только admin. При включённых уведомлениях (`INQUIRY_EMAIL_ENABLED=true`) новая заявка также отправляется на `manager@bp15.ru` (адрес всегда добавляется к `INQUIRY_RECIPIENTS`) |
| Массовое удаление заявок | `POST /dashboard/inquiries/bulk-delete/` | Удаляет выбранные заявки по списку `ids`; только admin |
| Пользователи | `/dashboard/users/` | Список пользователей, роли, статус, поиск; добавление, изменение, смена пароля, удаление (только admin) |
| Новый пользователь | `/dashboard/users/new/` | Создание пользователя: логин, имя, e-mail, роль, активность, пароль |
| Редактирование пользователя | `/dashboard/users/<user_id>/edit/` | Изменение данных, роли и активности |
| Смена пароля пользователя | `/dashboard/users/<user_id>/password/` | Администратор задаёт новый пароль без старого |
| Удаление пользователя | `/dashboard/users/<user_id>/delete/` | Подтверждение удаления (нельзя удалить себя, последнего администратора или суперпользователя не-суперпользователем) |
| Смена своего пароля | `/dashboard/account/password/` | Доступно всем ролям: текущий пароль + новый пароль |
| Вход | `/login/` | Кастомная страница входа (логин или e-mail), ссылка «Забыли пароль?» |
| Восстановление пароля | `/password-reset/`, `/password-reset/done/`, `/reset/<uidb64>/<token>/`, `/reset/done/` | Запрос ссылки по e-mail и установка нового пароля |
| Django admin | `/admin/` | Расширенное управление моделями и пользователями/группами |

Действия (POST с CSRF): `pages/<id>/publish/`, `pages/<id>/draft/`, `sections/<id>/toggle/`, `sections/<id>/publish/`, `sections/<id>/draft/`, `sections/<id>/delete/`, `cards/<id>/toggle/`, `cards/<id>/publish/`, `cards/<id>/draft/`, `cards/<id>/delete/`, `page-sections/<id>/toggle/`, `page-sections/<id>/publish/`, `page-sections/<id>/draft/`, `page-sections/<id>/detach/`, `media/<id>/delete/`. Reorder-запросы из drag-and-drop отправляются на `pages/<id>/sections/reorder/` и `sections/<id>/cards/reorder/` (JSON).

### Удобство редактирования

- В боковом меню у ролей admin/editor есть пункт **«Заявки»** со счётчиком непрочитанных заявок. Заявки, отправленные через формы сайта, сразу появляются в списке; открытие карточки заявки помечает её прочитанной, и красный счётчик в боковом меню исчезает. Можно менять статус (Новая → В работе → Завершена/Спам) и вести внутренние заметки. Администратор может удалить заявку из карточки/списка или отметить несколько заявок чекбоксами и удалить их массово.
- Вкладка **«Меню сайта»** позволяет редактировать и добавлять ссылки навигации: название, URL, порядок, статус, видимость и открытие в новой вкладке. На сайте используются только опубликованные видимые пункты; они выводятся в шапке, мобильном меню и футере «Разделы».
- В редакторе страницы есть подсказка из трёх шагов: выбрать секцию → отредактировать карточки справа → сохранить/опубликовать.
- Кнопки и статусы подписаны по-русски: «Опубликовано», «Черновик», «Скрыта», «Опубликовать», «В черновик». Второстепенные действия (скрыть, опубликовать, удалить) собраны в меню «Ещё ▾», чтобы не загромождать список.
- У секций и карточек показываются миниатюры изображений или иконки, понятное название типа и краткое описание; позиции отображаются как «Позиция 1», «Позиция 2».
- Форма карточки показывает только поля, относящиеся к её типу (например, для показателя hero — число и подпись, для отеля — название, группа, изображение и теги). Скрытые технические поля сохраняют свои значения при редактировании.
- Для общих секций отдельно объясняется, что содержимое общее для всех страниц, а позиция, видимость и индивидуальные тексты/изображения настраиваются для каждой страницы в «Настройках на странице».
- Служебный адрес `/health` возвращает `200 {"ok": true, "status": "ok"}` для проверок доступности.

## 4. Роли

Роли определяются в `dashboard/permissions.py` по группам Django:

| Роль | Группа | Просмотр и превью | Создание / правка / порядок / публикация / загрузка медиа | Удаление |
| --- | --- | --- | --- | --- |
| Администратор | `admin` (или `is_superuser`) | Да | Да | Всё: Page, уникальные и общие Section, Card, PageSection, Media, заявки; управление пользователями |
| Редактор | `editor` (или `is_staff` без группы) | Да | Да | Уникальные Section, Card, PageSection; просмотр и обработка заявок; без Page, общих Section, Media, удаления заявок и пользователей |
| Наблюдатель | `viewer` | Да | Нет (403) | Нет (403) |

Все роли могут изменить **свой** пароль и выйти из Dashboard. Добавлять, редактировать и удалять пользователей, а также сбрасывать пароль другому пользователю может только `admin`. Нельзя удалить собственную учётную запись, последнего администратора или суперпользователя (если удаляющий не суперпользователь). 변경ения пароля пользователю не требуют ввода старого пароля.

Приоритет ролей: `is_superuser` → `admin`; группа `admin`; группа `editor`; группа `viewer`; `is_staff` без группы трактуется как `editor`. Пользователь без роли не допускается в Dashboard и API (403). Удаление защищено и на уровне HTML-представлений (`can_delete_object`), и в API.

## 5. Превью

- Шаблоны: `dashboard/templates/dashboard/preview_base.html`, `preview_page.html`, `preview_section.html`, `preview_card.html`, `previews/section.html`, `previews/card.html`, `previews/sections/*.html`.
- Подключаются публичные `static/css/styles.css` и `static/css/refinement.css`, шапка сайта и `website/includes/footer.html`; у `<body>` выставляется `data-page="<slug>"`.
- Каждый тип секции рендерится своим layout-шаблоном (`hero`, `editorial`, `grid`, `dual`, `route`, `timeline`, `list`, `quote`, `form`, `cta`) с реальной разметкой и классами сайта; карточки рендерятся общим `previews/card.html` по `card_type`.
- В превью принудительно видимы `.reveal` и все вкладки `.tab-panel`, чтобы контент был виден без публичного JS.
- Скрытые/черновые страницы, секции, привязки и карточки не выбрасываются из превью: выводятся предупреждающие баннеры и метки `скрыта` / `draft` / `скрыта · draft`, чтобы редактор видел проблемные места.
- Для общей секции в превью применяются `PageSection.overrides` выбранной страницы.
- Страница «Политика конфиденциальности» (`/privacy/`) редактируется в Dashboard как обычная страница `privacy`: заголовок, вводный текст, дата редакции и разделы политики (`PrivacyPolicySection` + карточки `PrivacyPolicyCard`). На сайте выводятся только опубликованные и видимые разделы; если они ещё не опубликованы, используется встроенный текст по умолчанию.
- Публичные страницы сайта (`/`, `/bureau/`, `/ossetia/`, `/dmc-mice/`, `/programs/`, `/exclusive/`, `/contacts/`) при наличии опубликованной страницы в Dashboard рендерятся из её секций и карточек: заголовок hero, тексты, кнопки, карточки, изображения и SEO берутся из базы. Скрытые и черновые секции/карточки на сайте не показываются. Если страница в Dashboard ещё не опубликована, используется статический шаблон как fallback.

## 6. Медиатека

- Модель `MediaAsset`: `title`, `file`, `kind` (`image`/`document`), `alt`, `caption`, `folder`, `width`, `height`, `size` + служебные поля.
- Разрешённые расширения: изображения JPG/JPEG/PNG/WEBP/GIF/AVIF/SVG и документы PDF/DOC/DOCX/XLS/XLSX/PPT/PPTX/TXT/CSV/ZIP.
- Ограничение размера: `MEDIA_MAX_UPLOAD_SIZE` (по умолчанию 8 МБ).
- Файлы сохраняются в `media/library/<slug-title>-<filename>`; имя очищается, обход каталога исключён.
- Удаление доступно только `admin`; файл, на который ссылаются Page/Section/Card, удалить нельзя (HTML-сообщение или API 409).
- Загрузка через HTML: `/dashboard/media/upload/`; через API: `POST /dashboard/api/media/` (`multipart/form-data`).

## 7. JSON API

Базовый префикс: `/dashboard/api/`. Аутентификация — Django-сессия; мутирующие запросы требуют CSRF-токен (для JS — заголовок `X-CSRFToken`). Ответы:

```json
{"ok": true, "data": ...}
{"ok": false, "error": "Сообщение", "errors": {"field": ["Ошибка"]}}
```

Коды: `200` — успех, `201` — создано, `400` — ошибка валидации/JSON, `401` — не авторизован, `403` — нет роли/прав, `404` — объект не найден, `409` — конфликт (дубликат секции на странице, используемый медиафайл).

### Page

| Метод и адрес | Назначение |
| --- | --- |
| `GET /dashboard/api/pages/` | Список страниц; фильтры `q`, `status` |
| `POST /dashboard/api/pages/` | Создать Page (`title`, `slug`, `path`, SEO, `status`, `order`, `is_visible`) |
| `GET /dashboard/api/pages/<id>/` | Получить Page |
| `PATCH /dashboard/api/pages/<id>/` | Обновить поля Page |
| `DELETE /dashboard/api/pages/<id>/` | Удалить Page (только `admin`) |
| `POST /dashboard/api/pages/reorder/` | Порядок страниц: `{"ids": [1, 2, ...]}` |
| `POST /dashboard/api/pages/<id>/publish/` | Опубликовать страницу и вложенные видимые элементы |
| `POST /dashboard/api/pages/<id>/draft/` | Перевести страницу в черновик |
| `GET /dashboard/api/pages/<id>/sections/` | Все секции страницы (уникальные + общие привязки) в порядке |
| `POST /dashboard/api/pages/<id>/sections/` | Создать секцию на странице или привязать общую (`section_id`) |
| `POST /dashboard/api/pages/<id>/sections/reorder/` | Порядок элементов: `{"items": [{"kind": "unique|shared", "id": ...}]}` |

Пример создания:

```bash
curl -X POST /dashboard/api/pages/ \
  -H "Content-Type: application/json" \
  -H "X-CSRFToken: <token>" \
  -d '{"title":"Новая страница","slug":"new-page","path":"/new-page/","seo_title":"SEO","seo_description":"Описание"}'
```

### Section

| Метод и адрес | Назначение |
| --- | --- |
| `GET /dashboard/api/sections/` | Список секций; фильтры `page`, `page_slug`, `section_type`, `status`, `repeatable`, `q`, `cards=1` |
| `POST /dashboard/api/sections/` | Создать Section; для уникальной обязателен `page_id`/`page_slug`; для общей — `title` и/или привязка `page_id` + `section_id` существующей общей секции |
| `GET /dashboard/api/sections/<id>/` | Секция с карточками |
| `PATCH /dashboard/api/sections/<id>/` | Обновить Section |
| `DELETE /dashboard/api/sections/<id>/` | Удалить Section (`editor` — только уникальную; `admin` — любую) |
| `POST /dashboard/api/sections/reorder/` | Порядок секций: `{"page_id": 1, "items": [...]}` или `{"page_id": 1, "ids": [...]}` для уникальных |
| `POST /dashboard/api/sections/<id>/publish/` | Опубликовать секцию и видимые карточки |
| `POST /dashboard/api/sections/<id>/draft/` | Секция в черновик |
| `GET /dashboard/api/sections/<id>/cards/` | Карточки секции |
| `POST /dashboard/api/sections/<id>/cards/` | Создать карточку (`card_type` + поля) |
| `POST /dashboard/api/sections/<id>/cards/reorder/` | Порядок карточек: `{"ids": [...]}` |

### Card

| Метод и адрес | Назначение |
| --- | --- |
| `GET /dashboard/api/cards/` | Список карточек; фильтры `section`, `card_type`, `status`, `q` |
| `POST /dashboard/api/cards/` | Создать Card (`section_id`, `card_type`, поля) |
| `GET /dashboard/api/cards/<id>/` | Получить Card |
| `PATCH /dashboard/api/cards/<id>/` | Обновить Card (можно менять `section_id`/`card_type` с проверкой совместимости) |
| `DELETE /dashboard/api/cards/<id>/` | Удалить Card |
| `POST /dashboard/api/cards/reorder/` | Порядок карточек секции: `{"section_id": 1, "ids": [...]}` |
| `POST /dashboard/api/cards/<id>/publish/` | Опубликовать карточку |
| `POST /dashboard/api/cards/<id>/draft/` | Карточка в черновик |

### PageSection

| Метод и адрес | Назначение |
| --- | --- |
| `GET /dashboard/api/page-sections/` | Список привязок; фильтр `page` |
| `POST /dashboard/api/page-sections/` | Привязать общую секцию: `page_id`, `section_id`, `order`, `is_visible`, `status`, `overrides` |
| `GET /dashboard/api/page-sections/<id>/` | Получить привязку |
| `PATCH /dashboard/api/page-sections/<id>/` | Изменить `order`, `is_visible`, `status`, `overrides` |
| `DELETE /dashboard/api/page-sections/<id>/` | Отвязать секцию от страницы (`editor`/`admin`) |
| `POST /dashboard/api/page-sections/reorder/` | Порядок элементов страницы: `{"page_id": 1, "items": [...]}` |
| `POST /dashboard/api/page-sections/<id>/publish/` | Опубликовать привязку (общая секция должна быть `published`) |
| `POST /dashboard/api/page-sections/<id>/draft/` | Привязка в черновик |

### Media

| Метод и адрес | Назначение |
| --- | --- |
| `GET /dashboard/api/media/` | Список файлов; фильтр `q` (title/alt/folder) |
| `POST /dashboard/api/media/` | Загрузка (`multipart/form-data`): `title`, `file`, `kind`, `alt`, `caption`, `folder` |
| `DELETE /dashboard/api/media/<id>/` | Удалить неиспользуемый файл (только `admin`; при ссылках — 409) |

## 8. Тесты

Тесты Dashboard находятся в `dashboard/tests.py` (71 тест), плюс 36 тестов публичного сайта (всего 107):

```bash
python manage.py test dashboard --settings=config.test_settings
```

Покрытие: ограничения иерархии и proxy-модели, роли и RBAC, сервисы порядка/публикации/видимости, CRUD + publish/reorder для всех уровней JSON API, медиатека (валидация, безопасность путей, права, ссылки), идемпотентность seed, рендер всех страниц/секций/карточек в превью, пометки скрытых/черновых элементов, HTML-экраны Dashboard, умные формы карточек, кастомный вход/выход, восстановление пароля по e-mail, управление пользователями и смена паролей, `/health`.

> Примечание: публичные тесты сайта (`website/tests/test_site.py`) сверяют тексты со снапшотом `docs/original_page_texts.json`. В коммитах `off  modal` и `off contact` модальное окно и форма на `/contacts/` были отключены в публичных шаблонах, поэтому эти 7 публичных тестов падают независимо от Dashboard; шаблоны `templates/website/` в рамках этой задачи не изменялись.
