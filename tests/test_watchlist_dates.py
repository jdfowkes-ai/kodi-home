import importlib.util
import pathlib
import sys
import types
import unittest
from datetime import date

for name in ("xbmcaddon", "xbmcvfs"):
    sys.modules.setdefault(name, types.ModuleType(name))
path = pathlib.Path(__file__).resolve().parents[1] / "addon/resources/lib/kodihome/store.py"
spec = importlib.util.spec_from_file_location("watchlist_store", path)
store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store)

class WatchlistDates(unittest.TestCase):
    def test_confirmed_dates(self):
        for value in ("2026-11-29", "2026-11-29T00:00:00", "29/11/2026", "11/29/2026", "29 November 2026"):
            with self.subTest(value=value):
                self.assertEqual(store._release_date_value(value), date(2026, 11, 29))

    def test_unknown_dates(self):
        for value in ("05/12/2026", "2026", "", "2026-02-30", "2026-11-299"):
            with self.subTest(value=value):
                self.assertIsNone(store._release_date_value(value))

if __name__ == "__main__":
    unittest.main()
