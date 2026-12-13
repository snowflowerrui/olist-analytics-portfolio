-- Phase 01 Task 03 教学示例。待 Phase 02 导入后由负责人运行。
-- raw_ 表名是占位约定，按实际导入表名替换。金额汇总仅限指定样例。
-- 候选键统计按原文字节区分，同一句中的空值判断在转换前进行。

-- 1. 订单单列候选键，一行表示整表检查结果。
WITH src AS (
    SELECT CAST(CASE WHEN order_id REGEXP '^[[:space:]]*$' THEN NULL ELSE order_id END AS BINARY) AS key_value
    FROM raw_orders
)
SELECT COUNT(*) AS row_count,
       COUNT(*) - COUNT(key_value) AS missing_key_rows,
       COUNT(DISTINCT key_value) AS distinct_nonempty_keys,
       COUNT(key_value) - COUNT(DISTINCT key_value) AS excess_rows
FROM src;

-- 2. 评价联合键。结果一行，重复键组和重复额外行分别统计。
WITH src AS (
    SELECT CAST(CASE WHEN order_id REGEXP '^[[:space:]]*$' THEN NULL ELSE order_id END AS BINARY) AS order_key,
           CAST(CASE WHEN review_id REGEXP '^[[:space:]]*$' THEN NULL ELSE review_id END AS BINARY) AS review_key
    FROM raw_order_reviews
), key_counts AS (
    SELECT order_key, review_key, COUNT(*) AS row_count
    FROM src
    WHERE order_key IS NOT NULL AND review_key IS NOT NULL
    GROUP BY order_key, review_key
)
SELECT (SELECT COUNT(*) FROM src) AS row_count,
       (SELECT COUNT(*) FROM src WHERE order_key IS NULL OR review_key IS NULL) AS missing_key_rows,
       COUNT(*) AS distinct_nonempty_keys,
       COUNT(CASE WHEN row_count > 1 THEN 1 END) AS repeated_key_groups,
       COALESCE(SUM(row_count - 1), 0) AS excess_rows
FROM key_counts;

-- 3. 双向消费者映射，每行是一个方向及对应目标数量的标识分布。
WITH src AS (
    SELECT CAST(CASE WHEN customer_id REGEXP '^[[:space:]]*$' THEN NULL ELSE customer_id END AS BINARY) AS order_customer_key,
           CAST(CASE WHEN customer_unique_id REGEXP '^[[:space:]]*$' THEN NULL ELSE customer_unique_id END AS BINARY) AS cross_order_key
    FROM raw_customers
), mapping AS (
    SELECT 'customer_to_unique' AS direction, COUNT(DISTINCT cross_order_key) AS target_count
    FROM src WHERE order_customer_key IS NOT NULL GROUP BY order_customer_key
    UNION ALL
    SELECT 'unique_to_customer', COUNT(DISTINCT order_customer_key)
    FROM src WHERE cross_order_key IS NOT NULL GROUP BY cross_order_key
)
SELECT direction, target_count, COUNT(*) AS source_key_count
FROM mapping GROUP BY direction, target_count
ORDER BY direction, target_count;

SELECT COUNT(*) AS customer_rows,
       COUNT(DISTINCT CAST(CASE WHEN customer_id REGEXP '^[[:space:]]*$' THEN NULL ELSE customer_id END AS BINARY)) AS customer_keys,
       COUNT(DISTINCT CAST(CASE WHEN customer_unique_id REGEXP '^[[:space:]]*$' THEN NULL ELSE customer_unique_id END AS BINARY)) AS cross_order_keys,
       COUNT(CASE WHEN CAST(CASE WHEN customer_id REGEXP '^[[:space:]]*$' THEN NULL ELSE customer_id END AS BINARY) IS NULL
                    OR CAST(CASE WHEN customer_unique_id REGEXP '^[[:space:]]*$' THEN NULL ELSE customer_unique_id END AS BINARY) IS NULL THEN 1 END) AS missing_mapping_rows
FROM raw_customers;

