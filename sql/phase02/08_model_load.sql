-- stg_orders：保留全量源记录或唯一维度成员。
INSERT INTO stg_orders (source_record_no, order_id, customer_id, order_status, purchase_at, purchase_at_missing, purchase_at_invalid, approved_at, approved_at_missing, approved_at_invalid, carrier_at, carrier_at_missing, carrier_at_invalid, delivered_at, delivered_at_missing, delivered_at_invalid, estimated_at, estimated_at_missing, estimated_at_invalid)
SELECT source_record_no,
       order_id,
       customer_id,
       order_status,
       CASE WHEN CHAR_LENGTH(order_purchase_timestamp)=19 AND REGEXP_LIKE(order_purchase_timestamp, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(order_purchase_timestamp,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(order_purchase_timestamp,7),'-01'))) THEN CAST(order_purchase_timestamp AS DATETIME) END END,
       (order_purchase_timestamp IS NULL OR REGEXP_LIKE(order_purchase_timestamp, '^[[:space:]]*$')),
       NOT (order_purchase_timestamp IS NULL OR REGEXP_LIKE(order_purchase_timestamp, '^[[:space:]]*$')) AND CASE WHEN CHAR_LENGTH(order_purchase_timestamp)=19 AND REGEXP_LIKE(order_purchase_timestamp, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(order_purchase_timestamp,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(order_purchase_timestamp,7),'-01'))) THEN CAST(order_purchase_timestamp AS DATETIME) END END IS NULL,
       CASE WHEN CHAR_LENGTH(order_approved_at)=19 AND REGEXP_LIKE(order_approved_at, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(order_approved_at,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(order_approved_at,7),'-01'))) THEN CAST(order_approved_at AS DATETIME) END END,
       (order_approved_at IS NULL OR REGEXP_LIKE(order_approved_at, '^[[:space:]]*$')),
       NOT (order_approved_at IS NULL OR REGEXP_LIKE(order_approved_at, '^[[:space:]]*$')) AND CASE WHEN CHAR_LENGTH(order_approved_at)=19 AND REGEXP_LIKE(order_approved_at, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(order_approved_at,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(order_approved_at,7),'-01'))) THEN CAST(order_approved_at AS DATETIME) END END IS NULL,
       CASE WHEN CHAR_LENGTH(order_delivered_carrier_date)=19 AND REGEXP_LIKE(order_delivered_carrier_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(order_delivered_carrier_date,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(order_delivered_carrier_date,7),'-01'))) THEN CAST(order_delivered_carrier_date AS DATETIME) END END,
       (order_delivered_carrier_date IS NULL OR REGEXP_LIKE(order_delivered_carrier_date, '^[[:space:]]*$')),
       NOT (order_delivered_carrier_date IS NULL OR REGEXP_LIKE(order_delivered_carrier_date, '^[[:space:]]*$')) AND CASE WHEN CHAR_LENGTH(order_delivered_carrier_date)=19 AND REGEXP_LIKE(order_delivered_carrier_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(order_delivered_carrier_date,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(order_delivered_carrier_date,7),'-01'))) THEN CAST(order_delivered_carrier_date AS DATETIME) END END IS NULL,
       CASE WHEN CHAR_LENGTH(order_delivered_customer_date)=19 AND REGEXP_LIKE(order_delivered_customer_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(order_delivered_customer_date,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(order_delivered_customer_date,7),'-01'))) THEN CAST(order_delivered_customer_date AS DATETIME) END END,
       (order_delivered_customer_date IS NULL OR REGEXP_LIKE(order_delivered_customer_date, '^[[:space:]]*$')),
       NOT (order_delivered_customer_date IS NULL OR REGEXP_LIKE(order_delivered_customer_date, '^[[:space:]]*$')) AND CASE WHEN CHAR_LENGTH(order_delivered_customer_date)=19 AND REGEXP_LIKE(order_delivered_customer_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(order_delivered_customer_date,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(order_delivered_customer_date,7),'-01'))) THEN CAST(order_delivered_customer_date AS DATETIME) END END IS NULL,
       CASE WHEN CHAR_LENGTH(order_estimated_delivery_date)=19 AND REGEXP_LIKE(order_estimated_delivery_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(order_estimated_delivery_date,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(order_estimated_delivery_date,7),'-01'))) THEN CAST(order_estimated_delivery_date AS DATETIME) END END,
       (order_estimated_delivery_date IS NULL OR REGEXP_LIKE(order_estimated_delivery_date, '^[[:space:]]*$')),
       NOT (order_estimated_delivery_date IS NULL OR REGEXP_LIKE(order_estimated_delivery_date, '^[[:space:]]*$')) AND CASE WHEN CHAR_LENGTH(order_estimated_delivery_date)=19 AND REGEXP_LIKE(order_estimated_delivery_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(order_estimated_delivery_date,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(order_estimated_delivery_date,7),'-01'))) THEN CAST(order_estimated_delivery_date AS DATETIME) END END IS NULL
