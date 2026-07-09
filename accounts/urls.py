from django.urls import path
from rest_framework.authtoken.views import obtain_auth_token

from .views import RegisterView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="api_register"),
    path("login/", obtain_auth_token, name="api_login"),  # POST {username, password} -> {token}
]
