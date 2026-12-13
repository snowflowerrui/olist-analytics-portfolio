-- [S07_FLOW] 核心四类复核及等长月份敏感性。
WITH periods AS (
 SELECT 'core' comparison, DATE('2017-02-01') b0,DATE('2017-08-01') b1,DATE('2018-02-01') c0,DATE('2018-08-01') c1
 UNION ALL SELECT 'sensitivity','2017-01-01','2017-09-01','2018-01-01','2018-09-01'
 UNION ALL SELECT 'interior','2017-03-01','2017-08-01','2018-03-01','2018-08-01'
), daily AS (
 SELECT seller_id,date_key,SUM(price) gmv,COUNT(*) item_rows,COUNT(DISTINCT order_id) seller_orders FROM fct_order_items
 WHERE is_effective=1 AND date_key<'2018-09-01' GROUP BY seller_id,date_key
), history AS (
 SELECT p.comparison,p.c0,d.seller_id,MIN(d.date_key) first_day,
 MAX(CASE WHEN d.date_key<p.c0 THEN d.date_key END) prior_last,
 MIN(CASE WHEN d.date_key>=p.c0 THEN d.date_key END) current_first,
 COUNT(DISTINCT CASE WHEN d.date_key>=p.b1 AND d.date_key<p.c0 THEN DATE_FORMAT(d.date_key,'%Y-%m') END) bridge_months,
 COUNT(DISTINCT CASE WHEN d.date_key>=p.c0 THEN DATE_FORMAT(d.date_key,'%Y-%m') END) current_months,
 SUM(CASE WHEN d.date_key>=p.b0 AND d.date_key<p.b1 THEN d.gmv END) g0,
 SUM(CASE WHEN d.date_key>=p.c0 THEN d.gmv END) g1,
 SUM(CASE WHEN d.date_key>=p.c0 THEN d.seller_orders END) current_orders,
 SUM(CASE WHEN d.date_key>=p.c0 THEN d.item_rows END) current_item_rows
 FROM periods p JOIN daily d ON d.date_key<p.c1
 GROUP BY p.comparison,p.c0,d.seller_id
), typed AS (
 SELECT *,CASE WHEN g1 IS NULL THEN 'inactive_current' WHEN g0 IS NOT NULL THEN 'continuous'
 WHEN first_day>=c0 THEN 'new_observed' ELSE 'reactivated' END segment
 FROM history WHERE g0 IS NOT NULL OR g1 IS NOT NULL
)
SELECT comparison,segment,COUNT(*) sellers,COUNT(g0) base_sellers,COUNT(g1) current_sellers,
 COALESCE(SUM(g0),0) base_gmv,COALESCE(SUM(g1),0) current_gmv
FROM typed GROUP BY comparison,segment ORDER BY comparison,segment;

-- [S07_GAP] 间隔为本期第一单距此前最后一次交易的自然日差；保留逐日分布供选择阈值。
WITH periods AS (
 SELECT 'core' comparison, DATE('2017-02-01') b0,DATE('2017-08-01') b1,DATE('2018-02-01') c0,DATE('2018-08-01') c1
 UNION ALL SELECT 'sensitivity','2017-01-01','2017-09-01','2018-01-01','2018-09-01'
 UNION ALL SELECT 'interior','2017-03-01','2017-08-01','2018-03-01','2018-08-01'
), daily AS (
 SELECT seller_id,date_key,SUM(price) gmv,COUNT(*) item_rows,COUNT(DISTINCT order_id) seller_orders FROM fct_order_items
 WHERE is_effective=1 AND date_key<'2018-09-01' GROUP BY seller_id,date_key
), history AS (
 SELECT p.comparison,p.c0,d.seller_id,MIN(d.date_key) first_day,
 MAX(CASE WHEN d.date_key<p.c0 THEN d.date_key END) prior_last,
 MIN(CASE WHEN d.date_key>=p.c0 THEN d.date_key END) current_first,
 COUNT(DISTINCT CASE WHEN d.date_key>=p.b1 AND d.date_key<p.c0 THEN DATE_FORMAT(d.date_key,'%Y-%m') END) bridge_months,
 COUNT(DISTINCT CASE WHEN d.date_key>=p.c0 THEN DATE_FORMAT(d.date_key,'%Y-%m') END) current_months,
 SUM(CASE WHEN d.date_key>=p.b0 AND d.date_key<p.b1 THEN d.gmv END) g0,
 SUM(CASE WHEN d.date_key>=p.c0 THEN d.gmv END) g1,
 SUM(CASE WHEN d.date_key>=p.c0 THEN d.seller_orders END) current_orders,
 SUM(CASE WHEN d.date_key>=p.c0 THEN d.item_rows END) current_item_rows
 FROM periods p JOIN daily d ON d.date_key<p.c1
 GROUP BY p.comparison,p.c0,d.seller_id
), typed AS (
 SELECT *,CASE WHEN g1 IS NULL THEN 'inactive_current' WHEN g0 IS NOT NULL THEN 'continuous'
 WHEN first_day>=c0 THEN 'new_observed' ELSE 'reactivated' END segment
 FROM history WHERE g0 IS NOT NULL OR g1 IS NOT NULL
), core AS (
 SELECT *,DATEDIFF(current_first,prior_last) gap_days FROM typed
 WHERE comparison='core' AND segment='reactivated'
)
SELECT gap_days,DATE_FORMAT(first_day,'%Y-%m-01') first_observed_month,
 DATE_FORMAT(prior_last,'%Y-%m-01') prior_last_month,
 bridge_months,current_months,COUNT(*) sellers,SUM(g1) gmv,
 SUM(current_orders) current_orders,SUM(current_item_rows) current_item_rows,
 SUM(DATEDIFF('2018-07-31',current_first)>=90) mature_90,
 SUM(DATEDIFF('2018-07-31',current_first)>=90 AND EXISTS(
  SELECT 1 FROM fct_order_items i WHERE i.seller_id=core.seller_id AND i.is_effective=1
  AND i.date_key>core.current_first AND i.date_key<=DATE_ADD(core.current_first,INTERVAL 90 DAY))) repeat_90