FROM raw_orders;

-- stg_customers：保留全量源记录或唯一维度成员。
INSERT INTO stg_customers (source_record_no, customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state)
SELECT source_record_no,
       customer_id,
       customer_unique_id,
       customer_zip_code_prefix,
       customer_city,
       customer_state
FROM raw_customers;

-- stg_order_items：保留全量源记录或唯一维度成员。
INSERT INTO stg_order_items (source_record_no, order_id, order_item_id, product_id, seller_id, shipping_limit_at, shipping_limit_at_missing, shipping_limit_at_invalid, shipping_after_source_period, price, price_invalid, freight_value, freight_value_invalid)
SELECT source_record_no,
       order_id,
       CASE WHEN REGEXP_LIKE(order_item_id, '^[0-9]{1,8}$') AND NOT REGEXP_LIKE(order_item_id,'[^0-9]') THEN CAST(order_item_id AS UNSIGNED) END,
       product_id,
       seller_id,
       CASE WHEN CHAR_LENGTH(shipping_limit_date)=19 AND REGEXP_LIKE(shipping_limit_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(shipping_limit_date,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(shipping_limit_date,7),'-01'))) THEN CAST(shipping_limit_date AS DATETIME) END END,
       (shipping_limit_date IS NULL OR REGEXP_LIKE(shipping_limit_date, '^[[:space:]]*$')),
       NOT (shipping_limit_date IS NULL OR REGEXP_LIKE(shipping_limit_date, '^[[:space:]]*$')) AND CASE WHEN CHAR_LENGTH(shipping_limit_date)=19 AND REGEXP_LIKE(shipping_limit_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(shipping_limit_date,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(shipping_limit_date,7),'-01'))) THEN CAST(shipping_limit_date AS DATETIME) END END IS NULL,
       COALESCE(CASE WHEN CHAR_LENGTH(shipping_limit_date)=19 AND REGEXP_LIKE(shipping_limit_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(shipping_limit_date,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(shipping_limit_date,7),'-01'))) THEN CAST(shipping_limit_date AS DATETIME) END END >= '2019-01-01',0),
       CASE WHEN REGEXP_LIKE(price, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(price, '[^+0-9.-]') THEN CAST(price AS DECIMAL(12,2)) END,
       (CASE WHEN REGEXP_LIKE(price, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(price, '[^+0-9.-]') THEN CAST(price AS DECIMAL(12,2)) END IS NULL),
       CASE WHEN REGEXP_LIKE(freight_value, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(freight_value, '[^+0-9.-]') THEN CAST(freight_value AS DECIMAL(12,2)) END,
       (CASE WHEN REGEXP_LIKE(freight_value, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(freight_value, '[^+0-9.-]') THEN CAST(freight_value AS DECIMAL(12,2)) END IS NULL)
FROM raw_order_items;

-- stg_order_payments：保留全量源记录或唯一维度成员。
INSERT INTO stg_order_payments (source_record_no, order_id, payment_sequential, payment_type, payment_installments, payment_value, payment_value_invalid)
SELECT source_record_no,
       order_id,
       CASE WHEN REGEXP_LIKE(payment_sequential, '^[0-9]{1,8}$') AND NOT REGEXP_LIKE(payment_sequential,'[^0-9]') THEN CAST(payment_sequential AS UNSIGNED) END,
       payment_type,
       CASE WHEN REGEXP_LIKE(payment_installments,'^[0-9]{1,8}$') AND NOT REGEXP_LIKE(payment_installments,'[^0-9]') THEN CAST(payment_installments AS UNSIGNED) END,
       CASE WHEN REGEXP_LIKE(payment_value, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(payment_value, '[^+0-9.-]') THEN CAST(payment_value AS DECIMAL(12,2)) END,
       (CASE WHEN REGEXP_LIKE(payment_value, '^[+-]?[0-9]{1,10}([.][0-9]{1,2})?$') AND NOT REGEXP_LIKE(payment_value, '[^+0-9.-]') THEN CAST(payment_value AS DECIMAL(12,2)) END IS NULL)
FROM raw_order_payments;

-- stg_order_reviews：保留全量源记录或唯一维度成员。
INSERT INTO stg_order_reviews (source_record_no, order_id, review_id, review_score, review_score_invalid, review_comment_title, review_comment_message, review_created_at, review_created_at_missing, review_created_at_invalid, review_answered_at, review_answered_at_missing, review_answered_at_invalid, review_answer_negative)
SELECT source_record_no,
       order_id,
       review_id,
       CASE WHEN CHAR_LENGTH(review_score)=1 AND REGEXP_LIKE(review_score,'^[1-5]$') THEN CAST(review_score AS UNSIGNED) END,
       (CASE WHEN CHAR_LENGTH(review_score)=1 AND REGEXP_LIKE(review_score,'^[1-5]$') THEN CAST(review_score AS UNSIGNED) END IS NULL),
       review_comment_title,
       review_comment_message,
       CASE WHEN CHAR_LENGTH(review_creation_date)=19 AND REGEXP_LIKE(review_creation_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(review_creation_date,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(review_creation_date,7),'-01'))) THEN CAST(review_creation_date AS DATETIME) END END,
       (review_creation_date IS NULL OR REGEXP_LIKE(review_creation_date, '^[[:space:]]*$')),
       NOT (review_creation_date IS NULL OR REGEXP_LIKE(review_creation_date, '^[[:space:]]*$')) AND CASE WHEN CHAR_LENGTH(review_creation_date)=19 AND REGEXP_LIKE(review_creation_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(review_creation_date,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(review_creation_date,7),'-01'))) THEN CAST(review_creation_date AS DATETIME) END END IS NULL,
       CASE WHEN CHAR_LENGTH(review_answer_timestamp)=19 AND REGEXP_LIKE(review_answer_timestamp, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(review_answer_timestamp,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(review_answer_timestamp,7),'-01'))) THEN CAST(review_answer_timestamp AS DATETIME) END END,
       (review_answer_timestamp IS NULL OR REGEXP_LIKE(review_answer_timestamp, '^[[:space:]]*$')),
       NOT (review_answer_timestamp IS NULL OR REGEXP_LIKE(review_answer_timestamp, '^[[:space:]]*$')) AND CASE WHEN CHAR_LENGTH(review_answer_timestamp)=19 AND REGEXP_LIKE(review_answer_timestamp, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(review_answer_timestamp,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(review_answer_timestamp,7),'-01'))) THEN CAST(review_answer_timestamp AS DATETIME) END END IS NULL,
       COALESCE(CASE WHEN CHAR_LENGTH(review_answer_timestamp)=19 AND REGEXP_LIKE(review_answer_timestamp, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(review_answer_timestamp,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(review_answer_timestamp,7),'-01'))) THEN CAST(review_answer_timestamp AS DATETIME) END END<CASE WHEN CHAR_LENGTH(review_creation_date)=19 AND REGEXP_LIKE(review_creation_date, '^[1-9][0-9]{3}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01]) ([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$') THEN CASE WHEN CAST(SUBSTRING(review_creation_date,9,2) AS UNSIGNED)<=DAY(LAST_DAY(CONCAT(LEFT(review_creation_date,7),'-01'))) THEN CAST(review_creation_date AS DATETIME) END END,0)
