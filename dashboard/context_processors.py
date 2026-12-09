from .models import NavigationItem, SiteSettings, TripFormat, Page

# Mapping of URL paths to page slugs
PATH_TO_SLUG = {
    "/": "home",
    "/bureau/": "bureau",
    "/ossetia/": "ossetia",
    "/dmc-mice/": "dmc-mice",
    "/programs/": "programs",
    "/exclusive/": "exclusive",
    "/contacts/": "contacts",
}


def site_context(request):
    """Добавляет глобальные настройки, навигацию, текущую страницу и форматы поездок в контекст."""

    settings = SiteSettings.get_solo()
    navigation = NavigationItem.objects.filter(is_active=True).order_by("order", "pk")
    trip_formats = TripFormat.objects.filter(is_active=True).order_by("order", "pk")

    # Определяем текущую страницу по пути запроса
    slug = PATH_TO_SLUG.get(request.path)
    current_page = None
    if slug:
        try:
            current_page = Page.objects.get(slug=slug, is_active=True)
        except Page.DoesNotExist:
            pass

    return {
        "site_settings": settings,
        "navigation": navigation,
        "trip_formats": trip_formats,
        "current_page": current_page,
    }
