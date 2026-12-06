"""
Mezos Academy - landing page server.

- Serves index.html (the logo is embedded inside it)
- Receives the form on POST /api/register and forwards it to a Telegram bot
- Uses only the Python standard library (no pip install needed)

Local run:  python server.py   ->   http://localhost:8000
On Render:  set BOT_TOKEN and CHAT_ID in the Environment tab (no need to edit this file).
"""

import json
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

# ====================== TELEGRAM SETTINGS ======================
# Read from environment variables first (Render). For local tests you can
# replace the text after the comma with your real values.
BOT_TOKEN = os.environ.get("BOT_TOKEN", "PUT_YOUR_BOT_TOKEN_HERE")
CHAT_ID = os.environ.get("CHAT_ID", "PUT_YOUR_CHAT_ID_HERE")
# ===============================================================

PORT = int(os.environ.get("PORT", 8000))  # Render sets PORT automatically
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def send_to_telegram(text):
    """Send a plain text message to the configured chat."""
    url = f"https://api.telegram.org/bot{BOT_TOKEN.strip()}/sendMessage"
    data = json.dumps({"chat_id": CHAT_ID.strip(), "text": text}).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status == 200
    except urllib.error.HTTPError as exc:
        # Print Telegram's own explanation (the "description" field) to the logs
        body = exc.read().decode("utf-8", "replace")
        print("Telegram answered", exc.code, body, flush=True)
        raise


def clean(value, limit=100):
    """Convert to a short single-line string."""
    return str(value or "").replace("\n", " ").strip()[:limit]


class Handler(BaseHTTPRequestHandler):
    def _cors(self):
        # Allows the page to call this server even if it is hosted on another domain
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")

    def _json(self, code, body):
        raw = json.dumps(body).encode("utf-8")
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_HEAD(self):
        # Render and uptime checkers sometimes use HEAD
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            self._json(200, {"ok": True})
            return
        if path not in ("/", "/index.html"):
            self.send_error(404)
            return
        try:
            with open(os.path.join(BASE_DIR, "index.html"), "rb") as f:
                content = f.read()
        except FileNotFoundError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self):
        if self.path != "/api/register":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length > 10_000:
                raise ValueError("payload too large")
            data = json.loads(self.rfile.read(length))
        except Exception:
            self._json(400, {"ok": False, "error": "bad request"})
            return

        nom = clean(data.get("nom"))
        prenom = clean(data.get("prenom"))
        tel = clean(data.get("tel"), 25)
        bac = clean(data.get("bac"), 10)
        formation = clean(data.get("formation"))

        # Basic server-side check (the page already validates too)
        if not (nom and prenom and tel and bac and formation):
            self._json(400, {"ok": False, "error": "missing fields"})
            return

        message = (
            "Nouvelle inscription - Mezos Academy\n\n"
            f"Nom: {nom}\n"
            f"Prenom: {prenom}\n"
            f"Telephone: {tel}\n"
            f"Baccalaureat: {bac}\n"
            f"Formation: {formation}"
        )

        try:
            send_to_telegram(message)
        except Exception as exc:
            print("Telegram error:", exc)
            self._json(502, {"ok": False, "error": "telegram failed"})
            return

        self._json(200, {"ok": True})


if __name__ == "__main__":
    # Safe startup check: shows which values Render really loaded (the secret part is never printed)
    bot_id = BOT_TOKEN.strip().split(":")[0]
    print(f"Bot id (part before ':'): {bot_id}", flush=True)
    print(f"Token length: {len(BOT_TOKEN.strip())}", flush=True)
    print(f"Chat id: {CHAT_ID.strip()}", flush=True)
    print(f"Server running on port {PORT}", flush=True)
    HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
