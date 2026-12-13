-- [S05_CATEGORY] 按品类独立去重。品类维度左连接，保留原码与未知、未翻译记录。
WITH periods AS (
 SELECT 'base' period_id,DATE('2017-02-01') start_date,DATE('2017-08-01') end_date
 UNION ALL SELECT 'current','2018-02-01','2018-08-01'
), i AS (
 SELECT p.period_id,f.*,d.product_category_name category_code,d.product_category_name_english category_english,
 COALESCE(d.category_unknown,1) category_unknown,COALESCE(d.translation_missing,0) translation_missing
 FROM periods p JOIN fct_order_items f ON f.date_key>=p.start_date AND f.date_key<p.end_date
 LEFT JOIN dim_product d USING(product_id) WHERE f.is_effective=1
), agg AS (
 SELECT period_id,category_code,category_english,category_unknown,translation_missing,SUM(price) gmv,
 COUNT(*) units_sold,COUNT(DISTINCT order_id) orders,COUNT(DISTINCT customer_unique_id) customers,
 COUNT(DISTINCT seller_id) sellers,COUNT(DISTINCT product_id) products
 FROM i GROUP BY period_id,category_code,category_english,category_unknown,translation_missing
), sellers AS (
 SELECT period_id,category_code,seller_id,SUM(price) seller_gmv
 FROM i GROUP BY period_id,category_code,seller_id
), hhi AS (
 SELECT period_id,category_code,
 SUM(seller_gmv*seller_gmv)/NULLIF(SUM(seller_gmv)*SUM(seller_gmv),0) seller_hhi,
 MAX(seller_gmv)/NULLIF(SUM(seller_gmv),0) largest_seller_share
 FROM sellers GROUP BY period_id,category_code
)
SELECT a.*,h.seller_hhi,h.largest_seller_share,
 a.gmv/NULLIF(a.sellers,0) gmv_per_seller,
 a.units_sold/NULLIF(a.sellers,0) units_per_seller,
 a.units_sold/NULLIF(a.products,0) units_per_product,
 a.customers/NULLIF(a.sellers,0) customers_per_seller
FROM agg a JOIN hhi h ON a.period_id=h.period_id AND a.category_code<=>h.category_code
ORDER BY a.period_id,a.gmv DESC,a.category_code;

-- [S05_OVERLAP] 独立逐实体统计覆盖类数，证明跨类相加的重计规模。
WITH i AS (
 SELECT IF(f.date_key<'2018-01-01','base','current') period_id,
 f.order_id,f.customer_unique_id,f.seller_id,
 COALESCE(d.product_category_name,'') category_code
 FROM fct_order_items f LEFT JOIN dim_product d USING(product_id)
 WHERE f.is_effective=1 AND (
 (f.date_key>='2017-02-01' AND f.date_key<'2017-08-01')
 OR (f.date_key>='2018-02-01' AND f.date_key<'2018-08-01'))
), memberships AS (
 SELECT period_id,'orders' entity_type,COUNT(DISTINCT category_code) categories FROM i GROUP BY period_id,order_id
 UNION ALL
 SELECT period_id,'customers',COUNT(DISTINCT category_code) FROM i GROUP BY period_id,customer_unique_id
 UNION ALL
 SELECT period_id,'sellers',COUNT(DISTINCT category_code) FROM i GROUP BY period_id,seller_id
)
SELECT period_id,entity_type,COUNT(*) distinct_entities,SUM(categories) category_memberships,
 SUM(categories>1) multi_category_entities
FROM memberships GROUP BY period_id,entity_type ORDER BY period_id,entity_type;
