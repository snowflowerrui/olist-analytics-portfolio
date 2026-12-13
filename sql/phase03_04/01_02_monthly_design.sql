-- Phase 03–04 专题01–02设计草案；模型独立验收通过后方可运行。
-- 月度全状态订单与有效明细分别预聚合，不直接连接两张事实。
-- 销售件数以订单商品明细行数作为项目口径，商品事实无额外数量列。
WITH order_month AS (
    SELECT d.month_start, COUNT(*) AS placed_orders,
           SUM(f.is_effective) AS effective_orders,
           SUM(CASE WHEN f.is_effective=1 THEN f.price_total END) AS gmv,
           COUNT(DISTINCT CASE WHEN f.is_effective=1 THEN f.customer_unique_id END) AS trading_customers
    FROM fct_orders AS f JOIN dim_date AS d ON f.date_key=d.date_key
    WHERE f.date_key>='2017-01-01' AND f.date_key<'2018-09-01'
    GROUP BY d.month_start
), item_month AS (
    SELECT d.month_start,COUNT(*) AS units_sold,
           COUNT(DISTINCT f.seller_id) AS trading_sellers,
           COUNT(DISTINCT f.product_id) AS sold_products,
           SUM(f.price) AS item_gmv
    FROM fct_order_items AS f JOIN dim_date AS d ON f.date_key=d.date_key
    WHERE f.date_key>='2017-01-01' AND f.date_key<'2018-09-01' AND f.is_effective=1
    GROUP BY d.month_start
), monthly AS (
    SELECT o.*,i.trading_sellers,i.sold_products,i.units_sold,i.item_gmv,
           o.gmv/NULLIF(o.effective_orders,0) AS average_order_amount,
           o.effective_orders/NULLIF(o.trading_customers,0) AS orders_per_customer,
           o.gmv/NULLIF(i.trading_sellers,0) AS gmv_per_seller,
           o.gmv/NULLIF(i.units_sold,0) AS average_unit_price,
           o.gmv-i.item_gmv AS fact_reconciliation,
           (o.month_start>='2017-02-01' AND o.month_start<'2018-08-01') AS is_main_period
    FROM order_month AS o LEFT JOIN item_month AS i ON o.month_start=i.month_start
)
SELECT m.*,m.gmv/NULLIF(p.gmv,0)-1 AS gmv_mom,m.gmv/NULLIF(y.gmv,0)-1 AS gmv_yoy,
       p.month_start AS mom_base,y.month_start AS yoy_base,
       (m.is_main_period AND COALESCE(p.is_main_period,0)) AS mom_main_comparable,
       (m.is_main_period AND COALESCE(y.is_main_period,0)) AS yoy_main_comparable
FROM monthly AS m
LEFT JOIN monthly AS p ON p.month_start=DATE_SUB(m.month_start,INTERVAL 1 MONTH)
LEFT JOIN monthly AS y ON y.month_start=DATE_SUB(m.month_start,INTERVAL 1 YEAR)
ORDER BY m.month_start;

-- 专题01订单状态结构
SELECT d.month_start,f.order_status,COUNT(*) AS orders,
       COUNT(*)/SUM(COUNT(*)) OVER (PARTITION BY d.month_start) AS status_share
FROM fct_orders AS f JOIN dim_date AS d ON f.date_key=d.date_key
WHERE f.date_key>='2017-01-01' AND f.date_key<'2018-09-01'
GROUP BY d.month_start,f.order_status ORDER BY d.month_start,f.order_status;

