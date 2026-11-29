from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class ApiModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        extra="ignore",
    )


class ResolveProductRequest(ApiModel):
    product_url: str = Field(alias="productUrl")


class ResolvedProductVariant(ApiModel):
    variant_id: str = Field(alias="variantId")
    color: str | None = None
    size: str | None = None
    current_price: Decimal | None = Field(
        default=None,
        alias="currentPrice",
    )
    is_available: bool = Field(alias="isAvailable")


class ResolvedProductResponse(ApiModel):
    product_id: str = Field(alias="productId")
    product_url: str = Field(alias="productUrl")
    platform: str
    title: str
    variants: list[ResolvedProductVariant]


class CreateWatchRequest(ApiModel):
    product_variant_id: str = Field(alias="productVariantId")
    target_price: Decimal | None = Field(
        default=None,
        alias="targetPrice",
    )
    monitor_price: bool = Field(alias="monitorPrice")
    monitor_availability: bool = Field(alias="monitorAvailability")


class CreateWatchResponse(ApiModel):
    watch_id: str = Field(alias="watchId")