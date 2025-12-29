# middleware.py
import urllib.parse

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser

from rbac.utils import get_user_from_token


@database_sync_to_async
def get_user_from_token_safe(token):
    if not token:
        return AnonymousUser()
    try:
        return get_user_from_token(token)
    except Exception as e:
        return AnonymousUser()

class JWTAuthMiddleware(BaseMiddleware):
    def __init__(self, inner):
        super().__init__(inner)

    async def __call__(self, scope, receive, send):
        query_string = scope.get("query_string", b"").decode()
        params = urllib.parse.parse_qs(query_string)
        token = params.get("token", [None])[0]

        if token:
            token = token.strip().replace("Bearer ", "", 1).replace("bearer ", "", 1)

        scope["user"] = await get_user_from_token_safe(token)
        return await self.inner(scope, receive, send)