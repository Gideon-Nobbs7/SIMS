import os

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'SchoolManagementSystem.settings')

django.setup()

from channels.auth import AuthMiddlewareStack
from channels.middleware import BaseMiddleware
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from django.conf import settings
from django.core.asgi import get_asgi_application

django_asgi_app = get_asgi_application()


from transportation.middleware import JWTAuthMiddleware
from transportation.routing import websocket_urlpatterns


class CustomOriginValidator(BaseMiddleware):
    """
    Allows null origins (CLI tools) to connect to the websocket using wss
    """
    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            headers = dict(scope.get("headers", []))
            origin = headers.get(b"origin", b"").decode("utf-8")

            if not origin:
                return await super().__call__(scope, receive, send)

            if origin.startswith("http://") or origin.startswith("https://"):
                host = origin.split("://")[1].split(":")[0].split("/")[0]    

                if host in settings.ALLOWED_HOSTS:
                    return await super().__call__(scope, receive, send)
            
            await send({
                "type": "websocket.close",
                "code": 403,
            })
            return
        return await super().__call__(scope, receive, send)

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": CustomOriginValidator(
        JWTAuthMiddleware(
            URLRouter(websocket_urlpatterns)
        )
   )
})
