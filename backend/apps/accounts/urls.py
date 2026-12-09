
from django.urls import path

from .password_reset import (
    PasswordResetRequestView,
    PasswordResetConfirmView,
)

from .password_security import (
    ChangePasswordView,
    RevokeOtherSessionsView,
)

from .settings_views import (
    AccountSettingsView,
    ChangeUsernameView,
    ChangeEmailView,
    ConfirmEmailChangeView,
)

from .personal_data_views import (
    PersonalDataExportView,
    DeleteAccountView,
)

from .views import (
    CsrfView,
    LoginView,
    LogoutView,
    MeView,
    RegisterView,
    VerifyEmailView,
    ResendVerificationView,
)


app_name = "accounts"


urlpatterns = [
    path("csrf/", CsrfView.as_view(), name="csrf"),
    path("me/", MeView.as_view(), name="me"),
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),

    path(
        "verify-email/",
        VerifyEmailView.as_view(),
        name="verify-email",
    ),

    path(
        "resend-verification/",
        ResendVerificationView.as_view(),
        name="resend-verification",
    ),

    path(
        "password-reset/",
        PasswordResetRequestView.as_view(),
        name="password-reset",
    ),

    path(
        "password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),

    path(
        "settings/",
        AccountSettingsView.as_view(),
        name="settings",
    ),

    path(
        "settings/username/",
        ChangeUsernameView.as_view(),
        name="change-username",
    ),

    path(
        "settings/email/",
        ChangeEmailView.as_view(),
        name="change-email",
    ),

    path(
        "settings/email/confirm/",
        ConfirmEmailChangeView.as_view(),
        name="confirm-email-change",
    ),

    path(
        "settings/password/",
        ChangePasswordView.as_view(),
        name="change-password",
    ),

    path(
        "settings/sessions/revoke/",
        RevokeOtherSessionsView.as_view(),
        name="revoke-other-sessions",
    ),

    path(
        "settings/data/export/",
        PersonalDataExportView.as_view(),
        name="export-personal-data",
    ),

    path(
        "settings/delete/",
        DeleteAccountView.as_view(),
        name="delete-account",
    ),
]
