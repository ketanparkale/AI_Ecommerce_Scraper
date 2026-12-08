
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.product_models import ProductResponse


class ApiModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        extra="ignore",
    )


class CreateWatchRequest(ApiModel):
    product_url: str = Field(alias="productUrl")
    product: ProductResponse

    size: str | None = None
    color: str | None = None

    target_price: Decimal | None = Field(
        default=None,
        alias="targetPrice",
    )

    monitor_price: bool = Field(alias="monitorPrice")
    monitor_availability: bool = Field(alias="monitorAvailability")

    img_url: str | None = Field(
        default=None,
        alias="imgUrl",
    )


class CreateWatchResponse(ApiModel):
    watch_id: str = Field(alias="watchId")
