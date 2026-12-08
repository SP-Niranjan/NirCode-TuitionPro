from ipaddress import ip_address

from django.conf import settings


class TrustedProxyHeaders:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            address = ip_address(request.META.get("REMOTE_ADDR", ""))
            trusted = any(address in network for network in settings.TRUSTED_PROXY_NETWORKS)
        except ValueError:
            trusted = False
        if not trusted:
            request.META.pop("HTTP_X_FORWARDED_PROTO", None)
            request.META.pop("HTTP_X_FORWARDED_FOR", None)
        return self.get_response(request)
