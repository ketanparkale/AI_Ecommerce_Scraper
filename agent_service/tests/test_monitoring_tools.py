from app.clients.product_scraper_client import ProductScraperClient
from app.tools.monitoring_tools import (
    create_price_watch_tool,
    create_size_availability_watch_tool,
    create_pause_watch_tool,
    create_delete_watch_tool,
)


tools = [
    create_price_watch_tool(ProductScraperClient()),
    create_size_availability_watch_tool(ProductScraperClient()),
    create_pause_watch_tool(),
    create_delete_watch_tool(),
]

for tool in tools:
    print(f"\nTool: {tool.name}")
    print(f"Arguments: {tool.args}")