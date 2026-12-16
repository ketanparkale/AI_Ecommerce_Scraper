
"""
Flipkart review-page scrolling diagnostic.

Opens a Flipkart product reviews page using Playwright,
scrolls to trigger lazy loading, and saves the final HTML
for inspection with BeautifulSoup.
"""

import asyncio
import logging
from pathlib import Path

from bs4 import BeautifulSoup
from playwright.async_api import (
    async_playwright,
    Browser,
    Page,
    TimeoutError as PlaywrightTimeoutError,
)


# ---------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------

REVIEWS_URL = (
    "https://www.flipkart.com/nike-downshifter-14-road-running-shoes-men/"
    "product-reviews/itm1e8d5de7aabcc"
    "?pid=SHOHZJ2F4KHMJZCZ&marketplace=FLIPKART"
)

OUTPUT_DIR = Path("scraped_output")
OUTPUT_FILE = OUTPUT_DIR / "flipkart_reviews.html"

MAX_SCROLLS = 60
STABLE_SCROLLS = 3
SCROLL_AMOUNT = 1500
WAIT_AFTER_SCROLL_MS = 1500

PAGE_LOAD_TIMEOUT_MS = 90000


# ---------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------
# Browser scrolling
# ---------------------------------------------------------------------

async def scroll_until_reviews_loaded(
    page: Page,
    max_scrolls: int = MAX_SCROLLS,
    stable_scrolls: int = STABLE_SCROLLS,
) -> None:
    """
    Scroll the page until its HTML stops changing for a number
    of consecutive attempts.

    This is a diagnostic stopping condition. It does not guarantee
    that every review has been loaded.
    """

    previous_html = await page.content()
    unchanged_count = 0

    for attempt in range(1, max_scrolls + 1):
        logger.info("Scroll attempt %s/%s", attempt, max_scrolls)

        # Scroll down.
        await page.mouse.wheel(0, SCROLL_AMOUNT)

        # Allow JavaScript and network requests to complete.
        await page.wait_for_timeout(WAIT_AFTER_SCROLL_MS)

        current_html = await page.content()

        if current_html == previous_html:
            unchanged_count += 1

            logger.info(
                "No HTML changes detected (%s/%s)",
                unchanged_count,
                stable_scrolls,
            )
        else:
            unchanged_count = 0

            logger.info("Page HTML changed after scrolling.")

        if unchanged_count >= stable_scrolls:
            logger.info(
                "Stopping: page HTML remained unchanged for %s attempts.",
                stable_scrolls,
            )
            break

        previous_html = current_html

    logger.info("Scrolling completed.")


# ---------------------------------------------------------------------
# HTML inspection
# ---------------------------------------------------------------------

def inspect_reviews(html: str) -> None:
    """
    Inspect the final HTML using BeautifulSoup.

    The 'Review for:' marker is retained from the earlier diagnostic.
    It is useful for checking whether additional review blocks appear,
    but it is not a guaranteed review-card selector.
    """

    soup = BeautifulSoup(html, "html.parser")

    title = soup.title.get_text(strip=True) if soup.title else "No title"

    review_markers = [
        text
        for text in soup.stripped_strings
        if "Review for:" in text
    ]

    logger.info("Page title: %s", title)
    logger.info("HTML size: %s characters", len(html))
    logger.info("Review markers found: %s", len(review_markers))

    if review_markers:
        logger.info("Sample review markers:")

        for marker in review_markers[:5]:
            logger.info("  %s", marker)


# ---------------------------------------------------------------------
# Scraping
# ---------------------------------------------------------------------

async def scrape_reviews_page(url: str) -> str:
    """
    Open the reviews page, scroll to trigger lazy loading,
    and return the final rendered HTML.
    """

    browser: Browser | None = None

    async with async_playwright() as playwright:
        try:
            browser = await playwright.chromium.launch(
                headless=True,
            )

            page = await browser.new_page(
                viewport={
                    "width": 1440,
                    "height": 1000,
                },
                user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                ),
            )

            logger.info("Opening reviews URL: %s", url)

            response = await page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=PAGE_LOAD_TIMEOUT_MS,
            )

            if response is not None:
                logger.info("HTTP status: %s", response.status)

                if response.status >= 400:
                    raise RuntimeError(
                        f"Flipkart returned HTTP {response.status}"
                    )

            # Give the initial page JavaScript time to render.
            await page.wait_for_timeout(3000)

            logger.info("Initial page loaded.")
            logger.info("Starting page scrolling.")

            await scroll_until_reviews_loaded(page)

            # Capture the final rendered DOM.
            html = await page.content()

            return html

        except PlaywrightTimeoutError as exc:
            logger.exception("Timed out while loading the reviews page.")
            raise RuntimeError(
                "Could not load the Flipkart reviews page within the timeout."
            ) from exc

        finally:
            if browser is not None:
                await browser.close()


# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------

async def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    html = await scrape_reviews_page(REVIEWS_URL)

    # Save HTML for further inspection.
    OUTPUT_FILE.write_text(
        html,
        encoding="utf-8",
    )

    logger.info("HTML saved to: %s", OUTPUT_FILE.resolve())

    # Inspect the saved HTML.
    inspect_reviews(html)


if __name__ == "__main__":
    asyncio.run(main())