FROM raw_order_reviews;

-- stg_products：保留全量源记录或唯一维度成员。
INSERT INTO stg_products (source_record_no, product_id, product_category_name, product_name_lenght, product_description_lenght, product_photos_qty, product_weight_g, product_length_cm, product_height_cm, product_width_cm, product_attributes_invalid)
SELECT source_record_no,
       product_id,
       NULLIF(product_category_name, ''),
       CASE WHEN REGEXP_LIKE(product_name_lenght, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_name_lenght, '[^0-9.]') THEN CAST(product_name_lenght AS DECIMAL(16,6)) END,
       CASE WHEN REGEXP_LIKE(product_description_lenght, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_description_lenght, '[^0-9.]') THEN CAST(product_description_lenght AS DECIMAL(16,6)) END,
       CASE WHEN REGEXP_LIKE(product_photos_qty, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_photos_qty, '[^0-9.]') THEN CAST(product_photos_qty AS DECIMAL(16,6)) END,
       CASE WHEN REGEXP_LIKE(product_weight_g, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_weight_g, '[^0-9.]') THEN CAST(product_weight_g AS DECIMAL(16,6)) END,
       CASE WHEN REGEXP_LIKE(product_length_cm, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_length_cm, '[^0-9.]') THEN CAST(product_length_cm AS DECIMAL(16,6)) END,
       CASE WHEN REGEXP_LIKE(product_height_cm, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_height_cm, '[^0-9.]') THEN CAST(product_height_cm AS DECIMAL(16,6)) END,
       CASE WHEN REGEXP_LIKE(product_width_cm, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_width_cm, '[^0-9.]') THEN CAST(product_width_cm AS DECIMAL(16,6)) END,
       (NOT (product_name_lenght IS NULL OR REGEXP_LIKE(product_name_lenght, '^[[:space:]]*$')) AND CASE WHEN REGEXP_LIKE(product_name_lenght, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_name_lenght, '[^0-9.]') THEN CAST(product_name_lenght AS DECIMAL(16,6)) END IS NULL) OR (NOT (product_description_lenght IS NULL OR REGEXP_LIKE(product_description_lenght, '^[[:space:]]*$')) AND CASE WHEN REGEXP_LIKE(product_description_lenght, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_description_lenght, '[^0-9.]') THEN CAST(product_description_lenght AS DECIMAL(16,6)) END IS NULL) OR (NOT (product_photos_qty IS NULL OR REGEXP_LIKE(product_photos_qty, '^[[:space:]]*$')) AND CASE WHEN REGEXP_LIKE(product_photos_qty, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_photos_qty, '[^0-9.]') THEN CAST(product_photos_qty AS DECIMAL(16,6)) END IS NULL) OR (NOT (product_weight_g IS NULL OR REGEXP_LIKE(product_weight_g, '^[[:space:]]*$')) AND CASE WHEN REGEXP_LIKE(product_weight_g, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_weight_g, '[^0-9.]') THEN CAST(product_weight_g AS DECIMAL(16,6)) END IS NULL) OR (NOT (product_length_cm IS NULL OR REGEXP_LIKE(product_length_cm, '^[[:space:]]*$')) AND CASE WHEN REGEXP_LIKE(product_length_cm, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_length_cm, '[^0-9.]') THEN CAST(product_length_cm AS DECIMAL(16,6)) END IS NULL) OR (NOT (product_height_cm IS NULL OR REGEXP_LIKE(product_height_cm, '^[[:space:]]*$')) AND CASE WHEN REGEXP_LIKE(product_height_cm, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_height_cm, '[^0-9.]') THEN CAST(product_height_cm AS DECIMAL(16,6)) END IS NULL) OR (NOT (product_width_cm IS NULL OR REGEXP_LIKE(product_width_cm, '^[[:space:]]*$')) AND CASE WHEN REGEXP_LIKE(product_width_cm, '^[0-9]{1,10}([.][0-9]{1,6})?$') AND NOT REGEXP_LIKE(product_width_cm, '[^0-9.]') THEN CAST(product_width_cm AS DECIMAL(16,6)) END IS NULL)
