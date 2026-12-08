from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ProductModel(BaseModel):
    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=to_camel,
    )


class SizeVariant(ProductModel):
    size: str
    pid: str | None = None
    available: bool
    price: float | None = None


class ColorVariant(ProductModel):
    color: str
    pid: str | None = None
    sizes: list[SizeVariant]


class ProductResponse(ProductModel):
    title: str
    brand: str | None = None
    image_url: str | None = None
    price: float | None = None
    colors: list[ColorVariant]