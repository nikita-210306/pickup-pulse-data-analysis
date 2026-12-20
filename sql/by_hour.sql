SELECT hub_name, hour, COUNT(*) AS created, COUNT(is_late) AS completed,
       COALESCE(SUM(is_late),0) AS late_orders,
       ROUND(100.0*SUM(is_late)/NULLIF(COUNT(is_late),0),2) AS late_pct
FROM order_facts
GROUP BY hub_name, hour
ORDER BY hub_name, hour;
