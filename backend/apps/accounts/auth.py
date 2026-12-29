from typing import Any

from django.http import HttpRequest
from ninja.security import SessionAuth


class ActiveSessionAuth(SessionAuth):
    """Django session authentication with strict CSRF enforcement and active-user verification."""

    def authenticate(self, request: HttpRequest, key: str | None) -> Any | None:
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and user.is_active:
            return user
        return None


active_session_auth = ActiveSessionAuth(csrf=True)
