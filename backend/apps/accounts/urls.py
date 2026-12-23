from django.urls import path

from apps.accounts.views import LoginView, PasswordChangeView, ProfileView, RefreshView, RegisterView

urlpatterns = [
    path("register", RegisterView.as_view(), name="register"),
    path("token", LoginView.as_view(), name="login"),
    path("token/refresh", RefreshView.as_view(), name="token-refresh"),
    path("me", ProfileView.as_view(), name="profile"),
    path("password", PasswordChangeView.as_view(), name="password-change"),
]
