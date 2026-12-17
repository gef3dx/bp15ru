from django.contrib import admin
from django.db.models import Count

from .models import Card, MediaAsset, MenuItem, Page, PageSection, Section

admin.site.site_header = "БЮРО путешествий — контент и заявки"
admin.site.site_title = "БЮРО путешествий"
admin.site.index_title = "Управление контентом и заявками"


class CardInline(admin.TabularInline):
    model = Card
    extra = 0
    fields = ("order", "card_type", "title", "status", "is_visible")
    ordering = ("order", "id")
    show_change_link = True


class PageSectionInline(admin.TabularInline):
    model = PageSection
    fk_name = "page"
    extra = 0
    fields = ("order", "section", "status", "is_visible")
    ordering = ("order", "id")
    autocomplete_fields = ("section",)
    show_change_link = True


class UniqueSectionInline(admin.TabularInline):
    model = Section
    fk_name = "page"
    extra = 0
    fields = ("order", "section_type", "title", "status", "is_visible")
    ordering = ("order", "id")
    show_change_link = True


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "path", "status", "order", "is_visible", "sections_count", "updated_at")
    list_filter = ("status", "is_visible")
    search_fields = ("title", "slug", "path", "seo_title", "seo_description")
    list_editable = ("order", "is_visible")
    ordering = ("order", "id")
    inlines = (UniqueSectionInline, PageSectionInline)
    readonly_fields = ("created_at", "updated_at", "created_by", "updated_by")
    fieldsets = (
        ("Страница", {"fields": ("title", "slug", "path", "nav_label", "description")}),
        ("SEO", {"fields": ("seo_title", "seo_description", "og_image", "og_image_path")}),
        ("Публикация", {"fields": ("status", "order", "is_visible")}),
        ("Служебные поля", {"fields": ("created_at", "updated_at", "created_by", "updated_by")}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _sections_count=Count("sections", distinct=True),
        )

    @admin.display(description="Секций")
    def sections_count(self, obj):
        return obj._sections_count

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ("id", "model_name", "title", "page", "status", "order", "is_visible", "is_repeatable", "cards_count")
    list_filter = ("section_type", "is_repeatable", "status", "is_visible", "theme")
    search_fields = ("title", "subtitle", "description", "eyebrow")
    list_editable = ("order", "is_visible")
    ordering = ("order", "id")
    inlines = (CardInline,)
    autocomplete_fields = ("page", "image", "background_image")
    readonly_fields = ("created_at", "updated_at", "created_by", "updated_by")
    fieldsets = (
        ("Основное", {"fields": ("section_type", "page", "title", "subtitle", "description", "eyebrow")}),
        ("CTA", {"fields": ("cta_label", "cta_url", "secondary_cta_label", "secondary_cta_url")}),
        ("Медиа", {"fields": ("image", "image_path", "image_alt", "background_image", "background_image_path")}),
        ("Отображение", {"fields": ("theme", "layout", "columns", "anchor", "display_settings")}),
        ("Публикация", {"fields": ("status", "order", "is_visible")}),
        ("Служебные поля", {"fields": ("created_at", "updated_at", "created_by", "updated_by")}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_cards_count=Count("cards", distinct=True))

    @admin.display(description="Карточек")
    def cards_count(self, obj):
        return obj._cards_count

    @admin.display(description="Модель")
    def model_name(self, obj):
        return obj.model_name

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(PageSection)
class PageSectionAdmin(admin.ModelAdmin):
    list_display = ("id", "page", "section", "order", "status", "is_visible")
    list_filter = ("status", "is_visible", "page")
    search_fields = ("page__title", "section__title")
    autocomplete_fields = ("page", "section")
    readonly_fields = ("created_at", "updated_at", "created_by", "updated_by")

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Card)
class CardAdmin(admin.ModelAdmin):
    list_display = ("id", "model_name", "title", "section", "status", "order", "is_visible")
    list_filter = ("card_type", "status", "is_visible")
    search_fields = ("title", "subtitle", "text", "category", "group_label")
    list_editable = ("order", "is_visible")
    ordering = ("order", "id")
    autocomplete_fields = ("section", "image")
    readonly_fields = ("created_at", "updated_at", "created_by", "updated_by")
    fieldsets = (
        ("Основное", {"fields": ("card_type", "section", "title", "subtitle", "text", "eyebrow")}),
        ("Медиа", {"fields": ("image", "image_path", "image_alt", "icon")}),
        ("Числа и цена", {"fields": ("value", "label", "price", "price_note")}),
        ("Ссылка", {"fields": ("link_label", "link_url")}),
        ("Категории", {"fields": ("group_label", "duration", "category", "badge", "note", "bullets", "tags")}),
        ("Схема маршрута", {"fields": ("map_x", "map_y")}),
        ("Дополнительно", {"fields": ("config",)}),
        ("Публикация", {"fields": ("status", "order", "is_visible")}),
        ("Служебные поля", {"fields": ("created_at", "updated_at", "created_by", "updated_by")}),
    )

    @admin.display(description="Модель")
    def model_name(self, obj):
        return obj.model_name

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = ("id", "label", "url", "order", "is_visible", "open_in_new_tab", "status", "updated_at")
    list_filter = ("status", "is_visible", "open_in_new_tab")
    search_fields = ("label", "url")
    list_editable = ("order", "is_visible")
    ordering = ("order", "id")
    readonly_fields = ("created_at", "updated_at", "created_by", "updated_by")

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(MediaAsset)
class MediaAssetAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "kind", "folder", "size", "created_at")
    list_filter = ("kind", "folder")
    search_fields = ("title", "alt", "caption", "folder")
    readonly_fields = ("size", "created_at", "updated_at", "created_by", "updated_by")

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