FROM raw_products;

-- stg_sellers：保留全量源记录或唯一维度成员。
INSERT INTO stg_sellers (source_record_no, seller_id, seller_zip_code_prefix, seller_city, seller_state)
SELECT source_record_no,
       seller_id,
       seller_zip_code_prefix,
       seller_city,
       seller_state
FROM raw_sellers;

-- stg_category_translation：保留全量源记录或唯一维度成员。
INSERT INTO stg_category_translation (source_record_no, product_category_name, product_category_name_english)
SELECT source_record_no,
       product_category_name,
       product_category_name_english
FROM raw_category_translation;

-- dim_customer：保留全量源记录或唯一维度成员。
INSERT INTO dim_customer (customer_unique_id, first_observed_effective_date)
SELECT customer_unique_id,
       MIN(CASE WHEN o.order_status='delivered' AND o.purchase_at<'2018-08-01' THEN DATE(o.purchase_at) END)
FROM stg_customers AS c LEFT JOIN stg_orders AS o ON c.customer_id=o.customer_id GROUP BY c.customer_unique_id;

-- dim_seller：保留全量源记录或唯一维度成员。
INSERT INTO dim_seller (seller_id, seller_state, seller_city, first_observed_effective_date)
SELECT s.seller_id,
       s.seller_state,
       s.seller_city,
       MIN(CASE WHEN o.order_status='delivered' AND o.purchase_at<'2018-08-01' THEN DATE(o.purchase_at) END)
