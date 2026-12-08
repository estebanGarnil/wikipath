
from ipaddress import ip_address

from django.conf import settings
from django.utils.crypto import salted_hmac

from rest_framework.throttling import SimpleRateThrottle


def get_client_ip(request):
    if getattr(settings, "TRUST_PROXY_CLIENT_IP", False):
        value = request.META.get(
            "HTTP_X_FORWARDED_FOR", ""
        ).strip()
    else:
        value = request.META.get(
            "REMOTE_ADDR", ""
        ).strip()

    try:
        return str(ip_address(value))
    except ValueError:
        return "unknown"


class AccountThrottle(SimpleRateThrottle):

    def get_cache_key(self, request, view):
        client_ip = get_client_ip(request)

        digest = salted_hmac(
            "wikipath.accounts.network-throttle",
            client_ip,
            algorithm="sha256",
        ).hexdigest()

        return self.cache_format % {
            "scope": self.scope,
            "ident": digest,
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
