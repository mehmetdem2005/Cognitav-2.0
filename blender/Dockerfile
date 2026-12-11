FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive \
    BLENDER_VERSION=4.2.0 \
    BLENDER_HOME=/opt/blender \
    MCP_PORT=9876 \
    PYTHONUNBUFFERED=1

# Sistem bağımlılıkları
RUN apt-get update && apt-get install -y --no-install-recommends \
    wget xz-utils xvfb \
    libxi6 libgconf-2-4 libxrender1 libxxf86vm1 libxfixes3 \
    libgl1 libglu1-mesa libsm6 libice6 \
    python3 python3-pip python3-venv \
    git curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Blender indir
RUN wget -q https://download.blender.org/release/Blender4.2/blender-${BLENDER_VERSION}-linux-x64.tar.xz \
    && mkdir -p ${BLENDER_HOME} \
    && tar -xf blender-${BLENDER_VERSION}-linux-x64.tar.xz -C ${BLENDER_HOME} --strip-components=1 \
    && rm blender-${BLENDER_VERSION}-linux-x64.tar.xz \
    && ln -s ${BLENDER_HOME}/blender /usr/local/bin/blender

# Python bağımlılıkları
COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir -r /tmp/requirements.txt

# MCP sunucusu ve addon
WORKDIR /app
COPY mcp_server.py safe_executor.py entrypoint.sh /app/
COPY addon/ /app/addon/
RUN chmod +x /app/entrypoint.sh

# Blender template sahnesi (opsiyonel)
COPY template.blend /workspace/template.blend

EXPOSE ${MCP_PORT}

ENTRYPOINT ["/app/entrypoint.sh"]
