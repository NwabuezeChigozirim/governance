"""A tiny page for the shared list: python server.py [port] [list file]"""

from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sys
from urllib.parse import parse_qs

from list_store import ListStore

MAX_BODY = 10_000

PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Shopping list</title>
<style>
body {{ font: 18px system-ui, sans-serif; max-width: 26rem; margin: 2rem auto; padding: 0 1rem; }}
input, button {{ font: inherit; padding: .4rem .6rem; }}
li {{ padding: .3rem 0; }}
</style>
<h1>Shopping list</h1>
<form method="post" action="/">
<input name="item" aria-label="Item" placeholder="Add an item" required>
<button>Add</button>
</form>
<ul>{items}</ul>
</html>
"""


def make_server(store, port=0):
    """A server for this list on this computer only. Port 0 picks a free one."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/":
                self.send_error(404)
                return
            items = "".join(f"<li>{escape(name)}</li>" for name in store.items())
            body = PAGE.format(items=items).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if self.path != "/":
                self.send_error(404)
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                self.send_error(400)
                return
            form = parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
            try:
                store.add(form.get("item", [""])[0])
            except ValueError as exc:
                self.send_error(400, str(exc))
                return
            # Send the browser back to the list, so a reload doesn't add the item twice.
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    path = sys.argv[2] if len(sys.argv) > 2 else "list.db"
    with make_server(ListStore(path), port) as server:
        print(f"Shopping list on http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
