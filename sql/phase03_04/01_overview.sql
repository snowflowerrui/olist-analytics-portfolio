-- [S01_MONTH] 各自然月状态、交易基准及报告期间标记。
WITH om AS (
 SELECT d.month_start, COUNT(*) placed_orders, SUM(o.is_effective) effective_orders,
 SUM(CASE WHEN o.is_effective=1 THEN o.price_total END) gmv,
 COUNT(DISTINCT CASE WHEN o.is_effective=1 THEN o.customer_unique_id END) trading_customers,
 SUM(o.order_status='canceled') canceled, SUM(o.order_status='unavailable') unavailable,
 COUNT(DISTINCT o.date_key) observed_days,
 SUM(o.is_effective=1 AND o.price_total IS NULL) missing_effective_price
 FROM fct_orders o JOIN dim_date d USING(date_key) GROUP BY d.month_start
), im AS (
 SELECT d.month_start,COUNT(*) units_sold, COUNT(DISTINCT i.seller_id) trading_sellers,
 COUNT(DISTINCT i.product_id) sold_products,SUM(i.price) item_gmv
 FROM fct_order_items i JOIN dim_date d USING(date_key)
 WHERE i.is_effective=1 GROUP BY d.month_start
)
SELECT om.*,im.units_sold,im.trading_sellers,im.sold_products,im.item_gmv,
 (om.month_start BETWEEN '2017-02-01' AND '2018-07-01') is_main_period
FROM om LEFT JOIN im USING(month_start) ORDER BY month_start;

-- [S01_STATUS] 按月及状态，分母为当月全部下单。
SELECT d.month_start,o.order_status,COUNT(*) orders,
 SUM(COUNT(*)) OVER(PARTITION BY d.month_start) placed_orders
FROM fct_orders o JOIN dim_date d USING(date_key)
GROUP BY d.month_start,o.order_status ORDER BY d.month_start,o.order_status;

-- [S01_PERIOD] 跨期人数在各区间重新去重。累计起点固定为主期间起点。
WITH periods AS (
 SELECT 'full' period_id,MIN(date_key) start_date,DATE_ADD(MAX(date_key),INTERVAL 1 DAY) end_exclusive FROM dim_date
 UNION ALL SELECT 'main','2017-02-01','2018-08-01'
 UNION ALL SELECT 'yoy_base','2017-02-01','2017-08-01'
 UNION ALL SELECT 'yoy_current','2018-02-01','2018-08-01'
 UNION ALL SELECT 'sensitivity_base','2017-01-01','2017-09-01'
 UNION ALL SELECT 'sensitivity_current','2018-01-01','2018-09-01'
 UNION ALL SELECT CONCAT('cumulative_',month_start),'2017-02-01',DATE_ADD(month_start,INTERVAL 1 MONTH)
 FROM (SELECT DISTINCT month_start FROM dim_date WHERE month_start BETWEEN '2017-02-01' AND '2018-07-01') m
), op AS (
 SELECT p.period_id,COUNT(*) placed_orders,SUM(o.is_effective) effective_orders,
 SUM(CASE WHEN o.is_effective=1 THEN o.price_total END) gmv,
 COUNT(DISTINCT CASE WHEN o.is_effective=1 THEN o.customer_unique_id END) trading_customers,
 SUM(o.order_status='canceled') canceled,SUM(o.order_status='unavailable') unavailable,
 COUNT(DISTINCT o.date_key) observed_days,
 SUM(o.is_effective=1 AND o.price_total IS NULL) missing_effective_price
 FROM periods p JOIN fct_orders o ON o.date_key>=p.start_date AND o.date_key<p.end_exclusive
 GROUP BY p.period_id
), ip AS (
 SELECT p.period_id,COUNT(*) units_sold,COUNT(DISTINCT i.seller_id) trading_sellers,
 COUNT(DISTINCT i.product_id) sold_products,SUM(i.price) item_gmv
 FROM periods p JOIN fct_order_items i ON i.date_key>=p.start_date AND i.date_key<p.end_exclusive
 WHERE i.is_effective=1 GROUP BY p.period_id
)
SELECT p.*,op.placed_orders,op.effective_orders,op.gmv,op.trading_customers,
 op.canceled,op.unavailable,op.observed_days,op.missing_effective_price,
 ip.units_sold,ip.trading_sellers,ip.sold_products,ip.item_gmv
FROM periods p JOIN op USING(period_id) JOIN ip USING(period_id) ORDER BY p.period_id;