FROM stg_sellers AS s LEFT JOIN stg_order_items AS i ON s.seller_id=i.seller_id LEFT JOIN stg_orders AS o ON o.order_id=i.order_id GROUP BY s.seller_id,s.seller_state,s.seller_city;

-- dim_product：保留全量源记录或唯一维度成员。
INSERT INTO dim_product (product_id, product_category_name, product_category_name_english, category_unknown, translation_missing)
SELECT p.product_id,
       p.product_category_name,
       t.product_category_name_english,
       (p.product_category_name IS NULL OR REGEXP_LIKE(p.product_category_name,'^[[:space:]]*$')),
       (p.product_category_name IS NOT NULL AND NOT REGEXP_LIKE(p.product_category_name,'^[[:space:]]*$') AND (t.product_category_name_english IS NULL OR REGEXP_LIKE(t.product_category_name_english,'^[[:space:]]*$')))
FROM stg_products AS p LEFT JOIN stg_category_translation AS t ON p.product_category_name=t.product_category_name;

-- dim_date：保留全量源记录或唯一维度成员。
INSERT INTO dim_date (date_key, year_no, month_no, month_start)
WITH RECURSIVE dates AS (
    SELECT DATE(MIN(purchase_at)) AS d, DATE(MAX(purchase_at)) AS last_d FROM stg_orders
    UNION ALL SELECT DATE_ADD(d, INTERVAL 1 DAY), last_d FROM dates WHERE d<last_d
)
SELECT d, YEAR(d), MONTH(d), DATE_SUB(d, INTERVAL (DAYOFMONTH(d)-1) DAY) FROM dates;

