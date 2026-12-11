"""
Blender MCP Adapter v2 — search + execute architecture.
3 MCP tools: search_tools, execute_tool, execute_tools_safe.
Backed by blender-mcp REST API.
"""
import os
import httpx
from mcp.server.fastmcp import FastMCP

BLENDER_URL = os.environ.get("BLENDER_MCP_URL", "http://blender-mcp:9876")
PORT = int(os.environ.get("MCP_ADAPTER_PORT", 9878))

# stateless_http=True → her istek bağımsız, oturum çakışması yok
mcp = FastMCP("blender-studio-adapter", stateless_http=True)

# Araç kataloğu (REST sunucusundan bir kez çekilir, bellekte tutulur)
_TOOLS: dict[str, dict] = {}

async def _load_catalog() -> dict:
    global _TOOLS
    if _TOOLS:
        return _TOOLS
    async with httpx.AsyncClient(timeout=10) as c:
        r = await c.get(f"{BLENDER_URL}/tools/list")
        r.raise_for_status()
        for t in r.json().get("tools", []):
            _TOOLS[t["name"]] = t
    return _TOOLS


@mcp.tool()
async def search_tools(query: str) -> str:
    """Doğal dilde araç ara. Örn: 'render', 'materyal', 'sahne temizle'."""
    catalog = await _load_catalog()
    q = query.lower()
    hits = [
        {"name": n, "description": t.get("description", "")}
        for n, t in catalog.items()
        if q in n.lower() or q in t.get("description", "").lower()
    ]
    return str(hits or [{"hint": "Eşleşme yok. Farklı bir kelime dene."}])


@mcp.tool()
async def execute_tool(tool_name: str, code: str, timeout: int = 120) -> str:
    """Tek bir aracı çalıştır. tool_name: search_tools ile bulunmalı."""
    async with httpx.AsyncClient(timeout=timeout + 15) as c:
        r = await c.post(
            f"{BLENDER_URL}/tools/{tool_name}",
            json={"code": code, "timeout": timeout},
        )
        if r.status_code >= 400:
            return f"ERROR {r.status_code}: {r.text[:500]}"
        return r.text


@mcp.tool()
async def execute_tools_safe(steps: list[dict], timeout: int = 300) -> str:
    """
    Çoklu adımı tek Blender sürecinde checkpoint/rollback ile çalıştır.
    Her adım: {"tool_name": str, "code": str}.
    Hata halinde son başarılı adımın checkpoint'ine döner ve durur.
    """
    if not steps:
        return "ERROR: steps boş."

    catalog = await _load_catalog()
    for i, step in enumerate(steps):
        if not isinstance(step, dict):
            return f"ERROR step {i}: adım bir nesne olmalı."
        tool_name = step.get("tool_name")
        code = step.get("code")
        if tool_name not in catalog:
            return f"ERROR step {i}: bilinmeyen araç '{tool_name}'"
        if not isinstance(code, str) or not code.strip():
            return f"ERROR step {i}: code boş veya metin değil."

    timeout = max(1, min(int(timeout), 1800))
    try:
        async with httpx.AsyncClient(timeout=timeout + 30) as client:
            response = await client.post(
                f"{BLENDER_URL}/tools/execute_safe",
                json={"steps": steps, "timeout": timeout},
            )
        if response.status_code >= 400:
            return f"HTTP {response.status_code}: {response.text[:1000]}"
        return response.text
    except httpx.TimeoutException:
        return f"ERROR: Blender işlemi {timeout} saniyelik zaman aşımını aştı."
    except httpx.HTTPError as exc:
        return f"ERROR: Blender REST bağlantısı başarısız: {exc}"



if __name__ == "__main__":
    # streamable-http transport — LibreChat doğrudan buraya bağlanır
    mcp.run(transport="streamable-http", host="0.0.0.0", port=PORT)
