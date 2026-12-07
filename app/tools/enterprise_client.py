import logging
import time
from typing import Any
from urllib.parse import quote

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings
from app.tools.contracts import (
    EmployeeRecord,
    FailureCategory,
    RequestRecord,
    ResourceRecord,
    ToolErrorDetail,
    ToolResult,
)
from app.tools.errors import ToolExecutionError
from app.tools.retry import execute_with_retry

logger = logging.getLogger(__name__)


class TokenPayload(BaseModel):
    access_token: str
    expires_in: int


class EnterpriseClient:
    def __init__(
        self,
        settings: Settings | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.settings = settings or get_settings()

        self.client = httpx.Client(
            base_url=self.settings.enterprise_base_url.rstrip("/") + "/",
            timeout=self.settings.tool_timeout_seconds,
            transport=transport,
        )

        self._token: str | None = None
        self._token_expires_at = 0.0

    def close(self) -> None:
        self.client.close()

    def _check_response(
        self,
        response: httpx.Response,
    ) -> None:
        status = response.status_code

        if status == 401:
            raise ToolExecutionError(
                FailureCategory.AUTHENTICATION,
                "Enterprise authentication failed.",
            )

        if status == 403:
            raise ToolExecutionError(
                FailureCategory.AUTHORIZATION,
                "Enterprise access denied.",
            )

        if status == 404:
            raise ToolExecutionError(
                FailureCategory.NOT_FOUND,
                "Requested enterprise record was not found.",
            )

        if status == 429:
            raise ToolExecutionError(
                FailureCategory.RATE_LIMIT,
                "Enterprise service rate limit exceeded.",
                retryable=True,
            )

        if status >= 500:
            raise ToolExecutionError(
                FailureCategory.UPSTREAM,
                "Enterprise service returned a server error.",
                retryable=True,
            )

        if not response.is_success:
            raise ToolExecutionError(
                FailureCategory.VALIDATION,
                f"Enterprise service rejected request: {status}.",
            )

    def _request(
        self,
        method: str,
        path: str,
        **kwargs: Any,
    ) -> httpx.Response:
        try:
            response = self.client.request(
                method,
                path,
                **kwargs,
            )

            self._check_response(response)

            return response

        except httpx.TimeoutException as exc:
            raise ToolExecutionError(
                FailureCategory.TIMEOUT,
                "Enterprise service request timed out.",
                retryable=True,
            ) from exc

        except httpx.RequestError as exc:
            raise ToolExecutionError(
                FailureCategory.CONNECTION,
                "Enterprise service connection failed.",
                retryable=True,
            ) from exc

    def _get_token(self) -> str:
        if self._token is not None and time.monotonic() < self._token_expires_at:
            return self._token

        response = self._request(
            "POST",
            "token",
            data={"grant_type": "client_credentials"},
            auth=(
                self.settings.enterprise_client_id,
                self.settings.enterprise_client_secret.get_secret_value(),
            ),
        )

        try:
            payload = TokenPayload.model_validate(response.json())

        except (ValueError, ValidationError) as exc:
            raise ToolExecutionError(
                FailureCategory.VALIDATION,
                "Invalid token response from enterprise service.",
            ) from exc

        self._token = payload.access_token

        self._token_expires_at = time.monotonic() + max(payload.expires_in - 30, 0)

        return self._token

    def _fetch_record(
        self,
        path: str,
        schema: type[BaseModel],
    ) -> dict[str, Any]:
        token = self._get_token()

        try:
            response = self._request(
                "GET",
                path,
                headers={"Authorization": f"Bearer {token}"},
            )

        except ToolExecutionError as exc:
            if exc.category != FailureCategory.AUTHENTICATION:
                raise

            self._token = None
            token = self._get_token()

            response = self._request(
                "GET",
                path,
                headers={"Authorization": f"Bearer {token}"},
            )

        try:
            record = schema.model_validate(response.json())

        except (ValueError, ValidationError) as exc:
            raise ToolExecutionError(
                FailureCategory.VALIDATION,
                "Enterprise response did not match its contract.",
            ) from exc

        return record.model_dump(mode="json")

    def _execute(
        self,
        tool_name: str,
        path: str,
        schema: type[BaseModel],
    ) -> ToolResult:
        started = time.perf_counter()

        try:
            data, attempts = execute_with_retry(
                lambda: self._fetch_record(path, schema),
                max_attempts=self.settings.tool_max_attempts,
                base_delay=self.settings.tool_retry_base_seconds,
            )

            result = ToolResult(
                success=True,
                tool_name=tool_name,
                data=data,
                attempts=attempts,
                duration_ms=(time.perf_counter() - started) * 1000,
            )

        except ToolExecutionError as exc:
            result = ToolResult(
                success=False,
                tool_name=tool_name,
                error=ToolErrorDetail(
                    category=exc.category,
                    message=exc.message,
                    retryable=exc.retryable,
                ),
                attempts=exc.attempts,
                duration_ms=(time.perf_counter() - started) * 1000,
            )

        logger.info(
            "Tool completed: name=%s success=%s attempts=%s duration_ms=%.2f",
            result.tool_name,
            result.success,
            result.attempts,
            result.duration_ms,
        )

        return result

    def lookup_employee(
        self,
        employee_code: str,
    ) -> ToolResult:
        return self._execute(
            "lookup_employee",
            f"employees/{quote(employee_code, safe='')}",
            EmployeeRecord,
        )

    def lookup_resource(
        self,
        resource_code: str,
    ) -> ToolResult:
        return self._execute(
            "lookup_resource",
            f"resources/{quote(resource_code, safe='')}",
            ResourceRecord,
        )

    def lookup_access_request(
        self,
        request_id: int,
    ) -> ToolResult:
        return self._execute(
            "lookup_access_request",
            f"requests/{request_id}",
            RequestRecord,
        )
