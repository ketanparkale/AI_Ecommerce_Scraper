import asyncio
import os

from playwright.async_api import async_playwright

from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
async def main():
    ws_url = os.environ.get("BRIGHT_DATA_BROWSER")

    if not ws_url:
        raise RuntimeError("BRIGHT_DATA_BROWSER is not configured")

    playwright = await async_playwright().start()
    browser = None

    try:
        print("Connecting to Bright Data...")

        browser = await playwright.chromium.connect_over_cdp(
            ws_url,
            timeout=60_000,
        )

        print("Connected successfully!")

        page = await browser.new_page()
        await page.goto(
            "https://example.com",
            wait_until="domcontentloaded",
            timeout=60_000,
        )

        print("Page title:", await page.title())

    except Exception as exc:
        # Avoid printing the WebSocket URL because it contains credentials.
        print("Connection failed:", type(exc).__name__)
        print("Error:", str(exc).replace(ws_url, "[REDACTED_URL]"))

    finally:
        if browser:
            await browser.close()

        await playwright.stop()


if __name__ == "__main__":
    asyncio.run(main())