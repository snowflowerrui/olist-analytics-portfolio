-- [S06_DURATION] 窄列订单投影；不导出标识、地址明细、时间戳及评价文本。Python精确分层计算D6时长。
WITH item_scope AS (
 SELECT i.order_id,COUNT(DISTINCT i.seller_id) seller_n,
 COUNT(DISTINCT COALESCE(p.product_category_name,'')) category_n,
 MIN(s.seller_state) seller_state,MIN(COALESCE(p.product_category_name,'')) category_code,
 MIN(p.product_category_name_english) category_english
 FROM fct_order_items i LEFT JOIN dim_product p USING(product_id)
 LEFT JOIN stg_sellers s USING(seller_id)
 GROUP BY i.order_id
)
SELECT f.date_key,f.customer_state,i.seller_n,i.category_n,i.seller_state,i.category_code,i.category_english,
 f.approval_seconds,f.approval_negative,f.approval_missing,
 f.post_approval_seconds,f.post_approval_negative,f.post_approval_missing,
 f.pre_ship_seconds,f.pre_ship_negative,f.pre_ship_missing,
 f.transit_seconds,f.transit_negative,f.transit_missing,
 f.end_to_end_seconds,f.end_to_end_negative,f.end_to_end_missing
FROM fct_orders f LEFT JOIN item_scope i USING(order_id)
WHERE f.date_key>='2017-02-01' AND f.date_key<'2018-08-01';

-- [S06_SERVICE] 及时率的总体为已送达；评价记录覆盖与可排序有效评分覆盖分列。
WITH item_scope AS (
 SELECT i.order_id,COUNT(DISTINCT i.seller_id) seller_n,
 COUNT(DISTINCT COALESCE(p.product_category_name,'')) category_n,
 MIN(s.seller_state) seller_state,MIN(COALESCE(p.product_category_name,'')) category_code,
 MIN(p.product_category_name_english) category_english
 FROM fct_order_items i LEFT JOIN dim_product p USING(product_id)
 LEFT JOIN stg_sellers s USING(seller_id)
 GROUP BY i.order_id
), windows_def AS (
 SELECT 'main' period_id,DATE('2017-02-01') d0,DATE('2018-08-01') d1
 UNION ALL SELECT 'base','2017-02-01','2017-08-01'
 UNION ALL SELECT 'current','2018-02-01','2018-08-01'
), o AS (
 SELECT w.period_id,f.*,i.seller_n,i.category_n,i.seller_state,i.category_code,i.category_english
 FROM windows_def w JOIN fct_orders f ON f.date_key>=w.d0 AND f.date_key<w.d1
 LEFT JOIN item_scope i USING(order_id)
), dims AS (
 SELECT 'overall' scope UNION ALL SELECT 'month' UNION ALL SELECT 'customer_state'
 UNION ALL SELECT 'seller_state' UNION ALL SELECT 'category_single'
), prof AS (
 SELECT o.*,d.scope,CASE scope
 WHEN 'overall' THEN 'all' WHEN 'month' THEN DATE_FORMAT(date_key,'%Y-%m-01')
 WHEN 'customer_state' THEN COALESCE(customer_state,'unknown')
 WHEN 'seller_state' THEN COALESCE(seller_state,'unknown')
 ELSE category_code END dimension_key
 FROM o CROSS JOIN dims d
 WHERE (scope IN ('overall','month','customer_state')
 OR (scope='seller_state' AND seller_n=1)
 OR (scope='category_single' AND seller_n=1 AND category_n=1
 AND category_english IN ('watches_gifts','health_beauty','sports_leisure','bed_bath_table','computers_accessories')))
 AND (scope<>'month' OR period_id='main')
)
SELECT period_id,scope,dimension_key,MAX(CASE WHEN scope='category_single' THEN category_english END) category_english,
 COUNT(*) orders,SUM(is_effective) delivered_orders,
 SUM(is_effective=1 AND on_time IS NOT NULL) timely_denominator,
 SUM(is_effective=1 AND on_time=1) timely_orders,
 SUM(review_count>0) reviewed_orders,COUNT(review_latest) scored_orders,
 AVG(review_latest) mean_score,COALESCE(SUM(review_latest<=2),0) score_1_2,
 COALESCE(SUM(review_latest=1),0) score_1,COALESCE(SUM(review_latest=2),0) score_2,
 COALESCE(SUM(review_latest=3),0) score_3,COALESCE(SUM(review_latest=4),0) score_4,
 COALESCE(SUM(review_latest=5),0) score_5,
 SUM(category_n=1 AND seller_n=1) single_category_seller_orders,
 SUM(seller_n=1) single_seller_orders,SUM(item_missing=1) missing_item_orders
FROM prof GROUP BY period_id,scope,dimension_key ORDER BY period_id,scope,dimension_key;

