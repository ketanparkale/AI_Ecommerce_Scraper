import logging
from typing import Any
from uuid import UUID

import httpx

from app.config.settings import settings
from app.models.monitoring_models import (
    CreateWatchRequest,
    CreateWatchResponse,
    ResolveProductRequest,
    ResolvedProductResponse,
)

logger = logging.getLogger(__name__)


class MonitoringApiError(Exception):
    def __init__(
        self,
        message: str,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code


class MonitoringClient:
    def __init__(self, access_token: str) -> None:
        if not access_token.strip():
            raise ValueError("An access token is required.")

        self.base_url = (
            settings.product_intelligence_api_url.rstrip("/") + "/"
        )
        self.access_token = access_token

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
    ) -> Any:
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
        }

        verify: bool | str = (
            settings.product_intelligence_api_ca_bundle
            or True
        )

        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=settings.product_intelligence_api_timeout_seconds,
                verify=verify,
            ) as client:
                response = await client.request(
                    method,
                    path,
                    headers=headers,
                    json=json,
                )

            if response.is_error:
                logger.warning(
                    "Monitoring API returned status %s for %s %s",
                    response.status_code,
                    method,
                    path,
                )

                try:
                    error_body = response.json()
                    message = (
                        error_body.get("detail")
                        or error_body.get("message")
                        or "The monitoring API rejected the request."
                    )
                except ValueError:
                    message = "The monitoring API rejected the request."

                raise MonitoringApiError(
                    str(message),
                    status_code=response.status_code,
                )

            if response.status_code == 204 or not response.content:
                return None

            try:
                return response.json()
            except ValueError as exc:
                raise MonitoringApiError(
                    "The monitoring API returned an invalid response."
                ) from exc

        except httpx.TimeoutException as exc:
            raise MonitoringApiError(
                "The monitoring API request timed out."
            ) from exc

        except httpx.RequestError as exc:
            logger.exception("Could not connect to the monitoring API")
            raise MonitoringApiError(
                "Could not connect to the monitoring API."
            ) from exc

    async def resolve_product(
        self,
        product_url: str,
    ) -> ResolvedProductResponse:
        response = await self._request(
            "POST",
            "api/Products/resolve",
            json=ResolveProductRequest(
                product_url=product_url,
            ).model_dump(
                by_alias=True,
                exclude_none=True,
            ),
        )

        return ResolvedProductResponse.model_validate(response)

    async def create_watch(
        self,
        request: CreateWatchRequest,
    ) -> CreateWatchResponse:
        response = await self._request(
            "POST",
            "api/ProductWatches",
            json=request.model_dump(
                by_alias=True,
                exclude_none=True,
            ),
        )

        return CreateWatchResponse.model_validate(response)

    async def pause_watch(self, watch_id: UUID) -> None:
        await self._request(
            "PATCH",
            f"api/ProductWatches/{watch_id}/pause",
        )

    async def delete_watch(self, watch_id: UUID) -> None:
        await self._request(
            "DELETE",
            f"api/ProductWatches/{watch_id}",
        )