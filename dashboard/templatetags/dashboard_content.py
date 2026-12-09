from django import template
from django.utils.safestring import mark_safe

from ..models import Page, Section, Hotel

register = template.Library()


@register.simple_tag
def get_page(slug):
    """Возвращает страницу по ярлыку (slug) или None, если не найдена."""
    try:
        return Page.objects.get(slug=slug, is_active=True)
    except Page.DoesNotExist:
        return None


@register.simple_tag
def get_sections(page):
    """Возвращает активные блоки контента страницы, отсортированные по порядку."""
    if page is None:
        return Section.objects.none()
    return page.sections.filter(is_active=True).order_by("order", "pk")


@register.simple_tag
def site_logo_url():
    """URL логотипа сайта с fallback на статику."""
    from django.conf import settings
    from django.templatetags.static import static

    site_settings = None
    try:
        from ..models import SiteSettings

        site_settings = SiteSettings.get_solo()
    except Exception:
        pass

    if site_settings and site_settings.logo:
        return site_settings.logo.url
    return static("images/logo-color.png")


@register.simple_tag
def site_favicon_url():
    """URL favicon с fallback на статику."""
    from django.templatetags.static import static

    try:
        from ..models import SiteSettings

        site_settings = SiteSettings.get_solo()
    except Exception:
        return static("images/mark.png")

    if site_settings and site_settings.favicon:
        return site_settings.favicon.url
    return static("images/mark.png")


@register.simple_tag
def get_hotels_by_category(section):
    """Возвращает словарь отелей, сгруппированных по категориям для секции hotels."""
    if section is None or section.kind != "hotels":
        return {"city": [], "mountain": []}
    hotels = section.hotels.all().order_by("category", "order", "pk")
    result = {"city": [], "mountain": []}
    for h in hotels:
        if h.category in result:
            result[h.category].append(h)
    return result


@register.simple_tag
def get_section_by_kind(page, kind):
    """Возвращает секцию страницы по типу (kind)."""
    if page is None:
        return None
    try:
        return page.sections.get(kind=kind, is_active=True)
    except Section.DoesNotExist:
        return None
    except Section.MultipleObjectsReturned:
        return page.sections.filter(kind=kind, is_active=True).first()
