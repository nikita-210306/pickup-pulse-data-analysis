"""Generate deterministic retail pickup orders and calculate reproducible reports."""
from __future__ import annotations
import csv
import json
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HUBS = (("central", "Центр"), ("north", "Север"), ("west", "Запад"), ("south", "Юг"))
START = datetime(2026, 9, 7)
SEED = 2417
DAYS = 28


def orders():
    rng = random.Random(SEED)
    order_id = 0
    for day in range(DAYS):
        for hub_index, (hub_id, _) in enumerate(HUBS):
            for hour in range(10, 22):
                peak = 17 <= hour < 20
                volume = (9, 8, 7, 6)[hub_index] + (6 if peak else 0) + rng.randrange(5)
                for _ in range(volume):
                    order_id += 1
                    placed = START + timedelta(days=day, hours=hour, minutes=rng.randrange(60))
                    promised = placed + timedelta(minutes=45)
                    # Inject a known bottleneck; outcomes are simulated, not measurements.
                    cancel_rate = 0.035 + (0.020 if peak else 0) + (0.025 if hub_id == "north" and peak else 0)
                    if rng.random() < cancel_rate:
                        status, ready = "cancelled", None
                    else:
                        status = "ready"
                        friction = (8 if peak else 0) + (15 if hub_id == "north" and peak else 0)
                        prep = max(6, round(rng.gauss(29 + friction, 10)))
                        ready = (placed + timedelta(minutes=prep)).isoformat(sep=" ")
                    yield (order_id, hub_id, placed.isoformat(sep=" "), promised.isoformat(sep=" "), ready, status)


def query(db, name):
    return [dict(row) for row in db.execute((ROOT / "sql" / (name + ".sql")).read_text(encoding="utf-8"))]


def analyze(db):
    summary = dict(db.execute("""
       SELECT COUNT(*) AS created, COUNT(is_late) AS completed,
              SUM(is_late) AS late_orders, SUM(status = 'cancelled') AS cancelled,
              ROUND(100.0*SUM(is_late)/NULLIF(COUNT(is_late),0),2) AS late_pct,
              ROUND(100.0*SUM(status = 'cancelled')/COUNT(*),2) AS cancelled_pct
       FROM order_facts
    """).fetchone())
    return {
        "summary": summary,
        "hub_period": query(db, "by_hub_period"),
        "days": query(db, "by_day"),
        "hours": query(db, "by_hour"),
    }


def qa(db, report):
    s = report["summary"]
    if s["created"] != s["completed"] + s["cancelled"]:
        raise ValueError("Completed and cancelled do not reconcile to total")
    for group in ("days", "hub_period", "hours"):
        for key in ("created", "completed", "late_orders"):
            if sum(row[key] for row in report[group]) != s[key]:
                raise ValueError(f"{group}.{key} does not reconcile")
    if len(report["days"]) != DAYS or len(report["hub_period"]) != len(HUBS) * 2:
        raise ValueError("Missing daily or hub-period partitions")
    if list(db.execute("PRAGMA foreign_key_check")):
        raise ValueError("Invalid hub foreign keys")
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("Corrupt SQLite database")
    if db.execute("""SELECT count(*) FROM order_facts
                     WHERE (status='cancelled' AND is_late IS NOT NULL)
                        OR (is_late=1 AND prep_minutes<=45)
                        OR (is_late=0 AND prep_minutes>45)""").fetchone()[0]:
        raise ValueError("Incorrect promise/status definition")


def build(dest: Path = ROOT / "output"):
    dest.mkdir(parents=True, exist_ok=True)
    # Generate in memory and copy to a temporary file before replacing output.
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.executescript((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
        db.executemany("INSERT INTO hubs VALUES (?,?)", HUBS)
        db.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?)", orders())
        db.commit()
        data = analyze(db)
        qa(db, data)
        temp = dest / "orders.build.sqlite3"
        with sqlite3.connect(temp) as disk:
            db.backup(disk)
        temp.replace(dest / "orders.sqlite3")
    for key in ("hub_period", "days", "hours"):
        rows = data[key]
        with (dest / f"{key}.csv").open("w", encoding="utf-8-sig", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
    (dest / "metrics.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    (dest / "dashboard.html").write_text(dashboard(data), encoding="utf-8")
    return data


def dashboard(data):
    template = (ROOT / "dashboard_template.html").read_text(encoding="utf-8")
    return template.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"))


if __name__ == "__main__":
    report = build()
    print(json.dumps(report["summary"], ensure_ascii=False))
    print("Откройте output/dashboard.html")
