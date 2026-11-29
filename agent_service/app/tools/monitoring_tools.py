import json
import logging
import re
from decimal import Decimal
from typing import Any
from uuid import UUID

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.clients.monitoring_client import MonitoringApiError, MonitoringClient
from langgraph.prebuilt.tool_node import ToolRuntime

from app.agents.agent_context import AgentContext
from app.models.monitoring_models import CreateWatchRequest

logger = logging.getLogger(__name__)


class PriceWatchInput(BaseModel):
    product_url: str = Field(
        description="The complete product URL.",
    )
    target_price: Decimal = Field(
        gt=0,
        description="The maximum price at which the user wants notification.",
    )
    size: str = Field(
        min_length=1,
        description="The exact product size to monitor.",
    )
    color: str | None = Field(
        default=None,
        description="The product color, if specified.",
    )


class AvailabilityWatchInput(BaseModel):
    product_url: str = Field(
        description="The complete product URL.",
    )
    size: str = Field(
        min_length=1,
        description="The exact product size to monitor for availability.",
    )
    color: str | None = Field(
        default=None,
        description="The product color, if specified.",
    )


class WatchActionInput(BaseModel):
    watch_id: UUID = Field(
        description="The UUID of the watch to modify.",
    )


def _get_monitoring_client(
    runtime: ToolRuntime[AgentContext],
) -> MonitoringClient:
    """Create a monitoring client using the current request's JWT."""

    context = runtime.context or {}
    access_token = context.get("access_token")

    if not isinstance(access_token, str) or not access_token.strip():
        raise MonitoringApiError(
            "Authenticated user token is missing."
        )

    return MonitoringClient(
        access_token=access_token.strip()
    )


def _normalize(value: str | None) -> str:
    if not value:
        return ""

    return re.sub(r"\s+", " ", value.strip().lower())


def _select_variant(
    variants: list,
    size: str,
    color: str | None,
) -> tuple[Any | None, list[dict[str, Any]]]:
    normalized_size = _normalize(size)
    normalized_color = _normalize(color)

    matching = []

    for variant in variants:
        if _normalize(variant.size) != normalized_size:
            continue

        if normalized_color and (
            _normalize(variant.color) != normalized_color
        ):
            continue

        matching.append(variant)

    available_variants = [
        {
            "color": variant.color,
            "size": variant.size,
            "available": variant.is_available,
            "current_price": (
                str(variant.current_price)
                if variant.current_price is not None
                else None
            ),
        }
        for variant in variants
    ]

    if len(matching) != 1:
        return None, available_variants

    return matching[0], available_variants


