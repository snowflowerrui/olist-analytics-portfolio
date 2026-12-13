-- [S04_FLOW] 两期内交易消费者按首次观察日独立分类。
WITH firsts AS (
 SELECT customer_unique_id,MIN(date_key) first_day FROM fct_orders WHERE is_effective=1
 GROUP BY customer_unique_id
), periods AS (
 SELECT 'base' period_id,DATE('2017-02-01') start_date,DATE('2017-08-01') end_date
 UNION ALL SELECT 'current','2018-02-01','2018-08-01'
)
SELECT p.period_id,IF(f.first_day>=p.start_date,'new_observed','historical') segment,
 COUNT(DISTINCT o.customer_unique_id) customers,COUNT(*) orders,SUM(o.price_total) gmv
FROM periods p JOIN fct_orders o ON o.date_key>=p.start_date AND o.date_key<p.end_date
 JOIN firsts f USING(customer_unique_id)
WHERE o.is_effective=1 GROUP BY p.period_id,segment ORDER BY p.period_id,segment;

-- [S04_VALUE] 主分析期内人均订单频次分布及各频次金额与客单价。
WITH v AS (
 SELECT customer_unique_id,COUNT(*) orders,SUM(price_total) gmv
 FROM fct_orders WHERE is_effective=1 AND date_key>='2017-02-01' AND date_key<'2018-08-01'
 GROUP BY customer_unique_id
), measures AS (
 SELECT CAST(orders AS DECIMAL(30,8)) amount,'order_frequency' metric FROM v
 UNION ALL SELECT gmv,'historical_gmv' FROM v
 UNION ALL SELECT gmv/orders,'personal_average_order_amount' FROM v
), ranked AS (
 SELECT metric,amount metric_value,
 ROW_NUMBER() OVER(PARTITION BY metric ORDER BY amount) rn,
 COUNT(*) OVER(PARTITION BY metric) n
 FROM measures
)
SELECT metric,MAX(n) entities, SUM(metric_value) gmv, AVG(metric_value) mean_value,
 AVG(CASE WHEN rn IN (FLOOR((n+1)/2),FLOOR((n+2)/2)) THEN metric_value END) median_value,
 MAX(CASE WHEN rn=CEIL(n*0.25) THEN metric_value END) p25,
 MAX(CASE WHEN rn=CEIL(n*0.75) THEN metric_value END) p75,
 MAX(CASE WHEN rn=CEIL(n*0.90) THEN metric_value END) p90,
 MAX(CASE WHEN rn=CEIL(n*0.99) THEN metric_value END) p99,
 SUM(CASE WHEN rn>n-10 THEN metric_value ELSE 0 END) top10_gmv,
 SUM(CASE WHEN rn>n-CEIL(n*0.1) THEN metric_value ELSE 0 END) top_decile_gmv,
 SUM(CASE WHEN rn>n-CEIL(n*0.2) THEN metric_value ELSE 0 END) top_quintile_gmv,
 SUM(metric_value*metric_value)/NULLIF(SUM(metric_value)*SUM(metric_value),0) hhi
FROM ranked GROUP BY metric ORDER BY metric;

-- [S04_FREQUENCY] 人均频次阶梯人数及汇总客单。
WITH v AS (
 SELECT customer_unique_id,COUNT(*) orders,SUM(price_total) gmv
 FROM fct_orders WHERE is_effective=1 AND date_key>='2017-02-01' AND date_key<'2018-08-01'
 GROUP BY customer_unique_id
)
SELECT orders frequency, COUNT(*) customers,SUM(orders) total_orders,SUM(gmv) gmv,
 SUM(gmv)/NULLIF(SUM(orders),0) average_order_amount
FROM v GROUP BY orders ORDER BY orders;

-- [S04_WINDOW] 30/60/90天复购同期群及成熟样本累计商品金额。

WITH daily AS (
 SELECT customer_unique_id entity,date_key,COUNT(DISTINCT order_id) orders,SUM(price_total) gmv
 FROM fct_orders WHERE is_effective=1 AND date_key<'2018-08-01' AND customer_unique_id IS NOT NULL
 GROUP BY customer_unique_id,date_key
), firsts AS (
 SELECT entity,MIN(date_key) first_day FROM daily GROUP BY entity
), days AS (
 SELECT 30 n UNION ALL SELECT 60 UNION ALL SELECT 90
), activity AS (
 SELECT f.entity,f.first_day,n,
 MAX(DATEDIFF('2018-07-31',f.first_day)>=n) mature,
 MAX(d.date_key>f.first_day) repeated,
 MAX(d.date_key=f.first_day AND d.orders>1) same_day_multi_order,
 SUM(d.gmv) window_gmv, SUM(d.orders) window_orders,
 SUM(CASE WHEN d.date_key=f.first_day THEN d.gmv END) day0_gmv
 FROM firsts f CROSS JOIN days JOIN daily d ON d.entity=f.entity
  AND d.date_key BETWEEN f.first_day AND DATE_ADD(f.first_day,INTERVAL n DAY)
 WHERE f.first_day>='2017-02-01'
 GROUP BY f.entity,f.first_day,n
)
SELECT DATE_FORMAT(first_day,'%Y-%m-01') cohort_month,n window_days,
 COUNT(*) cohort_entities,SUM(mature) mature_entities,SUM(NOT mature) excluded_entities,
 SUM(mature AND repeated) repeat_entities,SUM(same_day_multi_order) same_day_multi_order_entities,
 SUM(mature AND same_day_multi_order) mature_same_day_multi_order_entities,
 SUM(CASE WHEN mature THEN window_gmv END) mature_cumulative_gmv,
 SUM(CASE WHEN mature THEN day0_gmv END) mature_day0_gmv,
 SUM(CASE WHEN mature THEN window_orders END) mature_orders
FROM activity GROUP BY cohort_month,n ORDER BY cohort_month,n;

-- [S04_RFM] 截至2018-07-31，180日历史窗口候选分层，比较60与90日新近度门槛。
WITH v AS (
 SELECT customer_unique_id,DATEDIFF('2018-07-31',MAX(date_key)) recency,
 COUNT(*) frequency,SUM(price_total) monetary
 FROM fct_orders WHERE is_effective=1 AND date_key BETWEEN DATE_SUB('2018-07-31',INTERVAL 179 DAY) AND '2018-07-31'
 GROUP BY customer_unique_id
), ranked AS (
 SELECT v.*,CUME_DIST() OVER(ORDER BY monetary) cd FROM v
), cut AS (
 SELECT MIN(CASE WHEN cd>=0.75 THEN monetary END) p75 FROM ranked
)
SELECT (recency<=60) recent_60,(recency<=90) recent_90,(frequency>=2) multiple_orders,
 (monetary>=p75) upper_value,COUNT(*) customers,SUM(monetary) gmv,
 AVG(recency) average_recency,AVG(frequency) average_frequency,MAX(p75) monetary_threshold
FROM ranked CROSS JOIN cut
GROUP BY recent_60,recent_90,multiple_orders,upper_value
ORDER BY recent_60,recent_90,multiple_orders,upper_value;