FROM core GROUP BY gap_days,first_observed_month,prior_last_month,bridge_months,current_months
ORDER BY gap_days,first_observed_month,prior_last_month,bridge_months,current_months;

-- [S07_STREAK] 观察交易月份形成连续月份段；截止为本期末。
WITH periods AS (
 SELECT 'core' comparison, DATE('2017-02-01') b0,DATE('2017-08-01') b1,DATE('2018-02-01') c0,DATE('2018-08-01') c1
 UNION ALL SELECT 'sensitivity','2017-01-01','2017-09-01','2018-01-01','2018-09-01'
 UNION ALL SELECT 'interior','2017-03-01','2017-08-01','2018-03-01','2018-08-01'
), daily AS (
 SELECT seller_id,date_key,SUM(price) gmv,COUNT(*) item_rows,COUNT(DISTINCT order_id) seller_orders FROM fct_order_items
 WHERE is_effective=1 AND date_key<'2018-09-01' GROUP BY seller_id,date_key
), history AS (
 SELECT p.comparison,p.c0,d.seller_id,MIN(d.date_key) first_day,
 MAX(CASE WHEN d.date_key<p.c0 THEN d.date_key END) prior_last,
 MIN(CASE WHEN d.date_key>=p.c0 THEN d.date_key END) current_first,
 COUNT(DISTINCT CASE WHEN d.date_key>=p.b1 AND d.date_key<p.c0 THEN DATE_FORMAT(d.date_key,'%Y-%m') END) bridge_months,
 COUNT(DISTINCT CASE WHEN d.date_key>=p.c0 THEN DATE_FORMAT(d.date_key,'%Y-%m') END) current_months,
 SUM(CASE WHEN d.date_key>=p.b0 AND d.date_key<p.b1 THEN d.gmv END) g0,
 SUM(CASE WHEN d.date_key>=p.c0 THEN d.gmv END) g1,
 SUM(CASE WHEN d.date_key>=p.c0 THEN d.seller_orders END) current_orders,
 SUM(CASE WHEN d.date_key>=p.c0 THEN d.item_rows END) current_item_rows
 FROM periods p JOIN daily d ON d.date_key<p.c1
 GROUP BY p.comparison,p.c0,d.seller_id
), typed AS (
 SELECT *,CASE WHEN g1 IS NULL THEN 'inactive_current' WHEN g0 IS NOT NULL THEN 'continuous'
 WHEN first_day>=c0 THEN 'new_observed' ELSE 'reactivated' END segment
 FROM history WHERE g0 IS NOT NULL OR g1 IS NOT NULL
), m AS (
 SELECT DISTINCT seller_id,EXTRACT(YEAR_MONTH FROM date_key) ym,
 YEAR(date_key)*12+MONTH(date_key) month_idx FROM daily WHERE date_key<'2018-08-01'
), islands AS (
 SELECT seller_id,ym,month_idx-ROW_NUMBER() OVER(PARTITION BY seller_id ORDER BY ym) island FROM m
), streaks AS (
 SELECT seller_id,island,COUNT(*) streak_n,MAX(ym) last_month FROM islands GROUP BY seller_id,island
), per_seller AS (
 SELECT seller_id,MAX(streak_n) longest_months,
 MAX(CASE WHEN last_month=201807 THEN streak_n ELSE 0 END) streak_ending_july
 FROM streaks GROUP BY seller_id
)
SELECT longest_months,streak_ending_july,COUNT(*) sellers,SUM(g1) gmv
FROM typed JOIN per_seller USING(seller_id)
WHERE comparison='core' AND segment='reactivated'
GROUP BY longest_months,streak_ending_july ORDER BY longest_months,streak_ending_july;

