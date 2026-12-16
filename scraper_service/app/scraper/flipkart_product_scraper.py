
import asyncio
import json
import logging
import time

from urllib.parse import (
    parse_qs,
    urlencode,
    urlparse,
    urlunparse,
)

from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from app.models.product_response import (
    ProductResponse,
    ColorVariant,
    SizeVariant,
)
from app.scraper.base_scraper import BaseScraper
from app.browser.brightdata_browser import BrightDataBrowser


logger = logging.getLogger(__name__)


PRICE_JS = r"""
() => {
    for (const script of document.querySelectorAll(
        'script[type="application/ld+json"]'
    )) {
        try {
            let data = JSON.parse(script.textContent);
            data = Array.isArray(data) ? data : [data];

            for (const item of data) {
                const offers =
                    item.offers ||
                    (item['@graph'] || [])
                        .map(node => node.offers)
                        .find(Boolean);

                const offer = Array.isArray(offers)
                    ? offers[0]
                    : offers;

                if (offer && offer.price) {
                    return Number(offer.price);
                }
            }
        } catch {
            // Ignore invalid JSON-LD.
        }
    }

    const element = [...document.querySelectorAll('div')].find(
        element =>
            element.children.length === 0 &&
            /^₹[\d,]+$/.test(element.innerText.trim())
    );

    return element
        ? Number(element.innerText.replace(/[^\d]/g, ''))
        : null;
}
"""


SIZES_JS = r"""
() => {
    return [
        ...document.querySelectorAll('a[href*="swatchAttr=size"]')
    ].map(anchor => {
        const box = anchor.firstElementChild;
        const boxStyle = box ? getComputedStyle(box) : null;
        const label = anchor.querySelector('div');

        const line = anchor.querySelector(
            'div[style*="height: 1px"]'
        );
        const lineStyle = line ? getComputedStyle(line) : null;

        return {
            size: label?.innerText.trim() || null,

            pid: new URL(
                anchor.href,
                location.origin
            ).searchParams.get('pid'),

            textColor: label
                ? getComputedStyle(label).color
                : null,

            opacity: boxStyle ? boxStyle.opacity : null,

            lineColor: lineStyle
                ? lineStyle.borderColor
                : null,

            lineBg: lineStyle
                ? lineStyle.backgroundColor
                : null
        };
    });
}
"""


IMAGE_JS = r"""
() => {
    const selectors = [
        'img._396cs4',
        'img._2r_T1I',
        'img[src*="rukminim"]',
        'img[fetchpriority="high"]'
    ];

    for (const selector of selectors) {
        for (const img of document.querySelectorAll(selector)) {
            const imageUrl =
                img.getAttribute('src') ||
                img.getAttribute('data-src');

            if (imageUrl && imageUrl.startsWith('http')) {
                return imageUrl;
            }
        }
    }

    const image = [...document.querySelectorAll('img')].find(
        img =>
            img.naturalWidth > 200 &&
            img.naturalHeight > 200 &&
            img.src.includes('rukminim')
    );

    return image?.src || null;
}
"""


def looks_unavailable(size: dict) -> bool:
    def visible(color: str | None) -> bool:
        return color is not None and color not in (
            "rgba(0, 0, 0, 0)",
            "transparent",
        )

    if visible(size.get("lineColor")):
        return True

    if visible(size.get("lineBg")):
        return True

    opacity = size.get("opacity")

    if opacity is not None:
        try:
            if float(opacity) < 1:
                return True
        except (TypeError, ValueError):
            pass

    text_color = size.get("textColor")

    if text_color is not None and text_color != "rgb(51, 51, 51)":
        return True

    return False


def build_variant_url(product_url: str, variant_pid: str) -> str:
    parsed = urlparse(product_url)
    query = parse_qs(parsed.query)

    # Replace the selected variant PID while preserving other parameters.
    query["pid"] = [variant_pid]

    return urlunparse(
        parsed._replace(query=urlencode(query, doseq=True))
    )


