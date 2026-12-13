-- [S03_FLOW] 四类互斥流转。无交易期间的组别汇总记零，人数分母仅统计该期成交者。

WITH s AS (
 SELECT seller_id, MIN(date_key) first_day,
 SUM(CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN price END) g0,
 SUM(CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN price END) g1,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN order_id END) orders1,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN product_id END) products1,
 MAX(date_key) last_day
 FROM fct_order_items WHERE is_effective=1 AND date_key<'2018-08-01' GROUP BY seller_id
), typed AS (
 SELECT *, CASE WHEN g1 IS NULL THEN 'inactive_current' WHEN g0 IS NOT NULL THEN 'continuous'
 WHEN first_day>='2018-02-01' THEN 'new_observed' ELSE 'reactivated' END segment
 FROM s WHERE g0 IS NOT NULL OR g1 IS NOT NULL
)
SELECT segment,COUNT(*) sellers,COUNT(g0) base_sellers,COUNT(g1) current_sellers,
 COALESCE(SUM(g0),0) base_gmv,COALESCE(SUM(g1),0) current_gmv,
 AVG(g0) base_average,AVG(g1) current_average
FROM typed GROUP BY segment ORDER BY segment;

-- [S03_DIST] 同批持续商家和全体成交商家的分布与集中度。

WITH s AS (
 SELECT seller_id, MIN(date_key) first_day,
 SUM(CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN price END) g0,
 SUM(CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN price END) g1,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN order_id END) orders1,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN product_id END) products1,
 MAX(date_key) last_day
 FROM fct_order_items WHERE is_effective=1 AND date_key<'2018-08-01' GROUP BY seller_id
), amounts AS (
 SELECT 'base_all' population,g0 gmv FROM s WHERE g0 IS NOT NULL
 UNION ALL SELECT 'current_all',g1 FROM s WHERE g1 IS NOT NULL
 UNION ALL SELECT 'base_continuous',g0 FROM s WHERE g0 IS NOT NULL AND g1 IS NOT NULL
 UNION ALL SELECT 'current_continuous',g1 FROM s WHERE g0 IS NOT NULL AND g1 IS NOT NULL
), ranked AS (
 SELECT population,gmv metric_value,
 ROW_NUMBER() OVER(PARTITION BY population ORDER BY gmv) rn,
 COUNT(*) OVER(PARTITION BY population) n
 FROM amounts
)
SELECT population,MAX(n) entities, SUM(metric_value) gmv, AVG(metric_value) mean_value,
 AVG(CASE WHEN rn IN (FLOOR((n+1)/2),FLOOR((n+2)/2)) THEN metric_value END) median_value,
 MAX(CASE WHEN rn=CEIL(n*0.25) THEN metric_value END) p25,
 MAX(CASE WHEN rn=CEIL(n*0.75) THEN metric_value END) p75,
 MAX(CASE WHEN rn=CEIL(n*0.90) THEN metric_value END) p90,
 MAX(CASE WHEN rn=CEIL(n*0.99) THEN metric_value END) p99,
 SUM(CASE WHEN rn>n-10 THEN metric_value ELSE 0 END) top10_gmv,
 SUM(CASE WHEN rn>n-CEIL(n*0.1) THEN metric_value ELSE 0 END) top_decile_gmv,
 SUM(CASE WHEN rn>n-CEIL(n*0.2) THEN metric_value ELSE 0 END) top_quintile_gmv,
 SUM(metric_value*metric_value)/NULLIF(SUM(metric_value)*SUM(metric_value),0) hhi
FROM ranked GROUP BY population ORDER BY population;

-- [S03_AGE] 期末交易年龄与产出。成长判断另看同批及固定观察窗。

