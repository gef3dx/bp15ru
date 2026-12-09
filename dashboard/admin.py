from django.contrib import admin

from .models import (
    FooterLink,
    Hotel,
    NavigationItem,
    Page,
    RouteNode,
    Section,
    SiteSettings,
    SocialLink,
    TimelineStep,
    TripFormat,
    FeatureItem,
)


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    fields = (
        "site_title",
        "tagline",
        "meta_description",
        "theme_color",
        "logo",
        "favicon",
        "phone",
        "email",
        "address",
        "office_room",
        "yandex_maps_url",
        "copyright_text",
        "region_text",
        "is_maintenance",
    )
    list_display = ("site_title", "phone", "email", "updated_at")
    readonly_fields = ("updated_at",)

    def has_add_permission(self, request):
        # Синглтон: нельзя создать вторую строку.
        return not self.model.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(NavigationItem)
class NavigationItemAdmin(admin.ModelAdmin):
    list_display = ("label", "url", "order", "is_active", "opens_new_tab")
    list_editable = ("order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("label", "url")


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = ("slug", "title", "is_active", "updated_at")
    list_editable = ("is_active",)
    list_filter = ("is_active",)
    search_fields = ("slug", "title", "meta_title")
    fieldsets = (
        (None, {"fields": ("slug", "title", "is_active")}),
        ("SEO", {"fields": ("meta_title", "meta_description"), "classes": ("collapse",)}),
        (
            "Герой",
            {
                "fields": (
                    "hero_image",
                    "hero_eyebrow",
                    "hero_heading",
                    "hero_lead",
                    "hero_cta_label",
                    "hero_cta_url",
                )
            },
        ),
    )


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ("page", "kind", "heading", "order", "is_active")
    list_editable = ("order", "is_active")
    list_filter = ("page", "kind", "is_active")
    search_fields = ("heading", "lead")


@admin.register(FeatureItem)
class FeatureItemAdmin(admin.ModelAdmin):
    list_display = ("section", "heading", "order")
    list_editable = ("order",)
    list_filter = ("section",)
    search_fields = ("heading", "text")
    autocomplete_fields = ("section",)


@admin.register(Hotel)
class HotelAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "section", "order")
    list_editable = ("order",)
    list_filter = ("category", "section")
    search_fields = ("name", "chips")


@admin.register(RouteNode)
class RouteNodeAdmin(admin.ModelAdmin):
    list_display = ("title", "route_key", "x", "y", "is_active", "order")
    list_editable = ("x", "y", "is_active", "order")
    list_filter = ("is_active", "section")
    search_fields = ("title", "route_key")


@admin.register(TripFormat)
class TripFormatAdmin(admin.ModelAdmin):
    list_display = ("name", "order", "is_active")
    list_editable = ("order", "is_active")
    search_fields = ("name",)


@admin.register(TimelineStep)
class TimelineStepAdmin(admin.ModelAdmin):
    list_display = ("number", "title", "section", "order")
    list_editable = ("order",)
    list_filter = ("section",)
    search_fields = ("title", "description")


@admin.register(FooterLink)
class FooterLinkAdmin(admin.ModelAdmin):
    list_display = ("label", "url", "group", "order", "opens_new_tab")
    list_editable = ("order",)
    list_filter = ("group",)
    search_fields = ("label", "url")


@admin.register(SocialLink)
class SocialLinkAdmin(admin.ModelAdmin):
    list_display = ("platform", "url", "order")
    list_editable = ("order",)
    search_fields = ("platform", "url")
