-- 溯源检查：八张标准化表，每个源记录一一对应
SELECT 'orders' AS name, COUNT(*)=99441 AND COUNT(DISTINCT s.source_record_no)=99441
       AND SUM(r.source_record_no IS NULL)=0 AS passed, COUNT(*) AS observed
FROM stg_orders AS s LEFT JOIN raw_orders AS r ON r.source_record_no=s.source_record_no
UNION ALL
SELECT 'customers' AS name, COUNT(*)=99441 AND COUNT(DISTINCT s.source_record_no)=99441
       AND SUM(r.source_record_no IS NULL)=0 AS passed, COUNT(*) AS observed
FROM stg_customers AS s LEFT JOIN raw_customers AS r ON r.source_record_no=s.source_record_no
UNION ALL
SELECT 'order_items' AS name, COUNT(*)=112650 AND COUNT(DISTINCT s.source_record_no)=112650
       AND SUM(r.source_record_no IS NULL)=0 AS passed, COUNT(*) AS observed
FROM stg_order_items AS s LEFT JOIN raw_order_items AS r ON r.source_record_no=s.source_record_no
UNION ALL
SELECT 'order_payments' AS name, COUNT(*)=103886 AND COUNT(DISTINCT s.source_record_no)=103886
       AND SUM(r.source_record_no IS NULL)=0 AS passed, COUNT(*) AS observed
FROM stg_order_payments AS s LEFT JOIN raw_order_payments AS r ON r.source_record_no=s.source_record_no
UNION ALL
SELECT 'order_reviews' AS name, COUNT(*)=99224 AND COUNT(DISTINCT s.source_record_no)=99224
       AND SUM(r.source_record_no IS NULL)=0 AS passed, COUNT(*) AS observed
FROM stg_order_reviews AS s LEFT JOIN raw_order_reviews AS r ON r.source_record_no=s.source_record_no
UNION ALL
SELECT 'products' AS name, COUNT(*)=32951 AND COUNT(DISTINCT s.source_record_no)=32951
       AND SUM(r.source_record_no IS NULL)=0 AS passed, COUNT(*) AS observed
FROM stg_products AS s LEFT JOIN raw_products AS r ON r.source_record_no=s.source_record_no
UNION ALL
SELECT 'sellers' AS name, COUNT(*)=3095 AND COUNT(DISTINCT s.source_record_no)=3095
       AND SUM(r.source_record_no IS NULL)=0 AS passed, COUNT(*) AS observed
FROM stg_sellers AS s LEFT JOIN raw_sellers AS r ON r.source_record_no=s.source_record_no
UNION ALL
SELECT 'category_translation' AS name, COUNT(*)=71 AND COUNT(DISTINCT s.source_record_no)=71
       AND SUM(r.source_record_no IS NULL)=0 AS passed, COUNT(*) AS observed
FROM stg_category_translation AS s LEFT JOIN raw_category_translation AS r ON r.source_record_no=s.source_record_no;

-- 双事实与维度行数
SELECT 'fct_orders' AS name, COUNT(*)=99441 AS passed, COUNT(*) AS observed FROM fct_orders
UNION ALL
SELECT 'fct_order_items' AS name, COUNT(*)=112650 AS passed, COUNT(*) AS observed FROM fct_order_items
UNION ALL
SELECT 'dim_customer' AS name, COUNT(*)=96096 AS passed, COUNT(*) AS observed FROM dim_customer
UNION ALL
SELECT 'dim_seller' AS name, COUNT(*)=3095 AS passed, COUNT(*) AS observed FROM dim_seller
UNION ALL
SELECT 'dim_product' AS name, COUNT(*)=32951 AS passed, COUNT(*) AS observed FROM dim_product;