WITH s AS (
 SELECT seller_id, MIN(date_key) first_day,
 SUM(CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN price END) g0,
 SUM(CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN price END) g1,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN order_id END) orders1,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN product_id END) products1,
 MAX(date_key) last_day
 FROM fct_order_items WHERE is_effective=1 AND date_key<'2018-08-01' GROUP BY seller_id
)
SELECT CASE WHEN DATEDIFF('2018-07-31',first_day)<90 THEN '0_89'
 WHEN DATEDIFF('2018-07-31',first_day)<180 THEN '90_179'
 WHEN DATEDIFF('2018-07-31',first_day)<365 THEN '180_364' ELSE '365_plus' END age_band,
 COUNT(*) sellers,SUM(g1) gmv,AVG(g1) average_gmv,AVG(orders1) average_orders,
 AVG(products1) average_products,AVG(DATEDIFF(last_day,first_day)) average_observed_active_span_days,
 SUM(g0 IS NOT NULL) paired_sellers,SUM(g0) paired_base_gmv,
 SUM(CASE WHEN g0 IS NOT NULL THEN g1 END) paired_current_gmv
FROM s WHERE g1 IS NOT NULL GROUP BY age_band ORDER BY age_band;

-- [S03_WINDOW] 首日与跨日交易分列，成熟队列同窗比较。

WITH daily AS (
 SELECT seller_id entity,date_key,COUNT(DISTINCT order_id) orders,SUM(price) gmv
 FROM fct_order_items WHERE is_effective=1 AND date_key<'2018-08-01' AND seller_id IS NOT NULL
 GROUP BY seller_id,date_key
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

-- [S03_SEGMENT] 候选分层，期末已知信息。金额门槛比较分布的50与75分位。

WITH s AS (
 SELECT seller_id, MIN(date_key) first_day,
 SUM(CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN price END) g0,
 SUM(CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN price END) g1,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN order_id END) orders1,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN product_id END) products1,
 MAX(date_key) last_day
 FROM fct_order_items WHERE is_effective=1 AND date_key<'2018-08-01' GROUP BY seller_id
), ranked AS (
 SELECT s.*,CUME_DIST() OVER(ORDER BY g1) cd FROM s WHERE g1 IS NOT NULL
), cuts AS (
 SELECT MIN(CASE WHEN cd>=0.5 THEN g1 END) p50,MIN(CASE WHEN cd>=0.75 THEN g1 END) p75 FROM ranked
), labels AS (
 SELECT r.*,c.*,
 CASE WHEN orders1=1 THEN 'single_order'
 WHEN g1>=p50 THEN 'higher_observed_value' ELSE 'repeat_lower_value' END label_p50,
 CASE WHEN orders1=1 THEN 'single_order'
 WHEN g1>=p75 THEN 'higher_observed_value' ELSE 'repeat_lower_value' END label_p75
 FROM ranked r CROSS JOIN cuts c
)
SELECT label_p50,label_p75,COUNT(*) sellers,SUM(g1) gmv,AVG(orders1) average_orders,
 AVG(DATEDIFF('2018-07-31',first_day)) average_age_days,
 SUM(g0 IS NOT NULL) paired_sellers,SUM(g0) paired_base_gmv,
 SUM(CASE WHEN g0 IS NOT NULL THEN g1 END) paired_current_gmv,
 MAX(p50) p50_threshold,MAX(p75) p75_threshold
FROM labels GROUP BY label_p50,label_p75 ORDER BY label_p50,label_p75;

-- [S03_PAIR] 按商家配对计算增长分布，避免用两个独立中位数之差代替典型商家涨跌。
WITH s AS (
 SELECT seller_id, MIN(date_key) first_day,
 SUM(CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN price END) g0,
 SUM(CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN price END) g1,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN order_id END) orders1,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' AND date_key<'2018-08-01' THEN product_id END) products1,
 MAX(date_key) last_day
 FROM fct_order_items WHERE is_effective=1 AND date_key<'2018-08-01' GROUP BY seller_id
), paired AS (
 SELECT g1-g0 delta, (g1-g0)/NULLIF(g0,0) growth FROM s WHERE g0 IS NOT NULL AND g1 IS NOT NULL
), ranked AS (
 SELECT *,ROW_NUMBER() OVER(ORDER BY delta) rn,COUNT(*) OVER() n FROM paired
)
SELECT COUNT(*) sellers,SUM(delta>0) growing,SUM(delta=0) unchanged,SUM(delta<0) declining,
 SUM(delta) total_delta,AVG(growth) mean_individual_growth,
 AVG(CASE WHEN rn IN (FLOOR((n+1)/2),FLOOR((n+2)/2)) THEN delta END) median_delta
FROM ranked;
