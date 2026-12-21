"""Small standard-library HTTP server for browser-based viewers."""
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread


class WebViewerServer:
    def __init__(self, host, port):
        self.host = host
        self.static_root = Path(__file__).parent.parent / "web_viewer"
        parent = self

        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=str(parent.static_root), **kwargs)

            def do_GET(self):
                routes = {
                    "/api/mission": lambda: parent.host.observer_mission(),
                    "/api/state": lambda: parent.host.observer_state(),
                    "/api/events": lambda: parent.host.observer_events(),
                    "/api/timing": lambda: parent.host.observer_timing(),
                }
                response = routes.get(self.path)
                if response:
                    payload = json.dumps(response(), separators=(",", ":")).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                super().do_GET()

            def log_message(self, _format, *_args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)

    @property
    def port(self):
        return self.server.server_address[1]

    def start(self):
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
