from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path, reverse_lazy

from dashboard import views as dashboard_views
from dashboard.forms import (
    DashboardPasswordResetForm,
    DashboardSetPasswordForm,
)

urlpatterns = [
    path("login/", dashboard_views.login_view, name="login"),
    path("logout/", dashboard_views.logout_view, name="logout"),
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="dashboard/auth/password_reset_form.html",
            email_template_name="dashboard/auth/password_reset_email.txt",
            html_email_template_name="dashboard/auth/password_reset_email.html",
            subject_template_name="dashboard/auth/password_reset_subject.txt",
            form_class=DashboardPasswordResetForm,
            success_url=reverse_lazy("password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="dashboard/auth/password_reset_done.html",
        ),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="dashboard/auth/password_reset_confirm.html",
            form_class=DashboardSetPasswordForm,
            success_url=reverse_lazy("password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="dashboard/auth/password_reset_complete.html",
        ),
        name="password_reset_complete",
    ),
    path("admin/", admin.site.urls),
    path("dashboard/", include("dashboard.urls")),
    path("", include("website.urls")),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
handler400 = "website.views.bad_request"
handler403 = "website.views.permission_denied"
handler404 = "website.views.not_found"
handler500 = "website.views.server_error"
