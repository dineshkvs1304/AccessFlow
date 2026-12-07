from datetime import UTC, datetime, timedelta
from hmac import compare_digest
from uuid import uuid4

import jwt
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings
from app.security.tokens import signing_secret

SERVICE_AUDIENCE = "accessflow-enterprise"
SERVICE_SCOPE = "enterprise:read"


class InvalidServiceTokenError(Exception):
    pass


class ServiceClaims(BaseModel):
    sub: str
    iss: str
    aud: str
    iat: int
    exp: int
    jti: str
    scope: str
    token_type: str


def validate_client_credentials(
    client_id: str,
    client_secret: str,
) -> bool:
    settings = get_settings()

    expected_secret = settings.enterprise_client_secret.get_secret_value()

    if len(expected_secret) < 32:
        return False

    valid_id = compare_digest(
        client_id.encode(),
        settings.enterprise_client_id.encode(),
    )

    valid_secret = compare_digest(
        client_secret.encode(),
        expected_secret.encode(),
    )

    return valid_id and valid_secret


def create_service_token(client_id: str) -> str:
    settings = get_settings()
    now = datetime.now(UTC)

    expires_at = now + timedelta(minutes=settings.enterprise_token_expire_minutes)

    payload = {
        "sub": client_id,
        "iss": settings.jwt_issuer,
        "aud": SERVICE_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": str(uuid4()),
        "scope": SERVICE_SCOPE,
        "token_type": "service",
    }

    return jwt.encode(
        payload,
        signing_secret(),
        algorithm=settings.jwt_algorithm,
    )


def decode_service_token(token: str) -> ServiceClaims:
    settings = get_settings()

    try:
        payload = jwt.decode(
            token,
            signing_secret(),
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=SERVICE_AUDIENCE,
            options={
                "require": [
                    "sub",
                    "iss",
                    "aud",
                    "iat",
                    "exp",
                    "jti",
                    "scope",
                    "token_type",
                ]
            },
        )

        claims = ServiceClaims.model_validate(payload)

        if (
            claims.token_type != "service"
            or claims.scope != SERVICE_SCOPE
            or claims.sub != settings.enterprise_client_id
        ):
            raise InvalidServiceTokenError("Service token has insufficient permissions.")

        return claims

    except (jwt.InvalidTokenError, ValidationError) as exc:
        raise InvalidServiceTokenError("Invalid or expired service token.") from exc