-- 专题02归因：消费者用三因素 Shapley，商家与量价用两因素对称分解。
-- 先不四舍五入；相对贡献仅在总增量非零时计算，负贡献单独呈现。
WITH order_month AS (
    SELECT d.month_start, COUNT(*) AS placed_orders,
           SUM(f.is_effective) AS effective_orders,
           SUM(CASE WHEN f.is_effective=1 THEN f.price_total END) AS gmv,
           COUNT(DISTINCT CASE WHEN f.is_effective=1 THEN f.customer_unique_id END) AS trading_customers
    FROM fct_orders AS f JOIN dim_date AS d ON f.date_key=d.date_key
    WHERE f.date_key>='2017-01-01' AND f.date_key<'2018-09-01'
    GROUP BY d.month_start
), item_month AS (
    SELECT d.month_start,COUNT(*) AS units_sold,
           COUNT(DISTINCT f.seller_id) AS trading_sellers,
           COUNT(DISTINCT f.product_id) AS sold_products,
           SUM(f.price) AS item_gmv
    FROM fct_order_items AS f JOIN dim_date AS d ON f.date_key=d.date_key
    WHERE f.date_key>='2017-01-01' AND f.date_key<'2018-09-01' AND f.is_effective=1
    GROUP BY d.month_start
), monthly AS (
    SELECT o.*,i.trading_sellers,i.sold_products,i.units_sold,i.item_gmv,
           o.gmv/NULLIF(o.effective_orders,0) AS average_order_amount,
           o.effective_orders/NULLIF(o.trading_customers,0) AS orders_per_customer,
           o.gmv/NULLIF(i.trading_sellers,0) AS gmv_per_seller,
           o.gmv/NULLIF(i.units_sold,0) AS average_unit_price,
           o.gmv-i.item_gmv AS fact_reconciliation,
           (o.month_start>='2017-02-01' AND o.month_start<'2018-08-01') AS is_main_period
    FROM order_month AS o LEFT JOIN item_month AS i ON o.month_start=i.month_start
), comparisons AS (
    SELECT c.month_start,b.month_start AS base_month,'环比' AS comparison,
           c.gmv AS g1,b.gmv AS g0,c.trading_customers AS u1,b.trading_customers AS u0,
           c.orders_per_customer AS f1,b.orders_per_customer AS f0,
           c.average_order_amount AS a1,b.average_order_amount AS a0,
           c.trading_sellers AS s1,b.trading_sellers AS s0,
           c.gmv_per_seller AS v1,b.gmv_per_seller AS v0,
           c.units_sold AS q1,b.units_sold AS q0,c.average_unit_price AS p1,b.average_unit_price AS p0
    FROM monthly AS c JOIN monthly AS b ON b.month_start=DATE_SUB(c.month_start,INTERVAL 1 MONTH)
    WHERE c.is_main_period=1 AND b.is_main_period=1
    UNION ALL
    SELECT c.month_start,b.month_start,'同比',c.gmv,b.gmv,c.trading_customers,b.trading_customers,
           c.orders_per_customer,b.orders_per_customer,c.average_order_amount,b.average_order_amount,
           c.trading_sellers,b.trading_sellers,c.gmv_per_seller,b.gmv_per_seller,
           c.units_sold,b.units_sold,c.average_unit_price,b.average_unit_price
    FROM monthly AS c JOIN monthly AS b ON b.month_start=DATE_SUB(c.month_start,INTERVAL 1 YEAR)
    WHERE c.is_main_period=1 AND b.is_main_period=1
), contributions AS (
    SELECT *,
      (u1-u0)*(f0*a0/3+(f1*a0+f0*a1)/6+f1*a1/3) AS customer_contribution,
      (f1-f0)*(u0*a0/3+(u1*a0+u0*a1)/6+u1*a1/3) AS frequency_contribution,
      (a1-a0)*(u0*f0/3+(u1*f0+u0*f1)/6+u1*f1/3) AS order_value_contribution,
      (s1-s0)*(v1+v0)/2 AS seller_count_contribution,
      (v1-v0)*(s1+s0)/2 AS seller_value_contribution,
      (q1-q0)*(p1+p0)/2 AS units_contribution,
      (p1-p0)*(q1+q0)/2 AS unit_price_contribution
    FROM comparisons
)
SELECT *,g1-g0 AS total_change,
       g1-g0-customer_contribution-frequency_contribution-order_value_contribution AS consumer_residual,
       g1-g0-seller_count_contribution-seller_value_contribution AS seller_residual,
       g1-g0-units_contribution-unit_price_contribution AS quantity_price_residual
FROM contributions ORDER BY month_start,comparison;
