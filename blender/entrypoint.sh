#!/usr/bin/env bash
set -euo pipefail

echo "[blender-mcp] Starting..."
echo "[blender-mcp] Blender: $(blender --version | head -1)"

# Xvfb başlat (bazı bpy.ops çağrıları GUI context ister)
Xvfb :99 -screen 0 1920x1080x24 &
export DISPLAY=:99
sleep 1

# MCP sunucusunu başlat
exec python3 /app/mcp_server.py