-- 事实键、维度及日期的完整匹配
SELECT '订单事实到订单、客户及日历' AS name,
       COUNT(*)=99441 AND SUM(o.order_id IS NULL OR c.customer_unique_id IS NULL OR d.date_key IS NULL)=0 AS passed,
       SUM(o.order_id IS NULL OR c.customer_unique_id IS NULL OR d.date_key IS NULL) AS observed
FROM fct_orders AS f
LEFT JOIN stg_orders AS o ON f.order_id=o.order_id
LEFT JOIN dim_customer AS c ON f.customer_unique_id=c.customer_unique_id
LEFT JOIN dim_date AS d ON f.date_key=d.date_key
UNION ALL
SELECT '明细事实到订单、明细、客户、商品、商家及日历',
       COUNT(*)=112650 AND SUM(i.order_id IS NULL OR o.order_id IS NULL OR p.product_id IS NULL OR s.seller_id IS NULL OR c.customer_unique_id IS NULL OR d.date_key IS NULL)=0,
       SUM(i.order_id IS NULL OR o.order_id IS NULL OR p.product_id IS NULL OR s.seller_id IS NULL OR c.customer_unique_id IS NULL OR d.date_key IS NULL)
FROM fct_order_items AS f
LEFT JOIN stg_order_items AS i ON f.order_id=i.order_id AND f.order_item_id=i.order_item_id AND f.source_record_no=i.source_record_no
LEFT JOIN stg_orders AS o ON f.order_id=o.order_id
LEFT JOIN dim_product AS p ON f.product_id=p.product_id
LEFT JOIN dim_seller AS s ON f.seller_id=s.seller_id
LEFT JOIN dim_customer AS c ON f.customer_unique_id=c.customer_unique_id
LEFT JOIN dim_date AS d ON f.date_key=d.date_key;

