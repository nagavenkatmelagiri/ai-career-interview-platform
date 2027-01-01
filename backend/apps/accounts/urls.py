from django.urls import path

from apps.accounts.views import (
    AccountDeleteView, EmailConfirmView, EmailResendView, LoginView, LogoutView, PasswordChangeView,
    PasswordForgotView, PasswordResetView, ProfileView, RefreshView, RegisterView)

urlpatterns = [
    path("register", RegisterView.as_view(), name="register"),
    path("token", LoginView.as_view(), name="login"),
    path("token/refresh", RefreshView.as_view(), name="token-refresh"),
    path("logout", LogoutView.as_view(), name="logout"),
    path("me", ProfileView.as_view(), name="profile"),
    path("me/delete", AccountDeleteView.as_view(), name="account-delete"),
    path("password", PasswordChangeView.as_view(), name="password-change"),
    path("password/forgot", PasswordForgotView.as_view(), name="password-forgot"),
    path("password/reset", PasswordResetView.as_view(), name="password-reset"),
    path("email/confirm", EmailConfirmView.as_view(), name="email-confirm"),
    path("email/resend", EmailResendView.as_view(), name="email-resend"),
]
