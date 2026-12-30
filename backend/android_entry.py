"""
Starting point when the software runs inside the Android app.

On a PC `run.py` starts the server and blocks until Ctrl + C. A phone cannot
work that way: the screen has to appear straight away, so here the server is
put on a background thread and this module simply reports the address once it
is listening. Nothing else about the software changes - the same routes, the
same database, the same screens.
"""
import os
import threading

_lock = threading.Lock()
_state = {"port": 0, "thread": None, "error": ""}


def start(data_dir, web_dir, first_port=8000):
    """
    Start the server once and return the address the screen should open.

    `data_dir` is the app's own private folder, which is the only place a
    phone lets it write; `web_dir` holds the screens, unpacked from the app.
    Called again later it does nothing and returns the same address.
    """
    with _lock:
        if _state["port"]:
            return f"http://127.0.0.1:{_state['port']}/"

        os.environ["GROCERYPOS_DATA_DIR"] = str(data_dir)
        os.environ["GROCERYPOS_WEB_DIR"] = str(web_dir)

        # Imported only now, so the folders above are already in place.
        from http.server import ThreadingHTTPServer

        from backend import config, database as db, server as srv

        config.DATA_DIR = str(data_dir)
        config.WEB_DIR = str(web_dir)
        config.DB_PATH = os.path.join(config.DATA_DIR, "grocerypos.db")
        config.LICENSE_FILE = os.path.join(config.DATA_DIR, "license.key")
        config.BACKUP_DIR = os.path.join(config.DATA_DIR, "backups")

        os.makedirs(config.DATA_DIR, exist_ok=True)
        os.makedirs(config.BACKUP_DIR, exist_ok=True)
        db.init_db()

        httpd = None
        why = None
        for attempt in range(20):
            try:
                httpd = ThreadingHTTPServer(("127.0.0.1", first_port + attempt),
                                            srv.Handler)
                _state["port"] = first_port + attempt
                break
            except OSError as problem:
                why = problem
                continue
        if httpd is None:
            # Keep the reason. Android refuses to open any socket at all,
            # even one to the phone itself, unless the app holds the INTERNET
            # permission - and the refusal looks just like a busy port.
            _state["error"] = (
                "The software could not open a door for the screen to talk "
                "through.\n\nPorts {0} to {1} were all refused.\n\n{2}"
            ).format(first_port, first_port + 19,
                     f"{type(why).__name__}: {why}" if why else "No reason given.")
            return ""

        thread = threading.Thread(target=httpd.serve_forever,
                                  name="grocerypos-server", daemon=True)
        thread.start()
        _state["thread"] = thread
        return f"http://127.0.0.1:{_state['port']}/"


def address():
    """The address the server is listening on, or an empty string."""
    return f"http://127.0.0.1:{_state['port']}/" if _state["port"] else ""


def last_error():
    return _state["error"]
