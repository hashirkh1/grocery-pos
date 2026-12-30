"""
HTTP server.

A small application server built on Python's built-in `http.server`.
No Flask / Django / FastAPI - the standard library only.
"""
import json
import mimetypes
import os
import posixpath
import sys
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import auth, config, database as db
from . import routes  # noqa: F401  (importing registers every route)
from .router import ApiError, Ctx, dispatch

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")

MAX_BODY = 8 * 1024 * 1024  # 8 MB


class Handler(BaseHTTPRequestHandler):
    server_version = f"{config.APP_NAME}/{config.APP_VERSION}"
    protocol_version = "HTTP/1.1"

    # ---- logging ----------------------------------------------------------
    def log_message(self, fmt, *args):
        if os.environ.get("POS_VERBOSE"):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def log_error(self, fmt, *args):
        pass

    # ---- verbs ------------------------------------------------------------
    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_HEAD(self):
        self._handle("GET", head_only=True)

    # ---- core -------------------------------------------------------------
    def _handle(self, method, head_only=False):
        try:
            parsed = urllib.parse.urlsplit(self.path)
            path = urllib.parse.unquote(parsed.path)
            if path.startswith("/data/"):
                self._handle_api(method, path, parsed.query)
            else:
                self._serve_static(path, head_only=head_only)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception:
            traceback.print_exc()
            try:
                self._send_json({"error": "An internal server error occurred."}, 500)
            except Exception:
                pass

    # ---- API --------------------------------------------------------------
    def _handle_api(self, method, path, query):
        db.init_db()

        params = {
            k: v[0] for k, v in urllib.parse.parse_qs(query, keep_blank_values=True).items()
        }
        body = {}
        if method == "POST":
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length > MAX_BODY:
                return self._send_json({"error": "The request is too large."}, 413)
            if length:
                raw = self.rfile.read(length)
                ctype = (self.headers.get("Content-Type") or "").lower()
                try:
                    if "application/json" in ctype:
                        body = json.loads(raw.decode("utf-8") or "{}")
                    else:
                        body = {
                            k: v[0] for k, v in urllib.parse.parse_qs(
                                raw.decode("utf-8"), keep_blank_values=True
                            ).items()
                        }
                except (ValueError, UnicodeDecodeError):
                    return self._send_json({"error": "The request body is not valid."}, 400)
                if not isinstance(body, dict):
                    return self._send_json({"error": "The request body is not valid."}, 400)

        token = self._token(params)
        user = auth.user_from_token(token)
        ctx = Ctx(user, body, params, token, self.client_address[0], method, path)

        try:
            result = dispatch(method, path, ctx)
            if result is None:
                result = {"ok": True}
            self._send_json(result, 200)
        except ApiError as exc:
            self._send_json({"error": exc.message}, exc.status)
        except auth.AuthError as exc:
            self._send_json({"error": str(exc), "auth": False}, 401)
        except auth.PermissionError_ as exc:
            self._send_json({"error": str(exc)}, 403)
        except Exception:
            traceback.print_exc()
            self._send_json(
                {"error": "The operation could not be completed. Check the server log."}, 500
            )

    def _token(self, params):
        header = self.headers.get("Authorization") or ""
        if header.lower().startswith("bearer "):
            return header[7:].strip()
        return params.get("token", "")

    def _send_json(self, payload, status=200):
        raw = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    # ---- static files -----------------------------------------------------
    def _serve_static(self, path, head_only=False):
        if path in ("/", ""):
            path = "/index.html"

        # Guard against path traversal
        clean = posixpath.normpath(path).lstrip("/")
        if clean.startswith("..") or os.path.isabs(clean):
            return self._send_error_page(403, "Access denied.")

        full = os.path.join(config.WEB_DIR, *clean.split("/"))
        real_root = os.path.realpath(config.WEB_DIR)
        real_file = os.path.realpath(full)
        if not real_file.startswith(real_root):
            return self._send_error_page(403, "Access denied.")
        if not os.path.isfile(real_file):
            return self._send_error_page(404, "Page not found.")

        ctype, _ = mimetypes.guess_type(real_file)
        ctype = ctype or "application/octet-stream"
        if ctype.startswith("text/") or ctype in (
            "application/javascript", "application/json", "image/svg+xml"
        ):
            ctype += "; charset=utf-8"

        try:
            with open(real_file, "rb") as fh:
                data = fh.read()
        except OSError:
            return self._send_error_page(500, "The file could not be read.")

        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if not head_only:
            self.wfile.write(data)

    def _send_error_page(self, status, message):
        html = (
            "<!DOCTYPE html><html><head><meta charset='utf-8'>"
            f"<title>{status}</title></head>"
            "<body style=\"font-family:system-ui;padding:60px;text-align:center;"
            "background:#f1f5f9;color:#0f172a\">"
            f"<h1 style='font-size:64px;margin:0'>{status}</h1>"
            f"<p style='font-size:18px'>{message}</p>"
            "<p><a href='/' style='color:#2563eb'>Back to home</a></p>"
            "</body></html>"
        ).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)


def _fill_demo_shop_if_asked():
    """
    Put a shop's worth of trading in, for a copy meant only to be shown.

    Set GROCERYPOS_DEMO=1 and a shop that has never traded fills itself the
    first time it starts: products, two months of sales, returns, purchases
    and the widow list. A shop with anything in it already is left alone, so
    this can never touch a real one.
    """
    if not os.environ.get("GROCERYPOS_DEMO"):
        return
    try:
        if db.query("SELECT COUNT(*) AS n FROM products", one=True)["n"]:
            return
        admin = db.query("SELECT id FROM users WHERE username = 'admin'", one=True)
        if not admin:
            return
        from . import demodata
        counts = demodata.build(admin["id"])
        print(f"  Demo shop   : {counts}")
    except Exception as problem:            # a demo must never stop the start
        print(f"  Demo shop   : could not be filled ({problem})")


def run(host=None, port=None, open_browser=True):
    host = host or config.HOST
    port = int(port or config.PORT)

    os.makedirs(config.DATA_DIR, exist_ok=True)
    db.init_db()
    _fill_demo_shop_if_asked()

    for attempt in range(10):
        try:
            httpd = ThreadingHTTPServer((host, port + attempt), Handler)
            port = port + attempt
            break
        except OSError:
            continue
    else:
        print(f"[X] Ports {port}..{port + 9} are all busy. Try another port.")
        return 1

    url = f"http://{host}:{port}/"
    settings = db.get_settings()
    line = "=" * 62
    print(line)
    print(f"  {config.APP_TITLE}  v{config.APP_VERSION}")
    print(line)
    print(f"  Shop      : {settings['shop_name']}")
    print(f"  Address   : {settings['shop_address']}")
    print(f"  URL       : {url}")
    print(f"  Database  : {config.DB_PATH}")
    print(line)
    print("  The server is running. Press Ctrl + C to stop it.")
    print(line)

    if open_browser:
        try:
            import webbrowser
            import threading
            threading.Timer(1.0, lambda: webbrowser.open(url)).start()
        except Exception:
            pass

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n  Server stopped. Thank you!")
    finally:
        httpd.server_close()
    return 0
