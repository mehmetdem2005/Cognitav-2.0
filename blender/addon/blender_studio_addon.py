bl_info = {
    "name": "Blender Studio Bridge",
    "author": "blender-ai-studio",
    "version": (1, 0, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > Studio",
    "description": "MCP sunucusuyla köprü; canlı oturumda komut alır",
    "category": "Development",
}

import bpy, threading, json, queue
from http.server import BaseHTTPRequestHandler, HTTPServer

_cmd_queue: "queue.Queue[dict]" = queue.Queue()

class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        _cmd_queue.put(body)
        self.send_response(200); self.end_headers()
        self.wfile.write(b'{"queued":true}')
    def log_message(self, *a):  # sessiz
        pass

def _server():
    HTTPServer(("127.0.0.1", 9877), _Handler).serve_forever()

def _pump():
    try:
        while True:
            cmd = _cmd_queue.get_nowait()
            code = cmd.get("code", "")
            try:
                exec(compile(code, "<mcp>", "exec"), {"bpy": bpy})
                print("[studio] command ok")
            except Exception as e:
                print(f"[studio] error: {e}")
    except queue.Empty:
        pass
    return 0.2  # saniye; timer yeniden kurulur

def register():
    threading.Thread(target=_server, daemon=True).start()
    bpy.app.timers.register(_pump, first_interval=0.5, persistent=True)

def unregister():
    try:
        bpy.app.timers.unregister(_pump)
    except Exception:
        pass
