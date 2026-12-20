import sqlite3
import tempfile
import unittest
from pathlib import Path
from build import build, ROOT


class PipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.dest = Path(cls.temp.name)
        cls.report = build(cls.dest)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_seeded_regression(self):
        self.assertEqual(self.report["summary"], {
            "created": 14801, "completed": 14129, "late_orders": 2078,
            "cancelled": 672, "late_pct": 14.71, "cancelled_pct": 4.54,
        })
        top = self.report["hub_period"][0]
        self.assertEqual((top["hub_name"], top["period"], top["late_orders"]), ("Север", "17–20", 939))
        self.assertEqual(len(self.report["hours"]), 48)

    def test_real_files(self):
        for name in ("hub_period.csv", "hours.csv", "days.csv", "metrics.json", "dashboard.html", "orders.sqlite3"):
            self.assertGreater((self.dest / name).stat().st_size, 50)
        with sqlite3.connect(self.dest / "orders.sqlite3") as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM orders").fetchone()[0], 14801)

    def test_exact_promise_and_cancelled(self):
        with sqlite3.connect(":memory:") as db:
            db.executescript((ROOT / "sql/schema.sql").read_text(encoding="utf-8"))
            db.execute("INSERT INTO hubs VALUES ('t','Test')")
            cases = [(1,"2026-09-10 18:44:00","ready"),(2,"2026-09-10 18:45:00","ready"),
                     (3,"2026-09-10 18:46:00","ready"),(4,None,"cancelled")]
            db.executemany("INSERT INTO orders VALUES (?, 't', '2026-09-10 18:00:00', '2026-09-10 18:45:00', ?, ?)", cases)
            self.assertEqual(db.execute("SELECT is_late FROM order_facts ORDER BY order_id").fetchall(),
                             [(0,), (0,), (1,), (None,)])

    def test_html_contains_payload(self):
        html = (self.dest / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('"late_orders": 2078', html)
        self.assertNotIn("__DATA__", html)


if __name__ == "__main__":
    unittest.main()
