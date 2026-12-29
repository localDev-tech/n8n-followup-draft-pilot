import concurrent.futures
from pathlib import Path
import tempfile
import unittest

from pilot import Store

class SelectedSlotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "test.db")
        self.first = "2099-01-01T14:00:00Z"
        self.second = "2099-01-01T15:00:00Z"
        self.store.add_slot(self.first)
        self.store.add_slot(self.second)
        for key in ("a", "b"):
            self.store.ingest({"id": key, "source": "form", "consent": True, "qualified": True})

    def test_select_and_repeat(self):
        result = self.store.approve("a", self.second)
        self.assertIn("15:00", result["slot"])
        self.assertEqual(result, self.store.approve("a", self.second))
        with self.assertRaises(ValueError):
            self.store.approve("a", self.first)
        with self.assertRaises(ValueError):
            self.store.approve("b", self.second)
        self.assertIn("14:00", self.store.approve("b", self.first)["slot"])

    def test_concurrent_selection_cannot_double_book(self):
        def reserve(key):
            try:
                self.store.approve(key, self.first)
                return True
            except ValueError:
                return False
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(reserve, ("a", "b"))), 1)

    def test_cancel_releases_selected_slot(self):
        self.store.approve("a", self.second)
        self.store.cancel("a", "opt_out")
        self.assertIn("15:00", self.store.approve("b", self.second)["slot"])

if __name__ == "__main__":
    unittest.main()
