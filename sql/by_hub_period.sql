WITH grouped AS (
  SELECT hub_name, period,
         COUNT(*) AS created,
         COUNT(is_late) AS completed,
         COALESCE(SUM(is_late), 0) AS late_orders,
         SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled,
         ROUND(AVG(prep_minutes), 1) AS avg_prep_minutes
  FROM order_facts
  GROUP BY hub_name, period
)
SELECT *,
       ROUND(100.0*late_orders/NULLIF(completed, 0), 2) AS late_pct,
       ROUND(100.0*cancelled/created, 2) AS cancelled_pct,
       ROUND(100.0*late_orders/NULLIF(SUM(late_orders) OVER (), 0), 2) AS late_contribution_pct
FROM grouped
ORDER BY late_orders DESC, hub_name, period;