-- 已核验控制、缺失及异常基准
SELECT '商品价格（明细）' AS name, (SUM(price))=13591643.70 AS passed, SUM(price) AS observed FROM fct_order_items
UNION ALL
SELECT '运费（明细）' AS name, (SUM(freight_value))=2251909.54 AS passed, SUM(freight_value) AS observed FROM fct_order_items
UNION ALL
SELECT '商品价格（订单）' AS name, (SUM(price_total))=13591643.70 AS passed, SUM(price_total) AS observed FROM fct_orders
UNION ALL
SELECT '运费（订单）' AS name, (SUM(freight_total))=2251909.54 AS passed, SUM(freight_total) AS observed FROM fct_orders
UNION ALL
SELECT '支付（订单）' AS name, (SUM(payment_total))=16008872.12 AS passed, SUM(payment_total) AS observed FROM fct_orders
UNION ALL
SELECT '全局控制差（仅汇总）' AS name, (SUM(payment_total)-SUM(price_total)-SUM(freight_total))=165318.88 AS passed, SUM(payment_total)-SUM(price_total)-SUM(freight_total) AS observed FROM fct_orders
UNION ALL
SELECT '已送达订单' AS name, (SUM(is_effective))=96478 AS passed, SUM(is_effective) AS observed FROM fct_orders
UNION ALL
SELECT '已送达商品价格（订单）' AS name, (SUM(CASE WHEN is_effective=1 THEN price_total END))=13221498.11 AS passed, SUM(CASE WHEN is_effective=1 THEN price_total END) AS observed FROM fct_orders
UNION ALL
SELECT '已送达商品价格（明细）' AS name, (SUM(CASE WHEN is_effective=1 THEN price END))=13221498.11 AS passed, SUM(CASE WHEN is_effective=1 THEN price END) AS observed FROM fct_order_items
UNION ALL
SELECT '仅缺商品支付' AS name, (SUM(CASE WHEN item_missing=1 AND payment_missing=0 THEN payment_total END))=162591.95 AS passed, SUM(CASE WHEN item_missing=1 AND payment_missing=0 THEN payment_total END) AS observed FROM fct_orders
UNION ALL
SELECT '仅缺支付商品运费' AS name, (SUM(CASE WHEN item_missing=0 AND payment_missing=1 THEN price_total+freight_total END))=143.46 AS passed, SUM(CASE WHEN item_missing=0 AND payment_missing=1 THEN price_total+freight_total END) AS observed FROM fct_orders
UNION ALL
SELECT '双侧具备差额' AS name, (SUM(amount_difference))=2870.39 AS passed, SUM(amount_difference) AS observed FROM fct_orders
UNION ALL
SELECT '双侧价差订单' AS name, (SUM(CASE WHEN amount_difference<>0 THEN 1 ELSE 0 END))=576 AS passed, SUM(CASE WHEN amount_difference<>0 THEN 1 ELSE 0 END) AS observed FROM fct_orders
UNION ALL
SELECT '微小差额订单' AS name, (SUM(amount_minor_difference))=273 AS passed, SUM(amount_minor_difference) AS observed FROM fct_orders
UNION ALL
SELECT '缺明细订单' AS name, (SUM(item_missing))=775 AS passed, SUM(item_missing) AS observed FROM fct_orders
UNION ALL
SELECT '缺支付订单' AS name, (SUM(payment_missing))=1 AS passed, SUM(payment_missing) AS observed FROM fct_orders
UNION ALL
SELECT '缺评价订单' AS name, (SUM(review_missing))=768 AS passed, SUM(review_missing) AS observed FROM fct_orders
UNION ALL
SELECT '多评价订单' AS name, (SUM(multiple_reviews))=547 AS passed, SUM(multiple_reviews) AS observed FROM fct_orders
UNION ALL
SELECT '各评价明细按订单加总' AS name, (SUM(review_count))=99224 AS passed, SUM(review_count) AS observed FROM fct_orders
UNION ALL
SELECT '缺批准时间' AS name, (SUM(approved_at_missing))=160 AS passed, SUM(approved_at_missing) AS observed FROM stg_orders
UNION ALL
SELECT '缺交运时间' AS name, (SUM(carrier_at_missing))=1783 AS passed, SUM(carrier_at_missing) AS observed FROM stg_orders
UNION ALL
SELECT '缺送达时间' AS name, (SUM(delivered_at_missing))=2965 AS passed, SUM(delivered_at_missing) AS observed FROM stg_orders
UNION ALL
SELECT '交运前负时间' AS name, (SUM(pre_ship_negative))=166 AS passed, SUM(pre_ship_negative) AS observed FROM fct_orders
UNION ALL
SELECT '批准至交运负时间' AS name, (SUM(post_approval_negative))=1359 AS passed, SUM(post_approval_negative) AS observed FROM fct_orders
UNION ALL
SELECT '运输负时间' AS name, (SUM(transit_negative))=23 AS passed, SUM(transit_negative) AS observed FROM fct_orders
UNION ALL
SELECT '批准至送达负间隔（标准层）' AS name, (SUM(CASE WHEN delivered_at<approved_at THEN 1 ELSE 0 END))=61 AS passed, SUM(CASE WHEN delivered_at<approved_at THEN 1 ELSE 0 END) AS observed FROM stg_orders
UNION ALL
SELECT '异常发货截止' AS name, (SUM(shipping_after_source_period))=4 AS passed, SUM(shipping_after_source_period) AS observed FROM stg_order_items
UNION ALL
SELECT '订单日期格式无异常' AS name, (SUM(purchase_at_invalid+approved_at_invalid+carrier_at_invalid+delivered_at_invalid+estimated_at_invalid))=0 AS passed, SUM(purchase_at_invalid+approved_at_invalid+carrier_at_invalid+delivered_at_invalid+estimated_at_invalid) AS observed FROM stg_orders
UNION ALL
SELECT '截止日期格式无异常' AS name, (SUM(shipping_limit_at_invalid))=0 AS passed, SUM(shipping_limit_at_invalid) AS observed FROM stg_order_items
UNION ALL
SELECT '评价日期格式无异常' AS name, (SUM(review_created_at_invalid+review_answered_at_invalid))=0 AS passed, SUM(review_created_at_invalid+review_answered_at_invalid) AS observed FROM stg_order_reviews
UNION ALL
SELECT '无效评分' AS name, (SUM(review_score_invalid))=0 AS passed, SUM(review_score_invalid) AS observed FROM stg_order_reviews
UNION ALL
SELECT '评价作答早于创建' AS name, (SUM(review_answer_negative))=0 AS passed, SUM(review_answer_negative) AS observed FROM stg_order_reviews
UNION ALL
SELECT '商品金额格式无异常' AS name, (SUM(price_invalid+freight_value_invalid))=0 AS passed, SUM(price_invalid+freight_value_invalid) AS observed FROM stg_order_items
UNION ALL
SELECT '支付金额格式无异常' AS name, (SUM(payment_value_invalid))=0 AS passed, SUM(payment_value_invalid) AS observed FROM stg_order_payments
UNION ALL
SELECT '商品属性格式无异常' AS name, (SUM(product_attributes_invalid))=0 AS passed, SUM(product_attributes_invalid) AS observed FROM stg_products
UNION ALL
SELECT '有效准时率候选分母' AS name, (COUNT(on_time))=96470 AS passed, COUNT(on_time) AS observed FROM fct_orders
UNION ALL
SELECT '原品类缺失商品' AS name, (SUM(category_unknown))=610 AS passed, SUM(category_unknown) AS observed FROM dim_product
UNION ALL
SELECT '翻译缺失商品' AS name, (SUM(translation_missing))=13 AS passed, SUM(translation_missing) AS observed FROM dim_product
UNION ALL
SELECT '品类左连保留总额' AS name, (SUM(i.price))=13591643.70 AS passed, SUM(i.price) AS observed FROM fct_order_items AS i LEFT JOIN dim_product AS p ON p.product_id=i.product_id
UNION ALL
SELECT '品类左连保留行数' AS name, (COUNT(*))=112650 AS passed, COUNT(*) AS observed FROM fct_order_items AS i LEFT JOIN dim_product AS p ON p.product_id=i.product_id
UNION ALL
SELECT '原品类缺失金额' AS name, (SUM(CASE WHEN p.category_unknown=1 THEN i.price END))=179535.28 AS passed, SUM(CASE WHEN p.category_unknown=1 THEN i.price END) AS observed FROM fct_order_items AS i LEFT JOIN dim_product AS p ON p.product_id=i.product_id
UNION ALL
SELECT '翻译缺失金额' AS name, (SUM(CASE WHEN p.translation_missing=1 THEN i.price END))=5514.48 AS passed, SUM(CASE WHEN p.translation_missing=1 THEN i.price END) AS observed FROM fct_order_items AS i LEFT JOIN dim_product AS p ON p.product_id=i.product_id;