-- [S06_REPEAT] 从全部历史识别首单，成熟自然日窗口沿用D10。
-- 观察窗内复购和曝光事件之后的复购分列，后者仍使用原下单窗口截止点。
WITH firsts AS (
 SELECT f.*,ROW_NUMBER() OVER(PARTITION BY customer_unique_id ORDER BY purchase_at,order_id) rn
 FROM fct_orders f WHERE f.is_effective=1 AND f.date_key<'2018-08-01' AND f.customer_unique_id IS NOT NULL
), initial_orders AS (
 SELECT * FROM firsts WHERE rn=1 AND date_key>='2017-02-01'
), items AS (
 SELECT i.order_id,COUNT(DISTINCT i.seller_id) seller_n,
 COUNT(DISTINCT COALESCE(d.product_category_name,'')) category_n,MIN(d.product_category_name_english) category_english
 FROM fct_order_items i JOIN initial_orders o USING(order_id) LEFT JOIN dim_product d USING(product_id)
 GROUP BY i.order_id
), reviews AS (
 SELECT r.order_id,r.review_answered_at,r.review_score,
 ROW_NUMBER() OVER(PARTITION BY r.order_id ORDER BY r.review_answered_at DESC,r.source_record_no DESC) rn
 FROM stg_order_reviews r JOIN initial_orders o USING(order_id)
 WHERE r.review_score BETWEEN 1 AND 5 AND r.review_answered_at IS NOT NULL
), pairs AS (
 SELECT o.order_id,DATE_FORMAT(o.date_key,'%Y-%m-01') cohort_month,w.window_days,
 o.on_time,o.end_to_end_seconds,o.delivered_at,o.review_latest,o.price_total,
 CASE WHEN r.review_answered_at>=o.purchase_at THEN r.review_answered_at END answered_at,
 CASE WHEN i.seller_n=1 AND i.category_n=1 THEN i.category_english END initial_category,
 COUNT(x.order_id)>0 repeated,
 COALESCE(MAX(x.purchase_at>o.delivered_at),0) repeated_after_delivery,
 COALESCE(MAX(x.purchase_at<=o.delivered_at),0) repeated_before_or_at_delivery,
 COALESCE(MAX(x.purchase_at>r.review_answered_at),0) repeated_after_review,
 COALESCE(MAX(x.purchase_at<=r.review_answered_at),0) repeated_before_or_at_review,
 MAX(DATEDIFF('2018-07-31',o.date_key)>=w.window_days) mature,
 MAX(DATE(o.delivered_at)<=DATE_ADD(o.date_key,INTERVAL w.window_days DAY) AND o.delivered_at>=o.purchase_at) delivery_in_window,
 MAX(DATE(r.review_answered_at)<=DATE_ADD(o.date_key,INTERVAL w.window_days DAY) AND r.review_answered_at>=o.purchase_at) review_in_window,
 MAX(r.review_score IS NOT NULL AND NOT(r.review_score<=>o.review_latest)) review_mismatch
 FROM initial_orders o
 CROSS JOIN (SELECT 30 window_days UNION ALL SELECT 60 UNION ALL SELECT 90) w
 LEFT JOIN items i USING(order_id) LEFT JOIN reviews r ON r.order_id=o.order_id AND r.rn=1
 LEFT JOIN fct_orders x ON x.customer_unique_id=o.customer_unique_id AND x.is_effective=1
 AND x.date_key>o.date_key AND x.date_key<=DATE_ADD(o.date_key,INTERVAL w.window_days DAY)
 GROUP BY o.order_id,cohort_month,w.window_days,o.on_time,o.end_to_end_seconds,o.delivered_at,
 o.review_latest,o.price_total,answered_at,initial_category
), lenses AS (
 SELECT 'overall' exposure UNION ALL SELECT 'on_time' UNION ALL SELECT 'duration_14d'
 UNION ALL SELECT 'rating_1_2' UNION ALL SELECT 'first_category'
), groups_labeled AS (
 SELECT p.*,l.exposure,CASE exposure
 WHEN 'overall' THEN 'all'
 WHEN 'on_time' THEN CASE WHEN delivery_in_window=1 AND on_time=1 THEN 'on_time'
 WHEN delivery_in_window=1 AND on_time=0 THEN 'late' ELSE 'unobserved' END
 WHEN 'duration_14d' THEN CASE WHEN delivery_in_window=1 AND end_to_end_seconds<=1209600 THEN 'up_to_14d'
 WHEN delivery_in_window=1 AND end_to_end_seconds>1209600 THEN 'over_14d' ELSE 'unobserved' END
 WHEN 'rating_1_2' THEN CASE WHEN review_in_window=1 AND review_latest<=2 THEN 'low'
 WHEN review_in_window=1 AND review_latest>=3 THEN 'other_rated' ELSE 'unobserved' END
 ELSE CASE WHEN initial_category IN ('watches_gifts','health_beauty') THEN initial_category ELSE 'other_or_mixed' END END exposure_group
 FROM pairs p CROSS JOIN lenses l
)
SELECT cohort_month,window_days,exposure,exposure_group,
 COUNT(*) cohort_n,SUM(mature) mature_n,SUM(mature AND repeated) repeat_n,
 SUM(CASE WHEN mature THEN price_total END) mature_first_gmv,
 SUM(CASE WHEN mature THEN CASE exposure WHEN 'rating_1_2' THEN repeated_after_review
 WHEN 'duration_14d' THEN repeated_after_delivery WHEN 'on_time' THEN repeated_after_delivery ELSE repeated END ELSE 0 END) after_exposure_n,
 SUM(CASE WHEN mature THEN CASE exposure WHEN 'rating_1_2' THEN repeated_before_or_at_review
 WHEN 'duration_14d' THEN repeated_before_or_at_delivery WHEN 'on_time' THEN repeated_before_or_at_delivery ELSE 0 END ELSE 0 END) before_or_at_exposure_n,
 SUM(review_mismatch) review_mismatch
FROM groups_labeled GROUP BY cohort_month,window_days,exposure,exposure_group
ORDER BY cohort_month,window_days,exposure,exposure_group;
