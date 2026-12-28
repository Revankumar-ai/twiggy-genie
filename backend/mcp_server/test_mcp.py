
import asyncio
import os
import subprocess
import sys

from pathlib import Path
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

import os

MCP_URL = os.getenv(
    "MCP_URL",
    "http://127.0.0.1:8001/mcp"
)


async def main():

    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        print("Customer token not found!")
        return

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        MCP_URL,
        headers=headers,
    ) as (read_stream, write_stream, _):

        async with ClientSession(read_stream, write_stream) as session:

            await session.initialize()

            print("\nMCP connection successful!")

            # Test 1: Search Restaurants
            print("\n========== SEARCH RESTAURANTS ==========")

            search_result = await session.call_tool(
                "search_restaurants",
                arguments={
                    "cuisine": "South Indian",
                    "min_rating": 0,
                    "is_open": True
                }
            )

            print(search_result)

            if search_result.isError:
                print("Restaurant search failed.")
                return

            # Test 2: Get Menu
            print("\n========== GET RESTAURANT MENU ==========")

            menu_result = await session.call_tool(
                "get_menu",
                arguments={
                    "restaurant_id": "R058"
                }
            )

            print(menu_result)

            if menu_result.isError:
                print("Menu retrieval failed.")
                return

            # Test 3: View Cart (read-only)
            print("\n========== VIEW CART ==========")

            cart_result = await session.call_tool(
                "view_cart",
                arguments={}
            )

            print(cart_result)

            if cart_result.isError:
                print("Cart retrieval failed.")
                return

            print("\n========== SECURITY TESTS ==========")

            backend_dir = Path(__file__).resolve().parent.parent
            security_test_file = backend_dir / "test_order_security.py"

            if not security_test_file.exists():
                print("Security test file not found.")
                return

            result = subprocess.run(
                [sys.executable, str(security_test_file)],
                cwd=str(backend_dir),
                capture_output=True,
                text=True
            )

            print(result.stdout)

            if result.stderr:
                print(result.stderr)

            if result.returncode != 0:
                print("Security tests failed.")
                return

            print("\nSecurity tests completed successfully.")

            # Never call order-writing operations from this test script
            print("\n========== ORDER OPERATIONS ==========")
            print("Add to cart: SKIPPED")
            print("Update quantity: SKIPPED")
            print("Preview order: SKIPPED")
            print("Place order: SKIPPED")
            print("Track order: SKIPPED")
            print("Cancel order: SKIPPED")

            print("\n========== TESTS COMPLETED ==========")


if __name__ == "__main__":
    asyncio.run(main())