-- 缺侧保持未观测及全局差额分解
SELECT '缺交易侧金额及全局差额分解' AS name,
       SUM(CASE WHEN item_missing=1 AND (price_total IS NOT NULL OR freight_total IS NOT NULL) THEN 1 ELSE 0 END)=0
       AND SUM(CASE WHEN payment_missing=1 AND payment_total IS NOT NULL THEN 1 ELSE 0 END)=0
       AND SUM(CASE WHEN (item_missing=1 OR payment_missing=1) AND amount_difference IS NOT NULL THEN 1 ELSE 0 END)=0
       AND SUM(amount_difference) + SUM(CASE WHEN item_missing=1 AND payment_missing=0 THEN payment_total ELSE 0 END)
           - SUM(CASE WHEN item_missing=0 AND payment_missing=1 THEN price_total+freight_total ELSE 0 END)=165318.88 AS passed,
       SUM(amount_difference) AS observed FROM fct_orders;

-- 同一教学订单，预聚合避免商品、支付及评分组合乘积
SELECT '8 行教学案例聚合到订单事实一行' AS name,
       COUNT(*)=1 AND MAX(item_count)=2 AND MAX(payment_count)=2 AND MAX(review_count)=2
       AND MAX(price_total)=282.63 AND MAX(payment_total)=316.60 AS passed, COUNT(*) AS observed
