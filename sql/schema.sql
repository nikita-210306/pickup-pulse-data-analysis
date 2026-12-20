PRAGMA foreign_keys=ON;
CREATE TABLE hubs (
  hub_id TEXT PRIMARY KEY NOT NULL,
  hub_name TEXT UNIQUE NOT NULL
);
CREATE TABLE orders (
  order_id INTEGER PRIMARY KEY,
  hub_id TEXT NOT NULL REFERENCES hubs(hub_id),
  placed_at TEXT NOT NULL,
  promised_at TEXT NOT NULL,
  ready_at TEXT,
  status TEXT NOT NULL CHECK(status IN ('ready','cancelled')),
  CHECK(promised_at > placed_at),
  CHECK((status='ready' AND ready_at >= placed_at AND ready_at IS NOT NULL)
     OR (status='cancelled' AND ready_at IS NULL))
);
CREATE INDEX idx_orders_hub_placed ON orders(hub_id, placed_at);
CREATE VIEW order_facts AS
SELECT o.*, h.hub_name, date(placed_at) AS order_date,
       CAST(strftime('%H',placed_at) AS INTEGER) AS hour,
       CASE WHEN strftime('%H',placed_at) IN ('17','18','19')
            THEN '17–20' ELSE 'остальное' END AS period,
       CASE WHEN status='ready' THEN CAST(ROUND((julianday(ready_at)-julianday(placed_at))*1440) AS INTEGER) END AS prep_minutes,
       CASE WHEN status='ready' THEN CAST(ready_at > promised_at AS INTEGER) END AS is_late
FROM orders o JOIN hubs h USING(hub_id);
