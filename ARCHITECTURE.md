# Architecture

- React: Genie chat, tool trace, cart and order tracking UI.
- FastAPI commerce backend: authentication, profiles, search, menus, cart, checkout and order lifecycle.
- PostgreSQL: users, restaurants, dishes, carts, orders and confirmation records.
- MCP server: authenticated tools calling the commerce service; remote Streamable HTTP at `/mcp`.
- Agent: Gemini tool-calling workflow; conversation state and explicit user approval before order placement.

Safety invariants belong in backend code: per-user data isolation, diet/allergen checks, closed-restaurant rejection, budget confirmation and one-time expiring confirmation IDs bound to a cart fingerprint.
