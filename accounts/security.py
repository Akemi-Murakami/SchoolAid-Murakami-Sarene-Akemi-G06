import logging
from datetime import timedelta

from django.db.models import F
from django.shortcuts import render
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.utils.crypto import salted_hmac
from django.utils.deprecation import MiddlewareMixin


class PrivateLogFilter(logging.Filter):
    def filter(self, record):
        record.msg = "%s HTTP %s"
        record.args = (record.name, getattr(record, "status_code", "error"))
        record.exc_info = record.exc_text = record.stack_info = None
        return True


def csrf_failure(request, reason=""):
    return render(request, "403.html", status=403)


def reserve_attempt(identifier, limit):
    from .models import LoginWindow

    now = timezone.now()
    digest = salted_hmac("schoolaid.login", identifier, algorithm="sha256").hexdigest()
    LoginWindow.objects.filter(pk=digest, expires_at__lte=now).delete()
    window, created = LoginWindow.objects.get_or_create(
        pk=digest, defaults={"expires_at": now + timedelta(minutes=10)}
    )
    if created:
        LoginWindow.objects.filter(expires_at__lte=now).delete()
    if LoginWindow.objects.filter(pk=window.pk, attempts__lt=limit).update(attempts=F("attempts") + 1):
        return digest
    return None


class PrivatePagesMiddleware(MiddlewareMixin):
    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.method != "POST" or request.resolver_match.view_name not in ("login", "admin:login"):
            return None
                                                                                           
        email = request.POST.get("username", "").strip().lower()
        request.login_windows = []
        for key, limit in (("peer:" + request.META.get("REMOTE_ADDR", ""), 100), ("account:" + email, 8)):
            digest = reserve_attempt(key, limit)
            if not digest:
                response = render(request, "429.html", status=429)
                response["Retry-After"] = "600"
                return response
            request.login_windows.append(digest)
        return None

    def process_response(self, request, response):
        if response.status_code == 302 and getattr(request, "login_windows", None) and request.user.is_authenticated:
            from .models import LoginWindow

            LoginWindow.objects.filter(pk__in=request.login_windows, attempts__gt=0).update(attempts=F("attempts") - 1)
                                                                            
        match = getattr(request, "resolver_match", None)
        if (match and match.url_name != "updates" and request.headers.get("X-SchoolAid-Poll") != "1"
                and request.user.is_authenticated):
            request.session.modified = True
        add_never_cache_headers(response)
        return response
