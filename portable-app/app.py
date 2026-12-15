import json
import os
import socket
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HOST = "0.0.0.0"
PORT = 8765

lock = threading.Lock()
rooms = {}  # room -> {"next": int, "messages": [(id, data)]}
MAX_MESSAGES = 200

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def ensure_room(room):
    if room not in rooms:
        rooms[room] = {"next": 1, "messages": []}
    return rooms[room]

class Handler(SimpleHTTPRequestHandler):
    def _send_json(self, code, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/publish":
            qs = parse_qs(parsed.query)
            room = (qs.get("room", ["default"])[0] or "default").strip()
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
            except Exception:
                self._send_json(400, {"ok": False, "error": "invalid json"})
                return
            with lock:
                r = ensure_room(room)
                msg_id = r["next"]
                r["next"] += 1
                r["messages"].append((msg_id, payload))
                if len(r["messages"]) > MAX_MESSAGES:
                    r["messages"] = r["messages"][-MAX_MESSAGES:]
            self._send_json(200, {"ok": True, "id": msg_id})
            return
        self._send_json(404, {"ok": False, "error": "not found"})

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/poll":
            qs = parse_qs(parsed.query)
            room = (qs.get("room", ["default"])[0] or "default").strip()
            since_raw = (qs.get("since", ["0"])[0] or "0").strip()
            try:
                since = int(since_raw)
            except Exception:
                since = 0
            with lock:
                r = ensure_room(room)
                items = [{"id": mid, "data": data} for mid, data in r["messages"] if mid > since]
                last_id = r["next"] - 1
            self._send_json(200, {"ok": True, "messages": items, "lastId": last_id})
            return

        if parsed.path == "/api/info":
            self._send_json(200, {"ok": True, "ip": get_local_ip(), "port": PORT})
            return

        return super().do_GET()

    def log_message(self, fmt, *args):
        # quieter
        pass

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    ip = get_local_ip()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print("")
    print("=======================================")
    print("  Gacha Overlay - Servidor local")
    print("=======================================")
    print(f"  PC (este equipo): http://localhost:{PORT}/control.html")
    print(f"  Overlay (OBS):    http://localhost:{PORT}/overlay.html")
    print("")
    print(f"  Desde otra PC en la misma red:")
    print(f"  Control:  http://{ip}:{PORT}/control.html")
    print(f"  Overlay:  http://{ip}:{PORT}/overlay.html")
    print("")
    print("  Si es por internet (Chile/Mexico), usen")
    print("  Tailscale o Hamachi y pongan la IP de esa VPN.")
    print("=======================================")
    print("  Deja esta ventana abierta.")
    print("  Para cerrar: Ctrl+C")
    print("")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
