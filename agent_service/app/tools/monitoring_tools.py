
import json
import logging
from decimal import Decimal
from typing import Any
from uuid import UUID

from langchain_core.tools import StructuredTool
from langgraph.prebuilt.tool_node import ToolRuntime
from pydantic import BaseModel, Field

from app.agents.agent_context import AgentContext
from app.clients.base_scraper_client import BaseScraperClient
from app.clients.monitoring_client import (
    MonitoringApiError,
    MonitoringClient,
)
from app.models.monitoring_models import CreateWatchRequest

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# Tool input schemas
# ---------------------------------------------------------

class PriceWatchInput(BaseModel):
    product_url: str = Field(
        description="URL of the product to monitor."
    )

    target_price: Decimal = Field(
        gt=0,
        description="Target price at which the user wants a notification."
    )

    size: str | None = Field(
        default=None,
        description=(
            "Optional size to monitor. Required when the product has "
            "size variants. Omit for products without sizes."
        ),
    )

    color: str | None = Field(
        default=None,
        description="Product color, if applicable."
    )


class AvailabilityWatchInput(BaseModel):
    product_url: str = Field(
        description="URL of the product to monitor."
    )
    size: str = Field(
        min_length=1,
        description="Size whose availability should be monitored."
    )
    color: str | None = Field(
        default=None,
        description="Product color, if applicable."
    )


class WatchActionInput(BaseModel):
    watch_id: UUID = Field(
        description="ID of the product watch."
    )


# ---------------------------------------------------------
# Monitoring client dependency
# ---------------------------------------------------------

def _get_monitoring_client(runtime: ToolRuntime) -> MonitoringClient:
    context = runtime.context

    if not isinstance(context, dict):
        raise ValueError("Invalid agent context.")

    access_token = context.get("access_token")

    if not isinstance(access_token, str) or not access_token.strip():
        raise ValueError("Authentication token is missing.")

    return MonitoringClient(access_token=access_token)


# ---------------------------------------------------------
# Response helper
# ---------------------------------------------------------

def _result(data: dict[str, Any]) -> str:
    return json.dumps(data, default=str)


# ---------------------------------------------------------
# Price watch
# ---------------------------------------------------------

def create_price_watch_tool(
    scraper_client: BaseScraperClient,
) -> StructuredTool:

    async def create_price_watch(
        product_url: str,
        target_price: Decimal,
        runtime: ToolRuntime,
        size: str | None = None,
        color: str | None = None,
    ) -> str:
        try:
            # 1. Scrape product information.
            scraped_product = await scraper_client.scrape(product_url)

            # 2. Determine whether the product has size variants.
            available_sizes = [
                {
                    "color": color_variant.color,
                    "size": size_variant.size,
                }
                for color_variant in scraped_product.colors
                for size_variant in color_variant.sizes
            ]

            if available_sizes and not size:
                return _result({
                    "success": False,
                    "selection_required": True,
                    "message": (
                        "This product has size options. Please ask the user "
                        "which size they want to monitor."
                    ),
                    "available_sizes": available_sizes,
                })

            if not available_sizes and size:
                return _result({
                    "success": False,
                    "message": (
                        "This product does not have size variants. "
                        "Create a product-level price watch without a size."
                    ),
                })

            # 3. Get request-scoped monitoring client.
            client = _get_monitoring_client(runtime)

            request = CreateWatchRequest(
                product_url=product_url,
                product=scraped_product,
                size=size,
                color=color,
                target_price=target_price,
                monitor_price=True,
                monitor_availability=False,
                img_url=scraped_product.image_url,
            )

            created = await client.create_watch(request)

            return _result({
                "success": True,
                "message": "Price watch created successfully.",
                "watch_id": created.watch_id,
                "product_title": scraped_product.title,
                "size": size,
                "color": color,
                "target_price": target_price,
            })

        except MonitoringApiError as exc:
            logger.warning("Could not create price watch: %s", exc)

            return _result({
                "success": False,
                "message": str(exc),
                "status_code": exc.status_code,
            })

        except Exception:
            logger.exception("Unexpected error creating price watch")

            return _result({
                "success": False,
                "message": (
                    "An unexpected error occurred while creating "
                    "the price watch."
                ),
            })

    return StructuredTool.from_function(
        coroutine=create_price_watch,
        name="create_price_watch",
        description=(
            "Create a price watch for a product. "
            "If the product has sizes, ask the user to select a size "
            "and monitor that size's price. If the product has no sizes, "
            "monitor its main displayed product price. "
            "Provide the product URL and target price."
        ),
        args_schema=PriceWatchInput,
    )


