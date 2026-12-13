-- Phase 02 Task 05–06，只读质量诊断。金额断言先于其他金额计算。
-- 所有表均指向预先选定的 olist_business_analytics 项目库。
-- 审计阈值仅用于标记。日期分布按下单时间分组而非状态事件发生时间。

-- Q01 金额合法性、精度和控制总额。任一非法值均须停止后续金额对账。
WITH values_raw AS (
    SELECT 'price' AS field_name, price AS value_text FROM raw_order_items
    UNION ALL SELECT 'freight_value', freight_value FROM raw_order_items
    UNION ALL SELECT 'payment_value', payment_value FROM raw_order_payments
), parsed AS (
    SELECT field_name, CASE WHEN REGEXP_LIKE(value_text, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(value_text, '[^+0-9.-]') THEN CAST(value_text AS DECIMAL(12,2)) END AS amount FROM values_raw
)
SELECT field_name, COUNT(*) AS input_rows, COUNT(*)-COUNT(amount) AS invalid_rows,
       SUM(CASE WHEN amount=0 THEN 1 ELSE 0 END) AS zero_rows,
       SUM(CASE WHEN amount<0 THEN 1 ELSE 0 END) AS negative_rows,
       SUM(CASE WHEN amount>1000 THEN 1 ELSE 0 END) AS high_rows,
       SUM(amount) AS amount_total, MIN(amount) AS min_amount, MAX(amount) AS max_amount
FROM parsed GROUP BY field_name ORDER BY field_name;

-- Q02 候选键审查。缺失组不计入有效不同值或有效重复组。
SELECT 'orders' AS table_name, 'order_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_orders
    GROUP BY ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$'))), CAST(order_id AS BINARY)
) AS g
UNION ALL
SELECT 'orders' AS table_name, 'customer_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((customer_id IS NOT NULL AND NOT REGEXP_LIKE(customer_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_orders
    GROUP BY ((customer_id IS NOT NULL AND NOT REGEXP_LIKE(customer_id, '^[[:space:]]*$'))), CAST(customer_id AS BINARY)
) AS g
UNION ALL
SELECT 'customers' AS table_name, 'customer_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((customer_id IS NOT NULL AND NOT REGEXP_LIKE(customer_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_customers
    GROUP BY ((customer_id IS NOT NULL AND NOT REGEXP_LIKE(customer_id, '^[[:space:]]*$'))), CAST(customer_id AS BINARY)
) AS g
UNION ALL
SELECT 'customers' AS table_name, 'customer_unique_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((customer_unique_id IS NOT NULL AND NOT REGEXP_LIKE(customer_unique_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_customers
    GROUP BY ((customer_unique_id IS NOT NULL AND NOT REGEXP_LIKE(customer_unique_id, '^[[:space:]]*$'))), CAST(customer_unique_id AS BINARY)
) AS g
UNION ALL
SELECT 'order_items' AS table_name, 'order_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_order_items
    GROUP BY ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$'))), CAST(order_id AS BINARY)
) AS g
UNION ALL
SELECT 'order_items' AS table_name, 'order_item_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((order_item_id IS NOT NULL AND NOT REGEXP_LIKE(order_item_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_order_items
    GROUP BY ((order_item_id IS NOT NULL AND NOT REGEXP_LIKE(order_item_id, '^[[:space:]]*$'))), CAST(order_item_id AS BINARY)
) AS g
UNION ALL
SELECT 'order_items' AS table_name, 'order_id+order_item_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$')) AND (order_item_id IS NOT NULL AND NOT REGEXP_LIKE(order_item_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_order_items
    GROUP BY ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$')) AND (order_item_id IS NOT NULL AND NOT REGEXP_LIKE(order_item_id, '^[[:space:]]*$'))), CAST(order_id AS BINARY), CAST(order_item_id AS BINARY)
) AS g
UNION ALL
SELECT 'order_payments' AS table_name, 'order_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_order_payments
    GROUP BY ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$'))), CAST(order_id AS BINARY)
) AS g
UNION ALL
SELECT 'order_payments' AS table_name, 'payment_sequential' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((payment_sequential IS NOT NULL AND NOT REGEXP_LIKE(payment_sequential, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_order_payments
    GROUP BY ((payment_sequential IS NOT NULL AND NOT REGEXP_LIKE(payment_sequential, '^[[:space:]]*$'))), CAST(payment_sequential AS BINARY)
) AS g
UNION ALL
SELECT 'order_payments' AS table_name, 'order_id+payment_sequential' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$')) AND (payment_sequential IS NOT NULL AND NOT REGEXP_LIKE(payment_sequential, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_order_payments
    GROUP BY ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$')) AND (payment_sequential IS NOT NULL AND NOT REGEXP_LIKE(payment_sequential, '^[[:space:]]*$'))), CAST(order_id AS BINARY), CAST(payment_sequential AS BINARY)
) AS g
UNION ALL
SELECT 'order_reviews' AS table_name, 'order_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_order_reviews
    GROUP BY ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$'))), CAST(order_id AS BINARY)
) AS g
UNION ALL
SELECT 'order_reviews' AS table_name, 'review_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((review_id IS NOT NULL AND NOT REGEXP_LIKE(review_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_order_reviews
    GROUP BY ((review_id IS NOT NULL AND NOT REGEXP_LIKE(review_id, '^[[:space:]]*$'))), CAST(review_id AS BINARY)
) AS g
UNION ALL
SELECT 'order_reviews' AS table_name, 'order_id+review_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$')) AND (review_id IS NOT NULL AND NOT REGEXP_LIKE(review_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_order_reviews
    GROUP BY ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$')) AND (review_id IS NOT NULL AND NOT REGEXP_LIKE(review_id, '^[[:space:]]*$'))), CAST(order_id AS BINARY), CAST(review_id AS BINARY)
) AS g
UNION ALL
SELECT 'order_reviews' AS table_name, 'order_id+review_id+review_creation_date+review_answer_timestamp' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$')) AND (review_id IS NOT NULL AND NOT REGEXP_LIKE(review_id, '^[[:space:]]*$')) AND (review_creation_date IS NOT NULL AND NOT REGEXP_LIKE(review_creation_date, '^[[:space:]]*$')) AND (review_answer_timestamp IS NOT NULL AND NOT REGEXP_LIKE(review_answer_timestamp, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_order_reviews
    GROUP BY ((order_id IS NOT NULL AND NOT REGEXP_LIKE(order_id, '^[[:space:]]*$')) AND (review_id IS NOT NULL AND NOT REGEXP_LIKE(review_id, '^[[:space:]]*$')) AND (review_creation_date IS NOT NULL AND NOT REGEXP_LIKE(review_creation_date, '^[[:space:]]*$')) AND (review_answer_timestamp IS NOT NULL AND NOT REGEXP_LIKE(review_answer_timestamp, '^[[:space:]]*$'))), CAST(order_id AS BINARY), CAST(review_id AS BINARY), CAST(review_creation_date AS BINARY), CAST(review_answer_timestamp AS BINARY)
) AS g
UNION ALL
SELECT 'products' AS table_name, 'product_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((product_id IS NOT NULL AND NOT REGEXP_LIKE(product_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_products
    GROUP BY ((product_id IS NOT NULL AND NOT REGEXP_LIKE(product_id, '^[[:space:]]*$'))), CAST(product_id AS BINARY)
) AS g
UNION ALL
SELECT 'sellers' AS table_name, 'seller_id' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((seller_id IS NOT NULL AND NOT REGEXP_LIKE(seller_id, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_sellers
    GROUP BY ((seller_id IS NOT NULL AND NOT REGEXP_LIKE(seller_id, '^[[:space:]]*$'))), CAST(seller_id AS BINARY)
) AS g
UNION ALL
SELECT 'category_translation' AS table_name, 'product_category_name' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((product_category_name IS NOT NULL AND NOT REGEXP_LIKE(product_category_name, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_category_translation
    GROUP BY ((product_category_name IS NOT NULL AND NOT REGEXP_LIKE(product_category_name, '^[[:space:]]*$'))), CAST(product_category_name AS BINARY)
) AS g
UNION ALL
SELECT 'geolocation' AS table_name, 'geolocation_zip_code_prefix' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((geolocation_zip_code_prefix IS NOT NULL AND NOT REGEXP_LIKE(geolocation_zip_code_prefix, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_geolocation
    GROUP BY ((geolocation_zip_code_prefix IS NOT NULL AND NOT REGEXP_LIKE(geolocation_zip_code_prefix, '^[[:space:]]*$'))), CAST(geolocation_zip_code_prefix AS BINARY)
) AS g
UNION ALL
SELECT 'geolocation' AS table_name, 'geolocation_zip_code_prefix+geolocation_city+geolocation_state' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((geolocation_zip_code_prefix IS NOT NULL AND NOT REGEXP_LIKE(geolocation_zip_code_prefix, '^[[:space:]]*$')) AND (geolocation_city IS NOT NULL AND NOT REGEXP_LIKE(geolocation_city, '^[[:space:]]*$')) AND (geolocation_state IS NOT NULL AND NOT REGEXP_LIKE(geolocation_state, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_geolocation
    GROUP BY ((geolocation_zip_code_prefix IS NOT NULL AND NOT REGEXP_LIKE(geolocation_zip_code_prefix, '^[[:space:]]*$')) AND (geolocation_city IS NOT NULL AND NOT REGEXP_LIKE(geolocation_city, '^[[:space:]]*$')) AND (geolocation_state IS NOT NULL AND NOT REGEXP_LIKE(geolocation_state, '^[[:space:]]*$'))), CAST(geolocation_zip_code_prefix AS BINARY), CAST(geolocation_city AS BINARY), CAST(geolocation_state AS BINARY)
) AS g
UNION ALL
SELECT 'geolocation' AS table_name, 'geolocation_zip_code_prefix+geolocation_lat+geolocation_lng' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((geolocation_zip_code_prefix IS NOT NULL AND NOT REGEXP_LIKE(geolocation_zip_code_prefix, '^[[:space:]]*$')) AND (geolocation_lat IS NOT NULL AND NOT REGEXP_LIKE(geolocation_lat, '^[[:space:]]*$')) AND (geolocation_lng IS NOT NULL AND NOT REGEXP_LIKE(geolocation_lng, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_geolocation
    GROUP BY ((geolocation_zip_code_prefix IS NOT NULL AND NOT REGEXP_LIKE(geolocation_zip_code_prefix, '^[[:space:]]*$')) AND (geolocation_lat IS NOT NULL AND NOT REGEXP_LIKE(geolocation_lat, '^[[:space:]]*$')) AND (geolocation_lng IS NOT NULL AND NOT REGEXP_LIKE(geolocation_lng, '^[[:space:]]*$'))), CAST(geolocation_zip_code_prefix AS BINARY), CAST(geolocation_lat AS BINARY), CAST(geolocation_lng AS BINARY)
) AS g
UNION ALL
SELECT 'geolocation' AS table_name, 'geolocation_zip_code_prefix+geolocation_lat+geolocation_lng+geolocation_city+geolocation_state' AS candidate_key,
       SUM(n) AS checked_rows, SUM(CASE WHEN ok_key=0 THEN n ELSE 0 END) AS missing_rows,
       SUM(ok_key=1) AS distinct_valid_keys, SUM(ok_key=1 AND n>1) AS repeated_groups,
       SUM(CASE WHEN ok_key=1 THEN n-1 ELSE 0 END) AS extra_rows
FROM (
    SELECT ((geolocation_zip_code_prefix IS NOT NULL AND NOT REGEXP_LIKE(geolocation_zip_code_prefix, '^[[:space:]]*$')) AND (geolocation_lat IS NOT NULL AND NOT REGEXP_LIKE(geolocation_lat, '^[[:space:]]*$')) AND (geolocation_lng IS NOT NULL AND NOT REGEXP_LIKE(geolocation_lng, '^[[:space:]]*$')) AND (geolocation_city IS NOT NULL AND NOT REGEXP_LIKE(geolocation_city, '^[[:space:]]*$')) AND (geolocation_state IS NOT NULL AND NOT REGEXP_LIKE(geolocation_state, '^[[:space:]]*$'))) AS ok_key, COUNT(*) AS n
    FROM raw_geolocation
    GROUP BY ((geolocation_zip_code_prefix IS NOT NULL AND NOT REGEXP_LIKE(geolocation_zip_code_prefix, '^[[:space:]]*$')) AND (geolocation_lat IS NOT NULL AND NOT REGEXP_LIKE(geolocation_lat, '^[[:space:]]*$')) AND (geolocation_lng IS NOT NULL AND NOT REGEXP_LIKE(geolocation_lng, '^[[:space:]]*$')) AND (geolocation_city IS NOT NULL AND NOT REGEXP_LIKE(geolocation_city, '^[[:space:]]*$')) AND (geolocation_state IS NOT NULL AND NOT REGEXP_LIKE(geolocation_state, '^[[:space:]]*$'))), CAST(geolocation_zip_code_prefix AS BINARY), CAST(geolocation_lat AS BINARY), CAST(geolocation_lng AS BINARY), CAST(geolocation_city AS BINARY), CAST(geolocation_state AS BINARY)
) AS g;

-- Q03 按状态计算各类缺明细。分母是该状态全部订单。
WITH items AS (
    SELECT CAST(order_id AS BINARY) AS k, COUNT(*) AS n,
           SUM(CASE WHEN REGEXP_LIKE(price, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(price, '[^+0-9.-]') THEN CAST(price AS DECIMAL(12,2)) END) AS price_total,
           SUM(CASE WHEN REGEXP_LIKE(freight_value, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(freight_value, '[^+0-9.-]') THEN CAST(freight_value AS DECIMAL(12,2)) END) AS freight_total
    FROM raw_order_items GROUP BY CAST(order_id AS BINARY)
), payments AS (
    SELECT CAST(order_id AS BINARY) AS k, COUNT(*) AS n,
           SUM(CASE WHEN REGEXP_LIKE(payment_value, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(payment_value, '[^+0-9.-]') THEN CAST(payment_value AS DECIMAL(12,2)) END) AS payment_total
    FROM raw_order_payments GROUP BY CAST(order_id AS BINARY)
), reviews AS (
    SELECT CAST(order_id AS BINARY) AS k, COUNT(*) AS n
    FROM raw_order_reviews GROUP BY CAST(order_id AS BINARY)
), order_checks AS (
    SELECT CAST(o.order_id AS BINARY) AS k, CAST(o.customer_id AS BINARY) AS customer_key,
           o.order_status, i.n AS item_count, p.n AS payment_count, r.n AS review_count,
           i.price_total, i.freight_total, p.payment_total,
           CASE WHEN i.n IS NOT NULL AND p.n IS NOT NULL
                THEN p.payment_total-i.price_total-i.freight_total END AS amount_delta,
           CASE WHEN i.n IS NULL AND p.n IS NULL THEN '双方缺失'
                WHEN i.n IS NULL THEN '仅缺商品明细'
                WHEN p.n IS NULL THEN '仅缺支付'
                WHEN p.payment_total > i.price_total+i.freight_total THEN '支付较高'
                WHEN p.payment_total < i.price_total+i.freight_total THEN '支付较低'
                ELSE '金额相等' END AS reconciliation_class
    FROM raw_orders AS o
    LEFT JOIN items AS i ON CAST(o.order_id AS BINARY)=i.k
    LEFT JOIN payments AS p ON CAST(o.order_id AS BINARY)=p.k
    LEFT JOIN reviews AS r ON CAST(o.order_id AS BINARY)=r.k
)
SELECT order_status,COUNT(*) AS order_count,
       SUM(item_count IS NULL) AS missing_items,
       SUM(payment_count IS NULL) AS missing_payments,
       SUM(review_count IS NULL) AS missing_reviews,
       ROUND(100*SUM(item_count IS NULL)/COUNT(*),6) AS pct_missing_items,
       ROUND(100*SUM(payment_count IS NULL)/COUNT(*),6) AS pct_missing_payments,
       ROUND(100*SUM(review_count IS NULL)/COUNT(*),6) AS pct_missing_reviews
FROM order_checks GROUP BY order_status ORDER BY order_status;

-- Q04 按状态与订单对账类别汇总。双方存在才计算订单差额。
WITH items AS (
    SELECT CAST(order_id AS BINARY) AS k, COUNT(*) AS n,
           SUM(CASE WHEN REGEXP_LIKE(price, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(price, '[^+0-9.-]') THEN CAST(price AS DECIMAL(12,2)) END) AS price_total,
           SUM(CASE WHEN REGEXP_LIKE(freight_value, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(freight_value, '[^+0-9.-]') THEN CAST(freight_value AS DECIMAL(12,2)) END) AS freight_total
    FROM raw_order_items GROUP BY CAST(order_id AS BINARY)
), payments AS (
    SELECT CAST(order_id AS BINARY) AS k, COUNT(*) AS n,
           SUM(CASE WHEN REGEXP_LIKE(payment_value, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(payment_value, '[^+0-9.-]') THEN CAST(payment_value AS DECIMAL(12,2)) END) AS payment_total
    FROM raw_order_payments GROUP BY CAST(order_id AS BINARY)
), reviews AS (
    SELECT CAST(order_id AS BINARY) AS k, COUNT(*) AS n
    FROM raw_order_reviews GROUP BY CAST(order_id AS BINARY)
), order_checks AS (
    SELECT CAST(o.order_id AS BINARY) AS k, CAST(o.customer_id AS BINARY) AS customer_key,
           o.order_status, i.n AS item_count, p.n AS payment_count, r.n AS review_count,
           i.price_total, i.freight_total, p.payment_total,
           CASE WHEN i.n IS NOT NULL AND p.n IS NOT NULL
                THEN p.payment_total-i.price_total-i.freight_total END AS amount_delta,
           CASE WHEN i.n IS NULL AND p.n IS NULL THEN '双方缺失'
                WHEN i.n IS NULL THEN '仅缺商品明细'
                WHEN p.n IS NULL THEN '仅缺支付'
                WHEN p.payment_total > i.price_total+i.freight_total THEN '支付较高'
                WHEN p.payment_total < i.price_total+i.freight_total THEN '支付较低'
                ELSE '金额相等' END AS reconciliation_class
    FROM raw_orders AS o
    LEFT JOIN items AS i ON CAST(o.order_id AS BINARY)=i.k
    LEFT JOIN payments AS p ON CAST(o.order_id AS BINARY)=p.k
    LEFT JOIN reviews AS r ON CAST(o.order_id AS BINARY)=r.k
)
SELECT reconciliation_class, order_status, COUNT(*) AS order_count,
       SUM(price_total) AS observed_price, SUM(freight_total) AS observed_freight,
       SUM(payment_total) AS observed_payment, SUM(amount_delta) AS both_present_delta
FROM order_checks GROUP BY reconciliation_class,order_status
ORDER BY reconciliation_class,order_status;

-- Q05 异常影响。商家计数单独聚合，避免商家多行放大订单金额。
WITH items AS (
    SELECT CAST(order_id AS BINARY) AS k, COUNT(*) AS n,
           SUM(CASE WHEN REGEXP_LIKE(price, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(price, '[^+0-9.-]') THEN CAST(price AS DECIMAL(12,2)) END) AS price_total,
           SUM(CASE WHEN REGEXP_LIKE(freight_value, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(freight_value, '[^+0-9.-]') THEN CAST(freight_value AS DECIMAL(12,2)) END) AS freight_total
    FROM raw_order_items GROUP BY CAST(order_id AS BINARY)
), payments AS (
    SELECT CAST(order_id AS BINARY) AS k, COUNT(*) AS n,
           SUM(CASE WHEN REGEXP_LIKE(payment_value, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(payment_value, '[^+0-9.-]') THEN CAST(payment_value AS DECIMAL(12,2)) END) AS payment_total
    FROM raw_order_payments GROUP BY CAST(order_id AS BINARY)
), reviews AS (
    SELECT CAST(order_id AS BINARY) AS k, COUNT(*) AS n
    FROM raw_order_reviews GROUP BY CAST(order_id AS BINARY)
), order_checks AS (
    SELECT CAST(o.order_id AS BINARY) AS k, CAST(o.customer_id AS BINARY) AS customer_key,
           o.order_status, i.n AS item_count, p.n AS payment_count, r.n AS review_count,
           i.price_total, i.freight_total, p.payment_total,
           CASE WHEN i.n IS NOT NULL AND p.n IS NOT NULL
                THEN p.payment_total-i.price_total-i.freight_total END AS amount_delta,
           CASE WHEN i.n IS NULL AND p.n IS NULL THEN '双方缺失'
                WHEN i.n IS NULL THEN '仅缺商品明细'
                WHEN p.n IS NULL THEN '仅缺支付'
                WHEN p.payment_total > i.price_total+i.freight_total THEN '支付较高'
                WHEN p.payment_total < i.price_total+i.freight_total THEN '支付较低'
                ELSE '金额相等' END AS reconciliation_class
    FROM raw_orders AS o
    LEFT JOIN items AS i ON CAST(o.order_id AS BINARY)=i.k
    LEFT JOIN payments AS p ON CAST(o.order_id AS BINARY)=p.k
    LEFT JOIN reviews AS r ON CAST(o.order_id AS BINARY)=r.k
), issues AS (
    SELECT '无商品明细' AS issue,k FROM order_checks WHERE item_count IS NULL
    UNION ALL SELECT '无支付',k FROM order_checks WHERE payment_count IS NULL
    UNION ALL SELECT '无评价',k FROM order_checks WHERE review_count IS NULL
    UNION ALL SELECT '多评价订单',k FROM order_checks WHERE review_count>1
    UNION ALL SELECT reconciliation_class,k FROM order_checks
), order_impact AS (
    SELECT x.issue, COUNT(*) AS order_count,
           COUNT(DISTINCT CAST(c.customer_unique_id AS BINARY)) AS unique_customers,
           COUNT(o.item_count) AS orders_with_items, SUM(o.price_total) AS observed_price
    FROM issues AS x JOIN order_checks AS o ON x.k=o.k
    LEFT JOIN raw_customers AS c ON o.customer_key=CAST(c.customer_id AS BINARY)
    GROUP BY x.issue
), seller_impact AS (
    SELECT x.issue, COUNT(DISTINCT CAST(i.seller_id AS BINARY)) AS visible_sellers
    FROM issues AS x JOIN raw_order_items AS i ON x.k=CAST(i.order_id AS BINARY)
    GROUP BY x.issue
)
SELECT o.*, COALESCE(s.visible_sellers,0) AS visible_sellers FROM order_impact AS o
LEFT JOIN seller_impact AS s ON o.issue=s.issue ORDER BY o.issue;

-- Q06 日期字段缺失、格式/历法异常。逐字段逐状态输出。
WITH raw_dates AS (
    SELECT order_status, 'order_purchase_timestamp' AS field_name, order_purchase_timestamp AS raw_value FROM raw_orders
    UNION ALL
    SELECT order_status, 'order_approved_at' AS field_name, order_approved_at AS raw_value FROM raw_orders
    UNION ALL
    SELECT order_status, 'order_delivered_carrier_date' AS field_name, order_delivered_carrier_date AS raw_value FROM raw_orders
    UNION ALL
    SELECT order_status, 'order_delivered_customer_date' AS field_name, order_delivered_customer_date AS raw_value FROM raw_orders
    UNION ALL
    SELECT order_status, 'order_estimated_delivery_date' AS field_name, order_estimated_delivery_date AS raw_value FROM raw_orders
), parsed AS (
    SELECT order_status,field_name,raw_value,CASE WHEN REGEXP_LIKE(raw_value, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') AND CHAR_LENGTH(raw_value)=19 THEN
          CASE WHEN CAST(SUBSTRING(raw_value,9,2) AS UNSIGNED) <= DAY(LAST_DAY(CONCAT(LEFT(raw_value,7),'-01')))
               THEN CAST(raw_value AS DATETIME) END END AS time_value FROM raw_dates
)
SELECT order_status,field_name,COUNT(*) AS order_count,
       SUM((raw_value IS NULL OR REGEXP_LIKE(raw_value, '^[[:space:]]*$'))) AS missing_count,
       SUM(NOT (raw_value IS NULL OR REGEXP_LIKE(raw_value, '^[[:space:]]*$')) AND time_value IS NULL) AS invalid_count
FROM parsed GROUP BY order_status,field_name ORDER BY field_name,order_status;

-- Q07 事件时序负间隔和超阈值长间隔，阈值仅诊断。
WITH parsed AS (
    SELECT order_status, CASE WHEN REGEXP_LIKE(order_purchase_timestamp, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') AND CHAR_LENGTH(order_purchase_timestamp)=19 THEN
          CASE WHEN CAST(SUBSTRING(order_purchase_timestamp,9,2) AS UNSIGNED) <= DAY(LAST_DAY(CONCAT(LEFT(order_purchase_timestamp,7),'-01')))
               THEN CAST(order_purchase_timestamp AS DATETIME) END END AS t0,
           CASE WHEN REGEXP_LIKE(order_approved_at, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') AND CHAR_LENGTH(order_approved_at)=19 THEN
          CASE WHEN CAST(SUBSTRING(order_approved_at,9,2) AS UNSIGNED) <= DAY(LAST_DAY(CONCAT(LEFT(order_approved_at,7),'-01')))
               THEN CAST(order_approved_at AS DATETIME) END END AS t1,
           CASE WHEN REGEXP_LIKE(order_delivered_carrier_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') AND CHAR_LENGTH(order_delivered_carrier_date)=19 THEN
          CASE WHEN CAST(SUBSTRING(order_delivered_carrier_date,9,2) AS UNSIGNED) <= DAY(LAST_DAY(CONCAT(LEFT(order_delivered_carrier_date,7),'-01')))
               THEN CAST(order_delivered_carrier_date AS DATETIME) END END AS t2,
           CASE WHEN REGEXP_LIKE(order_delivered_customer_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') AND CHAR_LENGTH(order_delivered_customer_date)=19 THEN
          CASE WHEN CAST(SUBSTRING(order_delivered_customer_date,9,2) AS UNSIGNED) <= DAY(LAST_DAY(CONCAT(LEFT(order_delivered_customer_date,7),'-01')))
               THEN CAST(order_delivered_customer_date AS DATETIME) END END AS t3,
           CASE WHEN REGEXP_LIKE(order_estimated_delivery_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') AND CHAR_LENGTH(order_estimated_delivery_date)=19 THEN
          CASE WHEN CAST(SUBSTRING(order_estimated_delivery_date,9,2) AS UNSIGNED) <= DAY(LAST_DAY(CONCAT(LEFT(order_estimated_delivery_date,7),'-01')))
               THEN CAST(order_estimated_delivery_date AS DATETIME) END END AS t4
    FROM raw_orders
), intervals AS (
    SELECT order_status,'下单→批准' AS interval_name,7 AS threshold_days,
           TIMESTAMPDIFF(SECOND,t0,t1) AS elapsed_seconds FROM parsed
    UNION ALL
    SELECT order_status,'批准→交运' AS interval_name,30 AS threshold_days,
           TIMESTAMPDIFF(SECOND,t1,t2) AS elapsed_seconds FROM parsed
    UNION ALL
    SELECT order_status,'交运→送达' AS interval_name,60 AS threshold_days,
           TIMESTAMPDIFF(SECOND,t2,t3) AS elapsed_seconds FROM parsed
    UNION ALL
    SELECT order_status,'下单→送达' AS interval_name,90 AS threshold_days,
           TIMESTAMPDIFF(SECOND,t0,t3) AS elapsed_seconds FROM parsed
    UNION ALL
    SELECT order_status,'下单→预计送达' AS interval_name,90 AS threshold_days,
           TIMESTAMPDIFF(SECOND,t0,t4) AS elapsed_seconds FROM parsed
    UNION ALL
    SELECT order_status,'下单→交运' AS interval_name,30 AS threshold_days,
           TIMESTAMPDIFF(SECOND,t0,t2) AS elapsed_seconds FROM parsed
    UNION ALL
    SELECT order_status,'批准→送达' AS interval_name,90 AS threshold_days,
           TIMESTAMPDIFF(SECOND,t1,t3) AS elapsed_seconds FROM parsed
)
SELECT order_status, interval_name, threshold_days, COUNT(elapsed_seconds) AS comparable_orders,
       SUM(CASE WHEN elapsed_seconds<0 THEN 1 ELSE 0 END) AS negative_orders,
       SUM(CASE WHEN elapsed_seconds>threshold_days*86400 THEN 1 ELSE 0 END) AS long_orders,
       MIN(elapsed_seconds) AS min_seconds, MAX(elapsed_seconds) AS max_seconds
FROM intervals GROUP BY order_status,interval_name,threshold_days
ORDER BY interval_name,order_status;

-- Q08 日度分布，包含覆盖边界及中间无单日。
WITH RECURSIVE orders_timed AS (SELECT order_id, order_status, CASE WHEN REGEXP_LIKE(order_purchase_timestamp, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') AND CHAR_LENGTH(order_purchase_timestamp)=19 THEN
          CASE WHEN CAST(SUBSTRING(order_purchase_timestamp,9,2) AS UNSIGNED) <= DAY(LAST_DAY(CONCAT(LEFT(order_purchase_timestamp,7),'-01')))
               THEN CAST(order_purchase_timestamp AS DATETIME) END END AS purchase_at
    FROM raw_orders),
limits AS (SELECT DATE(MIN(purchase_at)) AS first_day, DATE(MAX(purchase_at)) AS last_day FROM orders_timed),
days AS (
    SELECT first_day AS d,last_day FROM limits
    UNION ALL SELECT DATE_ADD(d,INTERVAL 1 DAY),last_day FROM days WHERE d<last_day
), observed AS (
    SELECT DATE(purchase_at) AS d,order_status,COUNT(*) AS n
    FROM orders_timed WHERE purchase_at IS NOT NULL GROUP BY DATE(purchase_at),order_status
)
SELECT days.d, observed.order_status, COALESCE(observed.n,0) AS orders
FROM days LEFT JOIN observed ON days.d=observed.d ORDER BY days.d,observed.order_status;

-- Q09 月度状态分布；有单日数需另与日历天数核对。
WITH orders_timed AS (SELECT order_id, order_status, CASE WHEN REGEXP_LIKE(order_purchase_timestamp, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') AND CHAR_LENGTH(order_purchase_timestamp)=19 THEN
          CASE WHEN CAST(SUBSTRING(order_purchase_timestamp,9,2) AS UNSIGNED) <= DAY(LAST_DAY(CONCAT(LEFT(order_purchase_timestamp,7),'-01')))
               THEN CAST(order_purchase_timestamp AS DATETIME) END END AS purchase_at
    FROM raw_orders)
SELECT DATE_FORMAT(purchase_at,'%Y-%m') AS purchase_month,order_status,COUNT(*) AS orders,
       COUNT(DISTINCT DATE(purchase_at)) AS days_with_status
FROM orders_timed GROUP BY purchase_month,order_status ORDER BY purchase_month,order_status;

-- Q10 发货截止日期异常记录，截止字段不是实际发货事件。
WITH bound AS (SELECT DATE(MAX(CASE WHEN REGEXP_LIKE(order_purchase_timestamp, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') AND CHAR_LENGTH(order_purchase_timestamp)=19 THEN
          CASE WHEN CAST(SUBSTRING(order_purchase_timestamp,9,2) AS UNSIGNED) <= DAY(LAST_DAY(CONCAT(LEFT(order_purchase_timestamp,7),'-01')))
               THEN CAST(order_purchase_timestamp AS DATETIME) END END)) AS last_purchase FROM raw_orders),
shipping AS (SELECT order_id,shipping_limit_date,CASE WHEN REGEXP_LIKE(shipping_limit_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') AND CHAR_LENGTH(shipping_limit_date)=19 THEN
          CASE WHEN CAST(SUBSTRING(shipping_limit_date,9,2) AS UNSIGNED) <= DAY(LAST_DAY(CONCAT(LEFT(shipping_limit_date,7),'-01')))
               THEN CAST(shipping_limit_date AS DATETIME) END END AS deadline FROM raw_order_items)
SELECT COUNT(*) AS all_item_rows, SUM(CASE WHEN (shipping_limit_date IS NULL OR REGEXP_LIKE(shipping_limit_date, '^[[:space:]]*$')) THEN 1 ELSE 0 END) AS missing_rows,
       SUM(CASE WHEN NOT (shipping_limit_date IS NULL OR REGEXP_LIKE(shipping_limit_date, '^[[:space:]]*$')) AND deadline IS NULL THEN 1 ELSE 0 END) AS invalid_rows,
       SUM(CASE WHEN DATE(deadline)>last_purchase THEN 1 ELSE 0 END) AS after_last_order_day,
       COUNT(DISTINCT CASE WHEN DATE(deadline)>last_purchase THEN CAST(order_id AS BINARY) END) AS affected_orders,
       SUM(CASE WHEN deadline >= '2019-01-01' THEN 1 ELSE 0 END) AS after_2018,
       MIN(deadline) AS min_deadline, MAX(deadline) AS max_deadline
FROM shipping CROSS JOIN bound;

-- Q11 品类缺失与翻译覆盖。交易金额限受影响明细，非正式GMV。
WITH rows_by_category AS (
    SELECT i.order_id,i.seller_id, o.customer_id,CASE WHEN REGEXP_LIKE(i.price, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(i.price, '[^+0-9.-]') THEN CAST(i.price AS DECIMAL(12,2)) END AS amount,
           CASE WHEN (p.product_category_name IS NULL OR REGEXP_LIKE(p.product_category_name, '^[[:space:]]*$')) THEN '原品类缺失'
                WHEN t.product_category_name IS NULL THEN '未翻译' ELSE '已翻译' END AS category_type
    FROM raw_order_items AS i
    LEFT JOIN raw_products AS p ON CAST(i.product_id AS BINARY)=CAST(p.product_id AS BINARY)
    LEFT JOIN raw_category_translation AS t ON CAST(p.product_category_name AS BINARY)=CAST(t.product_category_name AS BINARY)
    LEFT JOIN raw_orders AS o ON CAST(i.order_id AS BINARY)=CAST(o.order_id AS BINARY)
)
SELECT category_type,COUNT(*) AS item_count,COUNT(DISTINCT CAST(x.order_id AS BINARY)) AS orders,
       COUNT(DISTINCT CAST(x.seller_id AS BINARY)) AS sellers,
       COUNT(DISTINCT CAST(c.customer_unique_id AS BINARY)) AS customers,SUM(x.amount) AS observed_price
FROM rows_by_category AS x
LEFT JOIN raw_customers AS c ON CAST(x.customer_id AS BINARY)=CAST(c.customer_id AS BINARY)
GROUP BY category_type ORDER BY category_type;

-- Q12 地理完全重复、邮编多城/多州；连接膨胀另由既有关系检查复核。
WITH distinct_rows AS (
    SELECT CAST(geolocation_zip_code_prefix AS BINARY) AS zip_code,
           CAST(geolocation_city AS BINARY) AS city,CAST(geolocation_state AS BINARY) AS state,
           COUNT(*) AS n
    FROM raw_geolocation
    GROUP BY CAST(geolocation_zip_code_prefix AS BINARY), CAST(geolocation_city AS BINARY),
             CAST(geolocation_state AS BINARY),CAST(geolocation_lat AS BINARY),CAST(geolocation_lng AS BINARY)
), postal AS (
    SELECT zip_code, SUM(n) AS observed_rows,COUNT(*) AS unique_rows,
           COUNT(DISTINCT city) AS cities,COUNT(DISTINCT state) AS states
    FROM distinct_rows GROUP BY zip_code
)
SELECT COUNT(*) AS zip_codes,SUM(observed_rows) AS total_rows,
       SUM(observed_rows-unique_rows) AS duplicate_excess,
       SUM(cities>1) AS multi_city_zip_codes,SUM(states>1) AS multi_state_zip_codes,
       MAX(observed_rows) AS maximum_rows_for_zip FROM postal;

-- Q13 缺商品、支付或评价的订单定位。只记录脱敏订单键，状态分别保留。
WITH items AS (SELECT DISTINCT CAST(order_id AS BINARY) AS k FROM raw_order_items),
payments AS (SELECT DISTINCT CAST(order_id AS BINARY) AS k FROM raw_order_payments),
reviews AS (SELECT DISTINCT CAST(order_id AS BINARY) AS k FROM raw_order_reviews)
SELECT LEFT(SHA2(CAST(o.order_id AS BINARY),256),12) AS masked_order,
       o.order_status, i.k IS NULL AS missing_items, p.k IS NULL AS missing_payments,
       r.k IS NULL AS missing_reviews
FROM raw_orders AS o
LEFT JOIN items AS i ON CAST(o.order_id AS BINARY)=i.k
LEFT JOIN payments AS p ON CAST(o.order_id AS BINARY)=p.k
LEFT JOIN reviews AS r ON CAST(o.order_id AS BINARY)=r.k
WHERE i.k IS NULL OR p.k IS NULL OR r.k IS NULL
ORDER BY masked_order;

-- Q14 评价问卷时序，先检查日期再计算间隔。
WITH dates AS (
    SELECT CASE WHEN REGEXP_LIKE(review_creation_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') AND CHAR_LENGTH(review_creation_date)=19 THEN CASE WHEN CAST(SUBSTRING(review_creation_date,9,2) AS UNSIGNED) <= DAY(LAST_DAY(CONCAT(LEFT(review_creation_date,7),'-01'))) THEN CAST(review_creation_date AS DATETIME) END END AS created_at, CASE WHEN REGEXP_LIKE(review_answer_timestamp, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') AND CHAR_LENGTH(review_answer_timestamp)=19 THEN CASE WHEN CAST(SUBSTRING(review_answer_timestamp,9,2) AS UNSIGNED) <= DAY(LAST_DAY(CONCAT(LEFT(review_answer_timestamp,7),'-01'))) THEN CAST(review_answer_timestamp AS DATETIME) END END AS answered_at
    FROM raw_order_reviews
)
SELECT COUNT(*) AS review_count, COUNT(*)-COUNT(created_at) AS bad_creation,
       COUNT(*)-COUNT(answered_at) AS bad_answer,
       SUM(CASE WHEN answered_at<created_at THEN 1 ELSE 0 END) AS negative_answers,
       SUM(CASE WHEN TIMESTAMPDIFF(SECOND,created_at,answered_at)>30*86400 THEN 1 ELSE 0 END) AS long_answers
FROM dates;
