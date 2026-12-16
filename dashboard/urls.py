from django.urls import path

from . import api, views

app_name = "dashboard"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("pages/", views.page_list, name="page_list"),
    path("pages/new/", views.page_create, name="page_create"),
    path("pages/<int:page_id>/", views.page_editor, name="page_editor"),
    path("pages/<int:page_id>/edit/", views.page_edit, name="page_edit"),
    path("pages/<int:page_id>/delete/", views.page_delete, name="page_delete"),
    path("pages/<int:page_id>/publish/", views.page_publish, name="page_publish"),
    path("pages/<int:page_id>/draft/", views.page_draft, name="page_draft"),
    path("pages/<int:page_id>/sections/new/", views.section_create, name="section_create"),
    path("pages/<int:page_id>/sections/reorder/", views.section_reorder, name="section_reorder"),

    path("sections/<int:section_id>/edit/", views.section_edit, name="section_edit"),
    path("sections/<int:section_id>/delete/", views.section_delete, name="section_delete"),
    path("sections/<int:section_id>/toggle/", views.section_toggle, name="section_toggle"),
    path("sections/<int:section_id>/publish/", views.section_publish, name="section_publish"),
    path("sections/<int:section_id>/draft/", views.section_draft, name="section_draft"),
    path("sections/<int:section_id>/cards/new/", views.card_create, name="card_create"),
    path("sections/<int:section_id>/cards/reorder/", views.card_reorder, name="card_reorder"),
    path("sections/<int:section_id>/preview/", views.section_preview, name="section_preview"),

    path("cards/<int:card_id>/edit/", views.card_edit, name="card_edit"),
    path("cards/<int:card_id>/delete/", views.card_delete, name="card_delete"),
    path("cards/<int:card_id>/toggle/", views.card_toggle, name="card_toggle"),
    path("cards/<int:card_id>/publish/", views.card_publish, name="card_publish"),
    path("cards/<int:card_id>/draft/", views.card_draft, name="card_draft"),
    path("cards/<int:card_id>/preview/", views.card_preview, name="card_preview"),

    path("shared-sections/", views.shared_sections, name="shared_sections"),
    path("shared-sections/new/", views.shared_section_create, name="shared_section_create"),
    path("shared-sections/<int:section_id>/", views.shared_section_detail, name="shared_section_detail"),
    path("shared-sections/<int:section_id>/attach/", views.shared_section_attach, name="shared_section_attach"),
    path("page-sections/<int:placement_id>/edit/", views.placement_edit, name="placement_edit"),
    path("page-sections/<int:placement_id>/detach/", views.page_section_detach, name="page_section_detach"),
    path("page-sections/<int:placement_id>/toggle/", views.page_section_toggle, name="page_section_toggle"),
    path("page-sections/<int:placement_id>/publish/", views.placement_publish, name="placement_publish"),
    path("page-sections/<int:placement_id>/draft/", views.placement_draft, name="placement_draft"),

    path("media/", views.media_library, name="media_library"),
    path("media/upload/", views.media_upload, name="media_upload"),
    path("media/<int:asset_id>/delete/", views.media_delete, name="media_delete"),

    path("preview/pages/<int:page_id>/", views.preview_page, name="preview_page"),
    path("api/docs/", views.api_docs, name="api_docs"),

    # JSON API
    path("api/pages/", api.pages, name="api_pages"),
    path("api/pages/reorder/", api.pages_reorder_api, name="api_pages_reorder"),
    path("api/pages/<int:page_id>/", api.page_detail, name="api_page_detail"),
    path("api/pages/<int:page_id>/publish/", api.page_publish_api, name="api_page_publish"),
    path("api/pages/<int:page_id>/draft/", api.page_draft_api, name="api_page_draft"),
    path("api/pages/<int:page_id>/sections/", api.page_sections_api, name="api_page_sections"),
    path("api/pages/<int:page_id>/sections/reorder/", api.page_sections_reorder_api, name="api_page_sections_reorder"),
    path("api/sections/", api.sections_collection, name="api_sections"),
    path("api/sections/reorder/", api.sections_reorder_api, name="api_sections_reorder"),
    path("api/sections/<int:section_id>/", api.section_detail, name="api_section_detail"),
    path("api/sections/<int:section_id>/publish/", api.section_publish_api, name="api_section_publish"),
    path("api/sections/<int:section_id>/draft/", api.section_draft_api, name="api_section_draft"),
    path("api/sections/<int:section_id>/cards/", api.section_cards_api, name="api_section_cards"),
    path("api/sections/<int:section_id>/cards/reorder/", api.section_cards_reorder_api, name="api_section_cards_reorder"),
    path("api/cards/", api.cards_collection, name="api_cards"),
    path("api/cards/reorder/", api.cards_reorder_api, name="api_cards_reorder"),
    path("api/cards/<int:card_id>/", api.card_detail, name="api_card_detail"),
    path("api/cards/<int:card_id>/publish/", api.card_publish_api, name="api_card_publish"),
    path("api/cards/<int:card_id>/draft/", api.card_draft_api, name="api_card_draft"),
    path("api/page-sections/", api.page_sections_collection, name="api_page_sections"),
    path("api/page-sections/reorder/", api.page_sections_reorder_collection, name="api_page_sections_reorder"),
    path("api/page-sections/<int:placement_id>/", api.page_section_detail, name="api_page_section_detail"),
    path("api/page-sections/<int:placement_id>/publish/", api.page_section_publish_api, name="api_page_section_publish"),
    path("api/page-sections/<int:placement_id>/draft/", api.page_section_draft_api, name="api_page_section_draft"),
    path("api/media/", api.media_collection, name="api_media"),
    path("api/media/<int:asset_id>/", api.media_detail, name="api_media_detail"),
]
