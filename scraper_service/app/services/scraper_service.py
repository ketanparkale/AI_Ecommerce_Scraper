import asyncio
from typing import TypeVar, Generic

import httpx
from fastapi import HTTPException

from app.scraper.base_scraper import BaseScraper

T = TypeVar("T")

RETRYABLE = (httpx.TransportError, httpx.TimeoutException, TimeoutError)


class ScraperService(Generic[T]):

    def __init__(self, scraper: BaseScraper[T]):
        self.scraper = scraper

    async def scrape(
        self,
        url: str,
        attempts: int = 3,
        **kwargs,
    ) -> T:
        last_error: Exception | None = None

        for attempt in range(attempts):
            try:
                # Product scraper accepts variant_pids.
                # Review scraper continues receiving only the URL.
                if kwargs:
                    return await self.scraper.scrape(url, **kwargs)

                return await self.scraper.scrape(url)

            except Exception as exc:
                last_error = exc

                if not isinstance(exc, RETRYABLE):
                    break

                if attempt < attempts - 1:
                    await asyncio.sleep(2 * (attempt + 1))

        raise HTTPException(
            status_code=502,
            detail=f"Scrape failed after retries: {last_error}",
        )