FROM fct_orders WHERE LEFT(SHA2(CAST(order_id AS BINARY),256),12)='fe86073d4dfb';

-- 日历范围及跨期 GMV 一致性，采用日期键和同一合格状态
WITH a AS (
    SELECT YEAR(date_key) AS y,MONTH(date_key) AS m,SUM(price_total) AS amount FROM fct_orders
    WHERE is_effective=1 GROUP BY YEAR(date_key),MONTH(date_key)
), b AS (
    SELECT YEAR(date_key) AS y,MONTH(date_key) AS m,SUM(price) AS amount FROM fct_order_items
    WHERE is_effective=1 GROUP BY YEAR(date_key),MONTH(date_key)
), differences AS (
    SELECT a.y,a.m FROM a LEFT JOIN b ON a.y=b.y AND a.m=b.m WHERE NOT (a.amount <=> b.amount)
    UNION ALL SELECT b.y,b.m FROM b LEFT JOIN a ON a.y=b.y AND a.m=b.m WHERE a.y IS NULL
)
SELECT '逐月项目定义GMV一致' AS name, COUNT(*)=0 AS passed, COUNT(*) AS observed FROM differences
UNION ALL
SELECT '连续日历及下单边界',MIN(date_key)='2016-09-04' AND MAX(date_key)='2018-10-17'
       AND COUNT(*)=DATEDIFF(MAX(date_key),MIN(date_key))+1,COUNT(*) FROM dim_date;

-- 履约时长诊断分位数，任何长间隔保留
WITH durations AS (
    SELECT 'approval' AS metric, approval_seconds AS duration_seconds FROM fct_orders WHERE approval_seconds IS NOT NULL
    UNION ALL SELECT 'post_approval' AS metric, post_approval_seconds AS duration_seconds FROM fct_orders WHERE post_approval_seconds IS NOT NULL
    UNION ALL SELECT 'pre_ship' AS metric, pre_ship_seconds AS duration_seconds FROM fct_orders WHERE pre_ship_seconds IS NOT NULL
    UNION ALL SELECT 'transit' AS metric, transit_seconds AS duration_seconds FROM fct_orders WHERE transit_seconds IS NOT NULL
    UNION ALL SELECT 'end_to_end' AS metric, end_to_end_seconds AS duration_seconds FROM fct_orders WHERE end_to_end_seconds IS NOT NULL
), ranks AS (
    SELECT metric,duration_seconds,ROW_NUMBER() OVER (PARTITION BY metric ORDER BY duration_seconds) AS rn,
           COUNT(*) OVER (PARTITION BY metric) AS n FROM durations
)
SELECT metric,MAX(n) AS valid_count,MAX(duration_seconds) AS max_seconds,
       MAX(CASE WHEN rn=CEIL(n*0.50) THEN duration_seconds END) AS p50_seconds,
       MAX(CASE WHEN rn=CEIL(n*0.95) THEN duration_seconds END) AS p95_seconds,
       MAX(CASE WHEN rn=CEIL(n*0.99) THEN duration_seconds END) AS p99_seconds
FROM ranks GROUP BY metric ORDER BY metric;

-- 性能核验：首版事实典型查询执行计划
EXPLAIN SELECT SUM(price) FROM fct_order_items
WHERE seller_id=(SELECT MIN(seller_id) FROM dim_seller)
  AND date_key >= '2018-02-01' AND date_key < '2018-08-01';

-- 性能核验：订单期间和状态查询执行计划
EXPLAIN SELECT COUNT(*) FROM fct_orders
WHERE date_key >= '2018-02-01' AND date_key < '2018-08-01' AND order_status='delivered';
