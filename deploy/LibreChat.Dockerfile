FROM ghcr.io/danny-avila/librechat-dev:latest
COPY config/librechat.render.yaml /app/librechat.yaml
COPY config/mcp-config.json /app/mcp.json
ENV CONFIG_PATH=/app/librechat.yaml