-- [S07_PAIRED] 以基期末年龄及基期产出作历史描述；以本期GMV变化作分组结果。
WITH p AS (
 SELECT seller_id,MIN(date_key) first_day,
 SUM(CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN price END) g0,
 SUM(CASE WHEN date_key>='2018-02-01' THEN price END) g1,
 COUNT(DISTINCT CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN order_id END) orders0,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' THEN order_id END) orders1,
 COUNT(DISTINCT CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN product_id END) products0,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' THEN product_id END) products1,
 SUM(date_key>='2017-02-01' AND date_key<'2017-08-01') units0,SUM(date_key>='2018-02-01') units1,
 COUNT(DISTINCT CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN DATE_FORMAT(date_key,'%Y-%m') END) months0,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' THEN DATE_FORMAT(date_key,'%Y-%m') END) months1
 FROM fct_order_items WHERE is_effective=1 AND date_key<'2018-08-01' GROUP BY seller_id
), paired AS (
 SELECT *, CASE WHEN g1<g0 THEN 'declining' WHEN g1=g0 THEN 'flat' ELSE 'growing' END segment
 FROM p WHERE g0 IS NOT NULL AND g1 IS NOT NULL
), ranked AS (
 SELECT *, ROW_NUMBER() OVER(PARTITION BY segment ORDER BY g0) rn,
 COUNT(*) OVER(PARTITION BY segment) n
 FROM paired
)
SELECT segment,COUNT(*) sellers,SUM(g0) base_gmv,SUM(g1) current_gmv,
 AVG(g0) mean_base_gmv,AVG(CASE WHEN rn IN (FLOOR((n+1)/2),FLOOR((n+2)/2)) THEN g0 END) median_base_gmv,
 AVG(DATEDIFF('2017-07-31',first_day)) avg_base_age_days,
 SUM(orders0) base_orders,SUM(orders1) current_orders,
 SUM(units0) base_units,SUM(units1) current_units,
 AVG(products0) avg_base_products,AVG(products1) avg_current_products,
 AVG(months0) avg_base_active_months,AVG(months1) avg_current_active_months
FROM ranked GROUP BY segment ORDER BY segment;

-- [S07_MIX] 下降组与其他持续商家的基期和本期成交品类，品类内商家去重。
WITH p AS (
 SELECT seller_id,MIN(date_key) first_day,
 SUM(CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN price END) g0,
 SUM(CASE WHEN date_key>='2018-02-01' THEN price END) g1,
 COUNT(DISTINCT CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN order_id END) orders0,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' THEN order_id END) orders1,
 COUNT(DISTINCT CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN product_id END) products0,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' THEN product_id END) products1,
 SUM(date_key>='2017-02-01' AND date_key<'2017-08-01') units0,SUM(date_key>='2018-02-01') units1,
 COUNT(DISTINCT CASE WHEN date_key>='2017-02-01' AND date_key<'2017-08-01' THEN DATE_FORMAT(date_key,'%Y-%m') END) months0,
 COUNT(DISTINCT CASE WHEN date_key>='2018-02-01' THEN DATE_FORMAT(date_key,'%Y-%m') END) months1
 FROM fct_order_items WHERE is_effective=1 AND date_key<'2018-08-01' GROUP BY seller_id
), paired AS (
 SELECT *, CASE WHEN g1<g0 THEN 'declining' WHEN g1=g0 THEN 'flat' ELSE 'growing' END segment
 FROM p WHERE g0 IS NOT NULL AND g1 IS NOT NULL
)
SELECT p.segment,IF(i.date_key<'2018-01-01','base','current') period_id,
 d.product_category_name category_code,d.product_category_name_english category_english,
 COUNT(DISTINCT i.seller_id) sellers,SUM(i.price) gmv,COUNT(*) item_rows
FROM paired p JOIN fct_order_items i USING(seller_id)
LEFT JOIN dim_product d USING(product_id)
WHERE i.is_effective=1 AND ((i.date_key>='2017-02-01' AND i.date_key<'2017-08-01') OR
 (i.date_key>='2018-02-01' AND i.date_key<'2018-08-01'))
