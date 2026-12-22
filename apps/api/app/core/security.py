"""JWT authentication, role checks and the per-request tenant session."""

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import tenant_transaction
from app.models import User

_ALGORITHM = "HS256"
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class TokenClaims:
    user_id: UUID
    tenant_id: UUID


def create_token(user_id: UUID, tenant_id: UUID, minutes: int) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "tid": str(tenant_id),
            "iat": now,
            "exp": now + timedelta(minutes=minutes),
        },
        get_settings().jwt_secret,
        algorithm=_ALGORITHM,
    )


def _unauthorized() -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_claims(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> TokenClaims:
    if credentials is None:
        raise _unauthorized()
    try:
        data = jwt.decode(
            credentials.credentials,
            get_settings().jwt_secret,
            algorithms=[_ALGORITHM],
            options={"require": ["exp", "sub", "tid"]},
        )
        return TokenClaims(UUID(data["sub"]), UUID(data["tid"]))
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise _unauthorized() from exc


async def get_session(
    claims: Annotated[TokenClaims, Depends(get_claims)],
) -> AsyncIterator[AsyncSession]:
    async with tenant_transaction(claims.tenant_id) as session:
        yield session


# scope="function" commits before the response is sent, so a failed commit is a 500, not a lost
# write behind a 200.
SessionDep = Annotated[AsyncSession, Depends(get_session, scope="function")]


async def get_current_user(
    claims: Annotated[TokenClaims, Depends(get_claims)], session: SessionDep
) -> User:
    # The role comes from the database, so a demoted user loses access immediately.
    user = await session.scalar(select(User).where(User.id == claims.user_id))
    if user is None:
        raise _unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user, scope="function")]


def require_roles(*roles: str) -> Callable[..., User]:
    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No access")
        return user

    return check
