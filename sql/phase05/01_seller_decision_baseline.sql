-- [S05_BASELINE] 以送达事件在截点前已发生为历史识别条件。历史不读取最终订单状态。
-- 未来90日按下单日，给窗口末日至多30日统一送达成熟缓冲，且截止不超过2018-07-31。
WITH cutoffs AS (
 SELECT DATE('2017-11-01') cutoff UNION ALL SELECT DATE('2017-12-01')
 UNION ALL SELECT DATE('2018-01-01') UNION ALL SELECT DATE('2018-02-01')
 UNION ALL SELECT DATE('2018-03-01') UNION ALL SELECT DATE('2018-04-01')
), seller_orders AS (
 SELECT i.seller_id,i.order_id,MIN(i.date_key) date_key,MIN(i.purchase_at) purchase_at,
 SUM(i.price) gmv
 FROM fct_order_items i WHERE i.date_key<'2018-07-01'
 GROUP BY i.seller_id,i.order_id
), history AS (
 SELECT c.cutoff,s.seller_id,MIN(s.date_key) first_known_purchase,MAX(s.date_key) last_known_purchase,
 SUM(s.date_key>=DATE_SUB(c.cutoff,INTERVAL 30 DAY)) hist_orders30,
 SUM(s.date_key>=DATE_SUB(c.cutoff,INTERVAL 60 DAY)) hist_orders60,
 SUM(s.date_key>=DATE_SUB(c.cutoff,INTERVAL 90 DAY)) hist_orders90,
 SUM(s.date_key>=DATE_SUB(c.cutoff,INTERVAL 120 DAY) AND s.date_key<DATE_SUB(c.cutoff,INTERVAL 60 DAY)) hist_prev60,
 SUM(CASE WHEN s.date_key>=DATE_SUB(c.cutoff,INTERVAL 30 DAY) THEN s.gmv ELSE 0 END) hist_gmv30,
 SUM(CASE WHEN s.date_key>=DATE_SUB(c.cutoff,INTERVAL 60 DAY) THEN s.gmv ELSE 0 END) hist_gmv60,
 SUM(CASE WHEN s.date_key>=DATE_SUB(c.cutoff,INTERVAL 90 DAY) THEN s.gmv ELSE 0 END) hist_gmv90
 FROM cutoffs c JOIN seller_orders s ON s.date_key<c.cutoff
 JOIN fct_orders o ON o.order_id=s.order_id AND o.delivered_at>=s.purchase_at AND o.delivered_at<c.cutoff
 GROUP BY c.cutoff,s.seller_id
), product_mix AS (
 SELECT c.cutoff,i.seller_id,COALESCE(p.product_category_name,'') category_code,SUM(i.price) gmv
 FROM cutoffs c JOIN fct_order_items i ON i.date_key>=DATE_SUB(c.cutoff,INTERVAL 90 DAY) AND i.date_key<c.cutoff
 JOIN fct_orders o ON o.order_id=i.order_id AND o.delivered_at>=i.purchase_at AND o.delivered_at<c.cutoff
 LEFT JOIN dim_product p ON p.product_id=i.product_id
 GROUP BY c.cutoff,i.seller_id,category_code
), top_category AS (
 SELECT cutoff,seller_id,category_code,ROW_NUMBER() OVER(PARTITION BY cutoff,seller_id ORDER BY gmv DESC,category_code) rn
 FROM product_mix
), scored AS (
 SELECT h.*,COALESCE(NULLIF(t.category_code,''),'unknown') top_category_code,
 DATEDIFF(h.cutoff,h.last_known_purchase) gap_days,DATEDIFF(h.cutoff,h.first_known_purchase) age_days
 FROM history h LEFT JOIN top_category t ON t.cutoff=h.cutoff AND t.seller_id=h.seller_id AND t.rn=1
), future AS (
 SELECT c.cutoff,s.seller_id,
 SUM(o.delivered_at>=s.purchase_at AND o.delivered_at<DATE_ADD(c.cutoff,INTERVAL 120 DAY)) future_orders,
 SUM(CASE WHEN o.delivered_at>=s.purchase_at AND o.delivered_at<DATE_ADD(c.cutoff,INTERVAL 120 DAY) THEN s.gmv ELSE 0 END) future_gmv,
 SUM(o.delivered_at IS NULL OR o.delivered_at<s.purchase_at OR o.delivered_at>=DATE_ADD(c.cutoff,INTERVAL 120 DAY)) excluded_maturity
 FROM cutoffs c JOIN seller_orders s ON s.date_key>=c.cutoff AND s.date_key<DATE_ADD(c.cutoff,INTERVAL 90 DAY)
 JOIN fct_orders o ON o.order_id=s.order_id WHERE o.is_effective=1 GROUP BY c.cutoff,s.seller_id
), paired AS (
 SELECT s.*,COALESCE(f.future_orders,0) future_orders,COALESCE(f.future_gmv,0) future_gmv,
 COALESCE(f.excluded_maturity,0) excluded_maturity
 FROM scored s LEFT JOIN future f ON f.cutoff=s.cutoff AND f.seller_id=s.seller_id
), lenses AS (
 SELECT 'risk' profile UNION ALL SELECT 'eligible' UNION ALL SELECT 'all'
 UNION ALL SELECT 'category' UNION ALL SELECT 'backup'
), groups_labeled AS (
 SELECT p.*,l.profile,CASE l.profile
 WHEN 'risk' THEN CASE WHEN gap_days<=10 THEN '01_1_10' WHEN gap_days<=28 THEN '02_11_28'
 WHEN gap_days<=71 THEN '03_29_71' ELSE '04_72_plus' END
 WHEN 'eligible' THEN 'gap_29_plus' WHEN 'category' THEN top_category_code
 WHEN 'backup' THEN 'prior60_ge3_recent60_lower' ELSE 'all' END segment
 FROM paired p CROSS JOIN lenses l
 WHERE l.profile IN ('risk','all') OR (l.profile IN ('eligible','category') AND gap_days>=29)
 OR (l.profile='backup' AND hist_prev60>=3 AND hist_orders60<hist_prev60 AND age_days>=120)
), ranked AS (
 SELECT *, ROW_NUMBER() OVER(PARTITION BY cutoff,profile,segment ORDER BY future_gmv,seller_id) amount_rank,
 COUNT(*) OVER(PARTITION BY cutoff,profile,segment) sample_n
 FROM groups_labeled
)
SELECT cutoff,profile,segment,COUNT(*) sellers,COUNT(CASE WHEN future_orders>0 THEN 1 END) trading_sellers,
 SUM(future_orders) future_orders,SUM(future_gmv) future_gmv,SUM(excluded_maturity) excluded_maturity,
 SUM(hist_orders30) hist_orders30,SUM(hist_orders60) hist_orders60,SUM(hist_orders90) hist_orders90,
 SUM(hist_gmv30) hist_gmv30,SUM(hist_gmv60) hist_gmv60,SUM(hist_gmv90) hist_gmv90,
 SUM(age_days) age_days_sum,SUM(gap_days) gap_days_sum,
 STDDEV_SAMP(future_gmv) future_sd,
 MAX(CASE WHEN amount_rank=CEIL(sample_n*0.25) THEN future_gmv END) future_p25,
 MAX(CASE WHEN amount_rank=CEIL(sample_n*0.50) THEN future_gmv END) future_p50,
 MAX(CASE WHEN amount_rank=CEIL(sample_n*0.75) THEN future_gmv END) future_p75,
 MAX(CASE WHEN amount_rank=CEIL(sample_n*0.90) THEN future_gmv END) future_p90,
 MAX(CASE WHEN amount_rank=CEIL(sample_n*0.95) THEN future_gmv END) future_p95
FROM ranked GROUP BY cutoff,profile,segment ORDER BY cutoff,profile,segment;