GROUP BY p.segment,period_id,category_code,category_english ORDER BY p.segment,period_id,gmv DESC;
-- [S07_CATEGORY] 类目内商家产出；流转沿用全平台核心同比分类。
WITH periods AS (
 SELECT 'core' comparison, DATE('2017-02-01') b0,DATE('2017-08-01') b1,DATE('2018-02-01') c0,DATE('2018-08-01') c1
 UNION ALL SELECT 'sensitivity','2017-01-01','2017-09-01','2018-01-01','2018-09-01'
 UNION ALL SELECT 'interior','2017-03-01','2017-08-01','2018-03-01','2018-08-01'
), daily AS (
 SELECT seller_id,date_key,SUM(price) gmv,COUNT(*) item_rows,COUNT(DISTINCT order_id) seller_orders FROM fct_order_items
 WHERE is_effective=1 AND date_key<'2018-09-01' GROUP BY seller_id,date_key
), history AS (
 SELECT p.comparison,p.c0,d.seller_id,MIN(d.date_key) first_day,
 MAX(CASE WHEN d.date_key<p.c0 THEN d.date_key END) prior_last,
 MIN(CASE WHEN d.date_key>=p.c0 THEN d.date_key END) current_first,
 COUNT(DISTINCT CASE WHEN d.date_key>=p.b1 AND d.date_key<p.c0 THEN DATE_FORMAT(d.date_key,'%Y-%m') END) bridge_months,
 COUNT(DISTINCT CASE WHEN d.date_key>=p.c0 THEN DATE_FORMAT(d.date_key,'%Y-%m') END) current_months,
 SUM(CASE WHEN d.date_key>=p.b0 AND d.date_key<p.b1 THEN d.gmv END) g0,
 SUM(CASE WHEN d.date_key>=p.c0 THEN d.gmv END) g1,
 SUM(CASE WHEN d.date_key>=p.c0 THEN d.seller_orders END) current_orders,
 SUM(CASE WHEN d.date_key>=p.c0 THEN d.item_rows END) current_item_rows
 FROM periods p JOIN daily d ON d.date_key<p.c1
 GROUP BY p.comparison,p.c0,d.seller_id
), typed AS (
 SELECT *,CASE WHEN g1 IS NULL THEN 'inactive_current' WHEN g0 IS NOT NULL THEN 'continuous'
 WHEN first_day>=c0 THEN 'new_observed' ELSE 'reactivated' END segment
 FROM history WHERE g0 IS NOT NULL OR g1 IS NOT NULL
), category_seller AS (
 SELECT IF(i.date_key<'2018-01-01','base','current') period_id,d.product_category_name_english category_english,
 i.seller_id,t.segment,SUM(i.price) gmv,COUNT(*) item_rows
 FROM fct_order_items i JOIN typed t ON i.seller_id=t.seller_id AND t.comparison='core'
 JOIN dim_product d USING(product_id)
 WHERE i.is_effective=1 AND d.product_category_name_english IN ('watches_gifts','health_beauty')
 AND ((i.date_key>='2017-02-01' AND i.date_key<'2017-08-01') OR
      (i.date_key>='2018-02-01' AND i.date_key<'2018-08-01'))
 GROUP BY period_id,category_english,i.seller_id,t.segment
), ranked AS (
 SELECT *,ROW_NUMBER() OVER(PARTITION BY period_id,category_english ORDER BY gmv,seller_id) rn,
 COUNT(*) OVER(PARTITION BY period_id,category_english) n
 FROM category_seller
)
SELECT period_id,category_english,COUNT(*) sellers,SUM(gmv) gmv,SUM(item_rows) item_rows,
 AVG(gmv) average_seller_gmv,
 AVG(CASE WHEN rn IN (FLOOR((n+1)/2),FLOOR((n+2)/2)) THEN gmv END) median_seller_gmv,
 MAX(gmv) top1_gmv,SUM(CASE WHEN rn>n-5 THEN gmv ELSE 0 END) top5_gmv,
 SUM(CASE WHEN rn>n-CEIL(n*0.1) THEN gmv ELSE 0 END) top_decile_gmv,
 SUM(gmv*gmv)/NULLIF(SUM(gmv)*SUM(gmv),0) seller_hhi,
 SUM(CASE WHEN segment='continuous' THEN gmv ELSE 0 END) continuous_gmv,
 SUM(CASE WHEN segment='new_observed' THEN gmv ELSE 0 END) new_observed_gmv,
 SUM(CASE WHEN segment='reactivated' THEN gmv ELSE 0 END) reactivated_gmv,
 SUM(CASE WHEN segment='inactive_current' THEN gmv ELSE 0 END) inactive_current_gmv,
 SUM(segment='continuous') continuous_sellers,SUM(segment='new_observed') new_observed_sellers,
 SUM(segment='reactivated') reactivated_sellers,SUM(segment='inactive_current') inactive_current_sellers
FROM ranked GROUP BY period_id,category_english ORDER BY period_id,category_english;