-- 4. 九组关联双向复算。每行是一组关系的一个方向。
-- 方向 A→B 和 B→A 的分母分别是对应源表行数。
-- 键先压缩为频数，再通过频数乘积计算内连接行数，避免物化大量组合行。
WITH a_rows AS (
    SELECT 1 AS relation_id, CAST(CASE WHEN customer_id REGEXP '^[[:space:]]*$' THEN NULL ELSE customer_id END AS BINARY) AS key_value
    FROM raw_orders
    UNION ALL
    SELECT 2 AS relation_id, CAST(CASE WHEN order_id REGEXP '^[[:space:]]*$' THEN NULL ELSE order_id END AS BINARY) AS key_value
    FROM raw_orders
    UNION ALL
    SELECT 3 AS relation_id, CAST(CASE WHEN order_id REGEXP '^[[:space:]]*$' THEN NULL ELSE order_id END AS BINARY) AS key_value
    FROM raw_orders
    UNION ALL
    SELECT 4 AS relation_id, CAST(CASE WHEN order_id REGEXP '^[[:space:]]*$' THEN NULL ELSE order_id END AS BINARY) AS key_value
    FROM raw_orders
    UNION ALL
    SELECT 5 AS relation_id, CAST(CASE WHEN product_id REGEXP '^[[:space:]]*$' THEN NULL ELSE product_id END AS BINARY) AS key_value
    FROM raw_order_items
    UNION ALL
    SELECT 6 AS relation_id, CAST(CASE WHEN seller_id REGEXP '^[[:space:]]*$' THEN NULL ELSE seller_id END AS BINARY) AS key_value
    FROM raw_order_items
    UNION ALL
    SELECT 7 AS relation_id, CAST(CASE WHEN product_category_name REGEXP '^[[:space:]]*$' THEN NULL ELSE product_category_name END AS BINARY) AS key_value
    FROM raw_products
    UNION ALL
    SELECT 8 AS relation_id, CAST(CASE WHEN customer_zip_code_prefix REGEXP '^[[:space:]]*$' THEN NULL ELSE customer_zip_code_prefix END AS BINARY) AS key_value
    FROM raw_customers
    UNION ALL
    SELECT 9 AS relation_id, CAST(CASE WHEN seller_zip_code_prefix REGEXP '^[[:space:]]*$' THEN NULL ELSE seller_zip_code_prefix END AS BINARY) AS key_value
    FROM raw_sellers
), b_rows AS (
    SELECT 1 AS relation_id, CAST(CASE WHEN customer_id REGEXP '^[[:space:]]*$' THEN NULL ELSE customer_id END AS BINARY) AS key_value
    FROM raw_customers
    UNION ALL
    SELECT 2 AS relation_id, CAST(CASE WHEN order_id REGEXP '^[[:space:]]*$' THEN NULL ELSE order_id END AS BINARY) AS key_value
    FROM raw_order_items
    UNION ALL
    SELECT 3 AS relation_id, CAST(CASE WHEN order_id REGEXP '^[[:space:]]*$' THEN NULL ELSE order_id END AS BINARY) AS key_value
    FROM raw_order_payments
    UNION ALL
    SELECT 4 AS relation_id, CAST(CASE WHEN order_id REGEXP '^[[:space:]]*$' THEN NULL ELSE order_id END AS BINARY) AS key_value
    FROM raw_order_reviews
    UNION ALL
    SELECT 5 AS relation_id, CAST(CASE WHEN product_id REGEXP '^[[:space:]]*$' THEN NULL ELSE product_id END AS BINARY) AS key_value
    FROM raw_products
    UNION ALL
    SELECT 6 AS relation_id, CAST(CASE WHEN seller_id REGEXP '^[[:space:]]*$' THEN NULL ELSE seller_id END AS BINARY) AS key_value
    FROM raw_sellers
    UNION ALL
    SELECT 7 AS relation_id, CAST(CASE WHEN product_category_name REGEXP '^[[:space:]]*$' THEN NULL ELSE product_category_name END AS BINARY) AS key_value
    FROM raw_category_translation
    UNION ALL
    SELECT 8 AS relation_id, CAST(CASE WHEN geolocation_zip_code_prefix REGEXP '^[[:space:]]*$' THEN NULL ELSE geolocation_zip_code_prefix END AS BINARY) AS key_value
    FROM raw_geolocation
    UNION ALL
    SELECT 9 AS relation_id, CAST(CASE WHEN geolocation_zip_code_prefix REGEXP '^[[:space:]]*$' THEN NULL ELSE geolocation_zip_code_prefix END AS BINARY) AS key_value
    FROM raw_geolocation
), a_counts AS (
    SELECT relation_id, key_value, COUNT(*) AS row_count
    FROM a_rows GROUP BY relation_id, key_value
), b_counts AS (
    SELECT relation_id, key_value, COUNT(*) AS row_count
    FROM b_rows GROUP BY relation_id, key_value
), matches AS (
    SELECT a.relation_id, 'A→B' AS direction, a.key_value,
           a.row_count AS source_rows, COALESCE(b.row_count, 0) AS targets
    FROM a_counts AS a
    LEFT JOIN b_counts AS b ON a.relation_id = b.relation_id AND a.key_value = b.key_value
    UNION ALL
    SELECT b.relation_id, 'B→A', b.key_value,
           b.row_count, COALESCE(a.row_count, 0)
    FROM b_counts AS b
    LEFT JOIN a_counts AS a ON a.relation_id = b.relation_id AND a.key_value = b.key_value
)
SELECT relation_id, direction, SUM(source_rows) AS total_rows,
       SUM(CASE WHEN targets = 0 THEN source_rows ELSE 0 END) AS unmatched_rows,
       SUM(CASE WHEN targets = 1 THEN source_rows ELSE 0 END) AS matched_once_rows,
       SUM(CASE WHEN targets > 1 THEN source_rows ELSE 0 END) AS matched_multiple_rows,
       COUNT(CASE WHEN targets = 0 AND key_value IS NOT NULL THEN 1 END) AS unmatched_nonempty_keys,
       SUM(CASE WHEN key_value IS NULL THEN source_rows ELSE 0 END) AS missing_key_rows,
       MAX(targets) AS max_target_rows,
       ROUND(100.0 * SUM(CASE WHEN targets > 0 THEN source_rows ELSE 0 END)
             / NULLIF(SUM(source_rows), 0), 3) AS coverage_pct,
       SUM(source_rows * targets) AS inner_join_rows
