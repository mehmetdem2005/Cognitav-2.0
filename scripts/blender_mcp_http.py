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
async def execute_tools_safe(steps: list[dict], timeout: int = 180) -> str:
    """
    Çoklu adımı güvenli çalıştır. Her adım: {"tool_name": ..., "code": ...}.
    Önce hepsini doğrular, sonra sırayla çalıştırır. Hata olursa durur.
    """
    if not steps:
        return "ERROR: steps boş."
    catalog = await _load_catalog()
    # 1) Doğrulama
    for i, s in enumerate(steps):
        if s.get("tool_name") not in catalog:
            return f"ERROR step {i}: bilinmeyen araç '{s.get('tool_name')}'"
        if not s.get("code", "").strip():
            return f"ERROR step {i}: code boş."
    # 2) Sıralı çalıştırma
    results = []
    for i, s in enumerate(steps):
        async with httpx.AsyncClient(timeout=timeout + 15) as c:
            r = await c.post(
                f"{BLENDER_URL}/tools/{s['tool_name']}",
                json={"code": s["code"], "timeout": timeout},
            )
        if r.status_code >= 400:
            return f"ABORTED at step {i} ({s['tool_name']}): {r.text[:400]}"
        results.append({"step": i, "tool": s["tool_name"], "ok": True})
    return str({"completed": len(results), "results": results})


if __name__ == "__main__":
    # streamable-http transport — LibreChat doğrudan buraya bağlanır
    mcp.run(transport="streamable-http", host="0.0.0.0", port=PORT)
