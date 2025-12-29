from threading import local

_local = local()

def set_request(request):
    _local.request = request

def get_request():
    return getattr(_local, "request", None)


class RequestIPLogFilter:
    def filter(self, record):
        request = get_request()
        if request:
            record.ip = request.META.get("REMOTE_ADDR") or request.META.get("HTTP_X_FORWARDED_FOR", "")
        else:
            record.ip = "-"
        return True
