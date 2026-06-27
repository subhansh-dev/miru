"""
Simple HTTP server for Miru's character viewer.
Serves static files + /mood endpoint + /send_message endpoint.
"""
import http.server
import json
import os
import sys
from pathlib import Path

VIEWER_DIR = Path(__file__).parent / "character_viewer"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5678
USER_MSG_FILE = VIEWER_DIR / "user_message.json"

class MiruHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(VIEWER_DIR), **kwargs)

    def do_GET(self):
        if self.path == "/mood":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            bridge = VIEWER_DIR / "mood_bridge.json"
            try:
                self.wfile.write(bridge.read_bytes())
            except Exception:
                self.wfile.write(json.dumps({
                    "mood": "loving",
                    "speech": "Hmm? Oh! You're here~",
                    "speaking": False,
                    "timestamp": 0
                }).encode())
            return
        super().do_GET()

    def do_POST(self):
        if self.path == "/send_message":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length)
            try:
                data = json.loads(body)
                msg = data.get("message", "")
                if msg:
                    USER_MSG_FILE.write_text(json.dumps({
                        "message": msg,
                        "timestamp": __import__("time").time()
                    }))
                    print(f"[Miru Viewer] User message: {msg}")
            except Exception as e:
                print(f"[Miru Viewer] Error: {e}")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
            return

        self.send_response(404)
        self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def log_message(self, *_):
        pass

if __name__ == "__main__":
    os.chdir(str(VIEWER_DIR))
    httpd = http.server.HTTPServer(("127.0.0.1", PORT), MiruHandler)
    print(f"[Miru Viewer] Serving on http://127.0.0.1:{PORT}")
    httpd.serve_forever()
