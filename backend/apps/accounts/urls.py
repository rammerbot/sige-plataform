from django.urls import path
from apps.accounts.views import LoginView, LoginExplicitView, RefreshView, MeView

urlpatterns = [
    path("auth/login/", LoginExplicitView.as_view(), name="auth-login"),
    path("auth/token/", LoginView.as_view(), name="auth-token"),
    path("auth/refresh/", RefreshView.as_view(), name="auth-refresh"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
]
