-- [S02_CHECK] 独立审核三套归因共同样本和事实覆盖。
-- Shapley 使用 S01_PERIOD / S01_MONTH 的整数及分金额，在入口使用精确分数处理。
WITH o AS (
 SELECT order_id,customer_unique_id,date_key,price_total,item_count
 FROM fct_orders WHERE is_effective=1
), i AS (
 SELECT order_id,COUNT(*) item_rows,COUNT(price) priced,SUM(price) gmv,
 MIN(date_key) first_day,MAX(date_key) last_day,
 MIN(customer_unique_id) min_customer,MAX(customer_unique_id) max_customer,
 COUNT(customer_unique_id) identified
 FROM fct_order_items WHERE is_effective=1 GROUP BY order_id
)
SELECT COUNT(*) orders, COUNT(DISTINCT o.customer_unique_id) trading_customers,
 SUM(o.customer_unique_id IS NULL) missing_customer,
 SUM(o.date_key IS NULL) missing_day,
 SUM(i.order_id IS NULL OR i.priced<>i.item_rows OR NOT(o.price_total<=>i.gmv)
     OR o.item_count<>i.item_rows OR NOT(o.date_key<=>i.first_day) OR NOT(o.date_key<=>i.last_day)
     OR i.identified<>i.item_rows OR NOT(o.customer_unique_id<=>i.min_customer)
     OR NOT(o.customer_unique_id<=>i.max_customer)) unmatched_orders,
 (SELECT COUNT(*) FROM i LEFT JOIN o USING(order_id) WHERE o.order_id IS NULL) orphan_item_orders
FROM o LEFT JOIN i USING(order_id);