-- fct_orders：保留全量源记录或唯一维度成员。
INSERT INTO fct_orders (order_id, customer_unique_id, customer_state, order_status, purchase_at, date_key, is_effective, approved_at, carrier_at, delivered_at, estimated_at, approval_seconds, approval_negative, approval_missing, post_approval_seconds, post_approval_negative, post_approval_missing, pre_ship_seconds, pre_ship_negative, pre_ship_missing, transit_seconds, transit_negative, transit_missing, end_to_end_seconds, end_to_end_negative, end_to_end_missing, on_time, item_count, payment_count, review_count, item_missing, payment_missing, review_missing, price_total, freight_total, payment_total, amount_difference, amount_minor_difference, valid_review_count, review_time_unknown_count, review_average, review_min, review_latest, multiple_reviews)
WITH item_totals AS (
    SELECT order_id,COUNT(*) AS n,
           CASE WHEN COUNT(price)=COUNT(*) THEN SUM(price) END AS price_total,
           CASE WHEN COUNT(freight_value)=COUNT(*) THEN SUM(freight_value) END AS freight_total
    FROM stg_order_items GROUP BY order_id
), payment_totals AS (
    SELECT order_id,COUNT(*) AS n,CASE WHEN COUNT(payment_value)=COUNT(*) THEN SUM(payment_value) END AS payment_total
    FROM stg_order_payments GROUP BY order_id
), review_ranked AS (
    SELECT order_id,review_score,review_answered_at,
           ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY
             (review_score IS NOT NULL AND review_answered_at IS NOT NULL) DESC,
             review_answered_at DESC,source_record_no DESC) AS rn
    FROM stg_order_reviews
), review_totals AS (
    SELECT order_id,COUNT(*) AS n,COUNT(review_score) AS valid_n,
           SUM(review_answered_at IS NULL) AS unknown_n,AVG(review_score) AS avg_score,
           MIN(review_score) AS min_score,
           MAX(CASE WHEN rn=1 AND review_answered_at IS NOT NULL THEN review_score END) AS latest_score
    FROM review_ranked GROUP BY order_id
)
SELECT o.order_id,
       c.customer_unique_id,
       c.customer_state,
       o.order_status,
       o.purchase_at,
       DATE(o.purchase_at),
       COALESCE(o.order_status='delivered',0),
       o.approved_at,
       o.carrier_at,
       o.delivered_at,
       o.estimated_at,
       CASE WHEN o.approved_at>=o.purchase_at THEN TIMESTAMPDIFF(SECOND,o.purchase_at,o.approved_at) END,
       COALESCE(o.approved_at<o.purchase_at,0),
       (o.purchase_at IS NULL OR o.approved_at IS NULL),
       CASE WHEN o.carrier_at>=o.approved_at THEN TIMESTAMPDIFF(SECOND,o.approved_at,o.carrier_at) END,
       COALESCE(o.carrier_at<o.approved_at,0),
       (o.approved_at IS NULL OR o.carrier_at IS NULL),
       CASE WHEN o.carrier_at>=o.purchase_at THEN TIMESTAMPDIFF(SECOND,o.purchase_at,o.carrier_at) END,
       COALESCE(o.carrier_at<o.purchase_at,0),
       (o.purchase_at IS NULL OR o.carrier_at IS NULL),
       CASE WHEN o.delivered_at>=o.carrier_at THEN TIMESTAMPDIFF(SECOND,o.carrier_at,o.delivered_at) END,
       COALESCE(o.delivered_at<o.carrier_at,0),
       (o.carrier_at IS NULL OR o.delivered_at IS NULL),
       CASE WHEN o.delivered_at>=o.purchase_at THEN TIMESTAMPDIFF(SECOND,o.purchase_at,o.delivered_at) END,
       COALESCE(o.delivered_at<o.purchase_at,0),
       (o.purchase_at IS NULL OR o.delivered_at IS NULL),
       CASE WHEN o.order_status='delivered' AND o.delivered_at IS NOT NULL AND o.estimated_at IS NOT NULL THEN DATE(o.delivered_at)<=DATE(o.estimated_at) END,
       COALESCE(i.n,0),
       COALESCE(p.n,0),
       COALESCE(r.n,0),
       (i.n IS NULL),
       (p.n IS NULL),
       (r.n IS NULL),
       i.price_total,
       i.freight_total,
       p.payment_total,
       p.payment_total-i.price_total-i.freight_total,
       COALESCE(ABS(p.payment_total-i.price_total-i.freight_total) BETWEEN 0.01 AND 0.01,0),
       COALESCE(r.valid_n,0),
       COALESCE(r.unknown_n,0),
       r.avg_score,
       r.min_score,
       r.latest_score,
       COALESCE(r.n>1,0)
FROM stg_orders AS o LEFT JOIN stg_customers AS c ON o.customer_id=c.customer_id
LEFT JOIN item_totals AS i ON o.order_id=i.order_id
LEFT JOIN payment_totals AS p ON o.order_id=p.order_id
LEFT JOIN review_totals AS r ON o.order_id=r.order_id;

-- fct_order_items：保留全量源记录或唯一维度成员。
INSERT INTO fct_order_items (order_id, customer_unique_id, customer_state, order_status, purchase_at, date_key, is_effective, order_item_id, product_id, seller_id, price, freight_value, shipping_limit_at, source_record_no)
SELECT i.order_id,
       c.customer_unique_id,
       c.customer_state,
       o.order_status,
       o.purchase_at,
       DATE(o.purchase_at),
       COALESCE(o.order_status='delivered',0),
       i.order_item_id,
       i.product_id,
       i.seller_id,
       i.price,
       i.freight_value,
       i.shipping_limit_at,
       i.source_record_no
FROM stg_order_items AS i LEFT JOIN stg_orders AS o ON i.order_id=o.order_id LEFT JOIN stg_customers AS c ON o.customer_id=c.customer_id;
