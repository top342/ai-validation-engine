from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from accounts.views import dashboard

urlpatterns = [
    path("admin/", admin.site.urls),

    # Browser-facing (server-rendered) pages
    path("", dashboard, name="dashboard"),
    path("login/", auth_views.LoginView.as_view(template_name="accounts/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    # API
    path("api/auth/", include("accounts.urls")),
    path("api/", include("smes.urls")),
]