FROM matches GROUP BY relation_id, direction ORDER BY relation_id, direction;

-- 5. LEFT JOIN 反查无明细订单。每行一笔订单。
-- 右表关联判定放在 ON 中。右表键为 NULL 表示本次没有匹配。
SELECT o.order_id, o.order_status
FROM raw_orders AS o
LEFT JOIN raw_order_items AS i ON CAST(o.order_id AS BINARY) = CAST(i.order_id AS BINARY)
WHERE i.order_id IS NULL;

-- 6. 同一脱敏订单的直接连接、独立源表汇总和窗口示例。
-- 用完整订单键在样例 CTE 中连接，截断哈希只用于定位教学样例。
WITH sample AS (
    SELECT order_id FROM raw_orders
    WHERE LEFT(SHA2(CAST(order_id AS BINARY), 256), 12) = 'fe86073d4dfb'
)
SELECT COUNT(*) AS joined_rows,
       SUM(CAST(i.price AS DECIMAL(16, 2))) AS repeated_item_amount,
       SUM(CAST(p.payment_value AS DECIMAL(16, 2))) AS repeated_payment_amount
FROM sample AS o
JOIN raw_order_items AS i ON CAST(o.order_id AS BINARY) = CAST(i.order_id AS BINARY)
JOIN raw_order_payments AS p ON CAST(o.order_id AS BINARY) = CAST(p.order_id AS BINARY)
JOIN raw_order_reviews AS r ON CAST(o.order_id AS BINARY) = CAST(r.order_id AS BINARY);

WITH sample AS (
    SELECT order_id FROM raw_orders
    WHERE LEFT(SHA2(CAST(order_id AS BINARY), 256), 12) = 'fe86073d4dfb'
), items_by_order AS (
    SELECT CAST(i.order_id AS BINARY) AS order_key, COUNT(*) AS item_rows,
           SUM(CAST(i.price AS DECIMAL(16, 2))) AS item_amount
    FROM raw_order_items AS i
    JOIN sample AS o ON CAST(i.order_id AS BINARY) = CAST(o.order_id AS BINARY)
    GROUP BY CAST(i.order_id AS BINARY)
), payments_by_order AS (
    SELECT CAST(p.order_id AS BINARY) AS order_key, COUNT(*) AS payment_rows,
           SUM(CAST(p.payment_value AS DECIMAL(16, 2))) AS payment_amount
    FROM raw_order_payments AS p
    JOIN sample AS o ON CAST(p.order_id AS BINARY) = CAST(o.order_id AS BINARY)
    GROUP BY CAST(p.order_id AS BINARY)
), reviews_by_order AS (
    SELECT CAST(r.order_id AS BINARY) AS order_key, COUNT(*) AS review_rows
    FROM raw_order_reviews AS r
    JOIN sample AS o ON CAST(r.order_id AS BINARY) = CAST(o.order_id AS BINARY)
    GROUP BY CAST(r.order_id AS BINARY)
)
SELECT i.item_rows, p.payment_rows, r.review_rows, i.item_amount, p.payment_amount
FROM sample AS o
LEFT JOIN items_by_order AS i ON CAST(o.order_id AS BINARY) = i.order_key
LEFT JOIN payments_by_order AS p ON CAST(o.order_id AS BINARY) = p.order_key
LEFT JOIN reviews_by_order AS r ON CAST(o.order_id AS BINARY) = r.order_key;

-- 窗口求和保留每条商品明细，订单金额会显示在该订单的每条明细上。
SELECT order_item_id, price,
       SUM(CAST(price AS DECIMAL(16, 2))) OVER (PARTITION BY CAST(order_id AS BINARY)) AS order_amount
FROM raw_order_items
WHERE LEFT(SHA2(CAST(order_id AS BINARY), 256), 12) = 'fe86073d4dfb'
ORDER BY CAST(order_item_id AS UNSIGNED);

-- 7. 状态与字段缺失，供核验适用样本。一行一状态。
-- 这里只核对字段可用性，保留各状态分布供讨论。
SELECT order_status, COUNT(*) AS order_rows,
       COUNT(CASE WHEN order_purchase_timestamp IS NULL
                       OR TRIM(CAST(order_purchase_timestamp AS CHAR)) = '' THEN 1 END) AS missing_purchase_rows,
       COUNT(CASE WHEN order_delivered_customer_date IS NULL
                       OR TRIM(CAST(order_delivered_customer_date AS CHAR)) = '' THEN 1 END) AS missing_delivery_rows
FROM raw_orders
GROUP BY order_status
ORDER BY order_status;