# ---------------------------------------------------------
# Availability watch
# ---------------------------------------------------------

def create_size_availability_watch_tool(
    scraper_client: BaseScraperClient,
) -> StructuredTool:

    async def create_size_availability_watch(
        product_url: str,
        size: str,
        runtime: ToolRuntime,
        color: str | None = None,
    ) -> str:
        try:
            # 1. Scrape product information.
            scraped_product = await scraper_client.scrape(product_url)

            # 2. Get request-scoped monitoring client.
            client = _get_monitoring_client(runtime)

            # 3. Send product data and watch conditions together.
            request = CreateWatchRequest(
                product_url=product_url,
                product=scraped_product,
                size=size,
                color=color,
                target_price=None,
                monitor_price=False,
                monitor_availability=True,
                img_url=scraped_product.image_url,
            )

            created = await client.create_watch(request)

            return _result({
                "success": True,
                "message": "Size availability watch created successfully.",
                "watch_id": created.watch_id,
                "product_title": scraped_product.title,
                "size": size,
                "color": color,
            })

        except MonitoringApiError as exc:
            logger.warning(
                "Could not create availability watch: %s",
                exc,
            )

            return _result({
                "success": False,
                "message": str(exc),
                "status_code": exc.status_code,
            })

        except Exception:
            logger.exception(
                "Unexpected error creating availability watch"
            )

            return _result({
                "success": False,
                "message": "An unexpected error occurred while creating the availability watch.",
            })

    return StructuredTool.from_function(
        coroutine=create_size_availability_watch,
        name="create_size_availability_watch",
        description=(
            "Create an availability watch for a product variant. "
            "Use this when the user wants to be notified when "
            "a particular size becomes available. "
            "Provide the product URL, size and optional color."
        ),
        args_schema=AvailabilityWatchInput,
    )


# ---------------------------------------------------------
# Pause watch
# ---------------------------------------------------------

def pause_watch_tool() -> StructuredTool:

    async def pause_watch(
        watch_id: UUID,
        runtime: ToolRuntime,
    ) -> str:
        try:
            client = _get_monitoring_client(runtime)

            await client.pause_watch(watch_id)

            return _result({
                "success": True,
                "message": "Watch paused successfully.",
                "watch_id": watch_id,
            })

        except MonitoringApiError as exc:
            return _result({
                "success": False,
                "message": str(exc),
                "status_code": exc.status_code,
            })

        except Exception:
            logger.exception("Unexpected error pausing watch")

            return _result({
                "success": False,
                "message": "An unexpected error occurred while pausing the watch.",
            })

    return StructuredTool.from_function(
        coroutine=pause_watch,
        name="pause_watch",
        description="Pause an existing product watch using its watch ID.",
        args_schema=WatchActionInput,
    )


# ---------------------------------------------------------
# Delete watch
# ---------------------------------------------------------

def delete_watch_tool() -> StructuredTool:

    async def delete_watch(
        watch_id: UUID,
        runtime: ToolRuntime,
    ) -> str:
        try:
            client = _get_monitoring_client(runtime)

            await client.delete_watch(watch_id)

            return _result({
                "success": True,
                "message": "Watch deleted successfully.",
                "watch_id": watch_id,
            })

        except MonitoringApiError as exc:
            return _result({
                "success": False,
                "message": str(exc),
                "status_code": exc.status_code,
            })

        except Exception:
            logger.exception("Unexpected error deleting watch")

            return _result({
                "success": False,
                "message": "An unexpected error occurred while deleting the watch.",
            })

    return StructuredTool.from_function(
        coroutine=delete_watch,
        name="delete_watch",
        description="Delete an existing product watch using its watch ID.",
        args_schema=WatchActionInput,
    )