def _result(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def create_price_watch_tool() -> StructuredTool:
    async def create_price_watch(
        product_url: str,
        target_price: Decimal,
        size: str,
        runtime: ToolRuntime[AgentContext],
        color: str | None = None,
    ) -> str:
        """Create a price watch for one exact product variant."""
        try:
            client = _get_monitoring_client(runtime)
            product = await client.resolve_product(product_url)

            variant, available_variants = _select_variant(
                product.variants,
                size,
                color,
            )

            if variant is None:
                return _result({
                    "success": False,
                    "selection_required": True,
                    "message": (
                        "Could not identify exactly one matching variant. "
                        "Ask the user to select the exact size and color."
                    ),
                    "product_title": product.title,
                    "available_variants": available_variants,
                })

            created = await client.create_watch(
                CreateWatchRequest(
                    product_variant_id=str(variant.variant_id),
                    target_price=target_price,
                    monitor_price=True,
                    monitor_availability=False,
                )
            )

            return _result({
                "success": True,
                "watch_id": str(created.watch_id),
                "product_title": product.title,
                "size": variant.size,
                "color": variant.color,
                "target_price": str(target_price),
                "message": "Price watch created successfully.",
            })

        except MonitoringApiError as exc:
            logger.warning("Could not create price watch: %s", exc)
            return _result({"success": False, "message": str(exc)})

        except Exception:
            logger.exception("Unexpected error creating price watch")
            return _result({
                "success": False,
                "message": "Could not create the price watch.",
            })

    return StructuredTool.from_function(
        coroutine=create_price_watch,
        name="create_price_watch",
        description=(
            "Create a price watch for a product variant. Requires the "
            "product URL, target price, and exact size. Color is optional "
            "when the size identifies exactly one variant."
        ),
        args_schema=PriceWatchInput,
    )


def create_size_availability_watch_tool() -> StructuredTool:
    async def create_size_availability_watch(
        product_url: str,
        size: str,
        runtime: ToolRuntime[AgentContext],
        color: str | None = None,
    ) -> str:
        """Create an availability watch for one exact product variant."""
        try:
            client = _get_monitoring_client(runtime)
            product = await client.resolve_product(product_url)

            variant, available_variants = _select_variant(
                product.variants,
                size,
                color,
            )

            if variant is None:
                return _result({
                    "success": False,
                    "selection_required": True,
                    "message": (
                        "Could not identify exactly one matching variant. "
                        "Ask the user to select the exact size and color."
                    ),
                    "product_title": product.title,
                    "available_variants": available_variants,
                })

            created = await client.create_watch(
                CreateWatchRequest(
                    product_variant_id=str(variant.variant_id),
                    target_price=None,
                    monitor_price=False,
                    monitor_availability=True,
                )
            )

            return _result({
                "success": True,
                "watch_id": str(created.watch_id),
                "product_title": product.title,
                "size": variant.size,
                "color": variant.color,
                "message": "Size availability watch created successfully.",
            })

        except MonitoringApiError as exc:
            logger.warning(
                "Could not create availability watch: %s",
                exc,
            )
            return _result({"success": False, "message": str(exc)})

        except Exception:
            logger.exception(
                "Unexpected error creating availability watch"
            )
            return _result({
                "success": False,
                "message": "Could not create the availability watch.",
            })

    return StructuredTool.from_function(
        coroutine=create_size_availability_watch,
        name="create_size_availability_watch",
        description=(
            "Create a watch that notifies the user when a specific "
            "product size becomes available. Requires the product URL "
            "and exact size. Color is optional when the size identifies "
            "exactly one variant."
        ),
        args_schema=AvailabilityWatchInput,
    )


def create_pause_watch_tool() -> StructuredTool:
    async def pause_watch(watch_id: UUID, runtime: ToolRuntime[AgentContext]) -> str:
        """Pause an existing product watch using its UUID."""
        try:
            client = _get_monitoring_client(runtime)
            await client.pause_watch(watch_id)

            return _result({
                "success": True,
                "watch_id": str(watch_id),
                "message": "Watch paused successfully.",
            })

        except MonitoringApiError as exc:
            logger.warning("Could not pause watch: %s", exc)
            return _result({"success": False, "message": str(exc)})

        except Exception:
            logger.exception("Unexpected error pausing watch")
            return _result({
                "success": False,
                "message": "Could not pause the watch.",
            })

    return StructuredTool.from_function(
        coroutine=pause_watch,
        name="pause_watch",
        description=(
            "Pause an existing product watch using its exact watch UUID. "
            "Never invent a watch ID. Ask for the ID if it is unavailable."
        ),
        args_schema=WatchActionInput,
    )


def create_delete_watch_tool() -> StructuredTool:
    async def delete_watch(watch_id: UUID, runtime: ToolRuntime[AgentContext]) -> str:
        """Delete an existing product watch using its UUID."""
        try:
            client = _get_monitoring_client(runtime)
            await client.delete_watch(watch_id)

            return _result({
                "success": True,
                "watch_id": str(watch_id),
                "message": "Watch deleted successfully.",
            })

        except MonitoringApiError as exc:
            logger.warning("Could not delete watch: %s", exc)
            return _result({"success": False, "message": str(exc)})

        except Exception:
            logger.exception("Unexpected error deleting watch")
            return _result({
                "success": False,
                "message": "Could not delete the watch.",
            })

    return StructuredTool.from_function(
        coroutine=delete_watch,
        name="delete_watch",
        description=(
            "Delete an existing product watch using its exact watch UUID. "
            "Never invent a watch ID. Ask for the ID if it is unavailable."
        ),
        args_schema=WatchActionInput,
    )

