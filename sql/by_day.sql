SELECT order_date, COUNT(*) AS created,
       COUNT(is_late) AS completed,
       COALESCE(SUM(is_late), 0) AS late_orders,
       SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled,
       ROUND(100.0*SUM(is_late)/NULLIF(COUNT(is_late),0),2) AS late_pct
FROM order_facts
GROUP BY order_date
ORDER BY order_date;