class FlipkartProductScraper(BaseScraper[ProductResponse]):

    def __init__(self, browser: BrightDataBrowser):
        self.browser = browser

    async def wait_for_variant_data(self, page) -> list[dict]:
        """
        Wait for the size selector to appear and its extracted data
        to remain stable across consecutive readings.

        This prevents extracting size information immediately after
        DOMContentLoaded while Flipkart is still updating the page.
        """

        selector = 'a[href*="swatchAttr=size"]'

        try:
            await page.wait_for_selector(
                selector,
                state="attached",
                timeout=15000,
            )
        except PlaywrightTimeoutError:
            logger.warning(
                "No size selector found on the product page."
            )
            return []

        # Network idle is useful when available, but some pages may
        # continue making background requests. Therefore, use a timeout.
        try:
            await page.wait_for_load_state(
                "networkidle",
                timeout=5000,
            )
        except PlaywrightTimeoutError:
            logger.debug(
                "Network did not become idle. "
                "Checking variant DOM stability instead."
            )

        timeout_seconds = 15
        required_stable_readings = 3

        stable_readings = 0
        previous_snapshot = None
        latest_sizes = []

        deadline = time.monotonic() + timeout_seconds

        while time.monotonic() < deadline:
            current_sizes = await page.evaluate(SIZES_JS)
            latest_sizes = current_sizes

            snapshot = json.dumps(
                current_sizes,
                sort_keys=True,
                ensure_ascii=False,
            )

            if current_sizes and snapshot == previous_snapshot:
                stable_readings += 1
            else:
                stable_readings = 0

            if stable_readings >= required_stable_readings:
                logger.info(
                    "Variant information stabilized. Found %d sizes.",
                    len(current_sizes),
                )
                return current_sizes

            previous_snapshot = snapshot

            await asyncio.sleep(0.5)

        logger.warning(
            "Variant information did not stabilize within %d seconds.",
            timeout_seconds,
        )

        return latest_sizes

    async def scrape(
        self,
        url: str,
        variant_pids: list[str] | None = None,
    ) -> ProductResponse:
        await self.browser.connect()

        try:
            raw = await self.scrape_product(
                url,
                variant_pids=variant_pids,
            )

            sizes = [
                SizeVariant(
                    size=item["size"],
                    pid=item["pid"],
                    available=item["available"],
                    price=item["price"],
                )
                for item in raw["sizes"]
                if item.get("size") and item.get("pid")
            ]

            return ProductResponse(
                title=raw["title"],
                brand=None,
                image_url=raw["image_url"],
                current_price=raw["current_price"],
                colors=[
                    ColorVariant(
                        color="default",
                        pid=sizes[0].pid if sizes else "",
                        sizes=sizes,
                    )
                ] if sizes else [],
            )

        finally:
            await self.browser.close()

    async def scrape_product(
        self,
        url: str,
        variant_pids: list[str] | None = None,
    ) -> dict:
        page = await self.browser.new_page()

        try:
            # Load the original product page.
            await page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=90000,
            )

            title = await page.title()

            # Wait for Flipkart's dynamic size information.
            raw_sizes = await self.wait_for_variant_data(page)

            product_price = await page.evaluate(PRICE_JS)
            image_url = await page.evaluate(IMAGE_JS)

            current_pid = parse_qs(
                urlparse(url).query
            ).get("pid", [None])[0]

            sizes = []

            for item in raw_sizes:
                if not item.get("size") or not item.get("pid"):
                    continue

                item["available"] = not looks_unavailable(item)

                # The original page's price belongs to its selected PID.
                item["price"] = (
                    product_price
                    if item["pid"] == current_pid
                    else None
                )

                sizes.append(item)

                logger.info(
                    "Extracted variant: size=%s, pid=%s, available=%s",
                    item["size"],
                    item["pid"],
                    item["available"],
                )

            # Fetch prices only for the requested variants.
            requested_pids = list(dict.fromkeys(
                pid.strip()
                for pid in (variant_pids or [])
                if pid and pid.strip()
            ))

            variant_prices: dict[str, float | None] = {}

            for pid in requested_pids:
                if pid == current_pid:
                    variant_prices[pid] = product_price
                    continue

                variant_url = build_variant_url(url, pid)

                await page.goto(
                    variant_url,
                    wait_until="domcontentloaded",
                    timeout=90000,
                )

                variant_prices[pid] = await page.evaluate(PRICE_JS)

            # Attach fetched prices to their matching sizes.
            for item in sizes:
                pid = item["pid"]

                if pid in variant_prices:
                    item["price"] = variant_prices[pid]

            return {
                "url": url,
                "title": title,
                "image_url": image_url,
                "current_price": product_price,
                "sizes": sizes,
            }

        finally:
            await page.close()
