
from rest_framework.throttling import SimpleRateThrottle


class AccountThrottle(SimpleRateThrottle):

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


class RegisterThrottle(AccountThrottle):
    scope = "account_register"
    rate = "5/hour"


class VerifyEmailThrottle(AccountThrottle):
    scope = "account_verify"
    rate = "20/hour"


class ResendVerificationThrottle(AccountThrottle):
    scope = "account_resend"
    rate = "5/hour"


class LoginThrottle(AccountThrottle):
    scope = "account_login"
    rate = "15/minute"


class PasswordResetRequestThrottle(AccountThrottle):
    scope = "account_password_reset_request"
    rate = "5/hour"


class PasswordResetConfirmThrottle(AccountThrottle):
    scope = "account_password_reset_confirm"
    rate = "10/hour"