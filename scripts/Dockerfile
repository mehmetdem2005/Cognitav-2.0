FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY blender_mcp_http.py .
EXPOSE 9878
CMD ["python", "blender_mcp_http.py"]
