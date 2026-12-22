from pathlib import Path
import tempfile
import threading
import unittest
from urllib.parse import urlencode
from urllib.request import ProxyHandler, build_opener

from list_store import ListStore
from server import make_server


class AddItemTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "list.db"
        self.server = make_server(ListStore(self.path))
        self.addCleanup(self.server.server_close)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}/"

    def browser(self):
        """A separate web client that talks straight to the test server."""
        return build_opener(ProxyHandler({}))

    def page(self, browser):
        with browser.open(self.url, timeout=10) as response:
            return response.read().decode("utf-8")

    def add(self, browser, name):
        with browser.open(self.url, urlencode({"item": name}).encode(), timeout=10) as response:
            return response.read().decode("utf-8")

    def test_adding_an_item_stores_it_and_shows_it(self):
        shown = self.add(self.browser(), "milk & <eggs>")
        self.assertIn("<li>milk &amp; &lt;eggs&gt;</li>", shown)
        # A new store on the same file has it too, so it was saved and not just displayed.
        self.assertEqual(ListStore(self.path).items(), ["milk & <eggs>"])

    def test_two_browsers_see_the_same_list(self):
        first, second = self.browser(), self.browser()
        self.assertNotIn("<li>", self.page(second))
        self.add(first, "milk")
        self.assertIn("<ul><li>milk</li></ul>", self.page(second))
        self.add(second, "bread")
        self.assertIn("<ul><li>milk</li><li>bread</li></ul>", self.page(first))


if __name__ == "__main__":
    unittest.main()
