from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings


class InvalidTokenError(Exception):
    pass


class TokenClaims(BaseModel):
    sub: str
    iss: str
    aud: str
    iat: int
    exp: int
    jti: str


def signing_secret() -> str:
    secret = get_settings().jwt_secret.get_secret_value()

    if len(secret) < 32:
        raise RuntimeError("JWT_SECRET must contain at least 32 characters.")

    return secret


def create_access_token(employee_code: str) -> str:
    settings = get_settings()
    now = datetime.now(UTC)

    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)

    payload = {
        "sub": employee_code,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": str(uuid4()),
    }

    return jwt.encode(
        payload,
        signing_secret(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> TokenClaims:
    settings = get_settings()

    try:
        payload = jwt.decode(
            token,
            signing_secret(),
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={
                "require": [
                    "sub",
                    "iss",
                    "aud",
                    "iat",
                    "exp",
                    "jti",
                ]
            },
        )

        return TokenClaims.model_validate(payload)

    except (jwt.InvalidTokenError, ValidationError) as exc:
        raise InvalidTokenError("Invalid or expired access token.") from exc
