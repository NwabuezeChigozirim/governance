"""The household's one shared list, kept in a SQLite file.""" # edited after the proof

from contextlib import closing
import sqlite3


class ListStore:
    """Opens the file afresh for each call, so any thread or process sees the same list."""

    def __init__(self, path):
        self.path = str(path)
        with closing(self._connect()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")

    def _connect(self):
        return sqlite3.connect(self.path)

    def add(self, name):
        """Store an item and return its name as stored. A blank name raises ValueError."""
        name = name.strip()
        if not name:
            raise ValueError("an item needs a name")
        with closing(self._connect()) as db, db:
            db.execute("INSERT INTO items (name) VALUES (?)", (name,))
        return name

    def items(self):
        """Every item's name, in the order they were added."""
        with closing(self._connect()) as db:
            return [row[0] for row in db.execute("SELECT name FROM items ORDER BY id")]
