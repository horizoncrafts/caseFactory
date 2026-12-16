from fastapi import Header, Request

from app.errors import MockupError
from app.store import Store


def get_store(request: Request) -> Store:
    return request.app.state.store


def require_token(request: Request, authorization: str | None = Header(default=None)) -> None:
    """Any bearer token is accepted unless the app was configured with one."""
    if not authorization or not authorization.startswith("Bearer ") or not authorization[7:].strip():
        raise MockupError(401, "UNAUTHORIZED", "Missing bearer token")
    expected = request.app.state.token
    if expected and authorization.removeprefix("Bearer ").strip() != expected:
        raise MockupError(401, "UNAUTHORIZED", "Invalid bearer token")
