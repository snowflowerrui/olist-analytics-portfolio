-- Phase 02 · Task 02 原始层 DDL，负责人已通过设计评审。
-- 仅在已认证并确认由负责人预建的项目库为空后执行。本文件只定义九表。
-- 每条语句只指向指定项目库，不使用 IF NOT EXISTS 掩盖结构冲突。
-- source_record_no 由导入器按逻辑 CSV 记录位置赋值，从 1 开始。
-- 原始 52 列保留文本和原拼写，业务键与外键由后续质量检查验证。

-- 客户，来源 olist_customers_dataset.csv
CREATE TABLE `olist_business_analytics`.`raw_customers` (
    `source_record_no` BIGINT UNSIGNED NOT NULL,
    `customer_id` LONGTEXT NULL,
    `customer_unique_id` LONGTEXT NULL,
    `customer_zip_code_prefix` LONGTEXT NULL,
    `customer_city` LONGTEXT NULL,
    `customer_state` LONGTEXT NULL,
    PRIMARY KEY (`source_record_no`)
) ENGINE = InnoDB
  DEFAULT CHARACTER SET = utf8mb4
  COLLATE = utf8mb4_0900_bin;

-- 地理位置，来源 olist_geolocation_dataset.csv
CREATE TABLE `olist_business_analytics`.`raw_geolocation` (
    `source_record_no` BIGINT UNSIGNED NOT NULL,
    `geolocation_zip_code_prefix` LONGTEXT NULL,
    `geolocation_lat` LONGTEXT NULL,
    `geolocation_lng` LONGTEXT NULL,
    `geolocation_city` LONGTEXT NULL,
    `geolocation_state` LONGTEXT NULL,
    PRIMARY KEY (`source_record_no`)
) ENGINE = InnoDB
  DEFAULT CHARACTER SET = utf8mb4
  COLLATE = utf8mb4_0900_bin;

-- 订单商品明细，来源 olist_order_items_dataset.csv
CREATE TABLE `olist_business_analytics`.`raw_order_items` (
    `source_record_no` BIGINT UNSIGNED NOT NULL,
    `order_id` LONGTEXT NULL,
    `order_item_id` LONGTEXT NULL,
    `product_id` LONGTEXT NULL,
    `seller_id` LONGTEXT NULL,
    `shipping_limit_date` LONGTEXT NULL,
    `price` LONGTEXT NULL,
    `freight_value` LONGTEXT NULL,
    PRIMARY KEY (`source_record_no`)
) ENGINE = InnoDB
  DEFAULT CHARACTER SET = utf8mb4
  COLLATE = utf8mb4_0900_bin;

-- 订单支付，来源 olist_order_payments_dataset.csv
CREATE TABLE `olist_business_analytics`.`raw_order_payments` (
    `source_record_no` BIGINT UNSIGNED NOT NULL,
    `order_id` LONGTEXT NULL,
    `payment_sequential` LONGTEXT NULL,
    `payment_type` LONGTEXT NULL,
    `payment_installments` LONGTEXT NULL,
    `payment_value` LONGTEXT NULL,
    PRIMARY KEY (`source_record_no`)
) ENGINE = InnoDB
  DEFAULT CHARACTER SET = utf8mb4
  COLLATE = utf8mb4_0900_bin;

-- 订单评价，来源 olist_order_reviews_dataset.csv
CREATE TABLE `olist_business_analytics`.`raw_order_reviews` (
    `source_record_no` BIGINT UNSIGNED NOT NULL,
    `review_id` LONGTEXT NULL,
    `order_id` LONGTEXT NULL,
    `review_score` LONGTEXT NULL,
    `review_comment_title` LONGTEXT NULL,
    `review_comment_message` LONGTEXT NULL,
    `review_creation_date` LONGTEXT NULL,
    `review_answer_timestamp` LONGTEXT NULL,
    PRIMARY KEY (`source_record_no`)
) ENGINE = InnoDB
  DEFAULT CHARACTER SET = utf8mb4
  COLLATE = utf8mb4_0900_bin;

-- 订单，来源 olist_orders_dataset.csv
CREATE TABLE `olist_business_analytics`.`raw_orders` (
    `source_record_no` BIGINT UNSIGNED NOT NULL,
    `order_id` LONGTEXT NULL,
    `customer_id` LONGTEXT NULL,
    `order_status` LONGTEXT NULL,
    `order_purchase_timestamp` LONGTEXT NULL,
    `order_approved_at` LONGTEXT NULL,
    `order_delivered_carrier_date` LONGTEXT NULL,
    `order_delivered_customer_date` LONGTEXT NULL,
    `order_estimated_delivery_date` LONGTEXT NULL,
    PRIMARY KEY (`source_record_no`)
) ENGINE = InnoDB
  DEFAULT CHARACTER SET = utf8mb4
  COLLATE = utf8mb4_0900_bin;

-- 商品，来源 olist_products_dataset.csv
CREATE TABLE `olist_business_analytics`.`raw_products` (
    `source_record_no` BIGINT UNSIGNED NOT NULL,
    `product_id` LONGTEXT NULL,
    `product_category_name` LONGTEXT NULL,
    `product_name_lenght` LONGTEXT NULL,
    `product_description_lenght` LONGTEXT NULL,
    `product_photos_qty` LONGTEXT NULL,
    `product_weight_g` LONGTEXT NULL,
    `product_length_cm` LONGTEXT NULL,
    `product_height_cm` LONGTEXT NULL,
    `product_width_cm` LONGTEXT NULL,
    PRIMARY KEY (`source_record_no`)
) ENGINE = InnoDB
  DEFAULT CHARACTER SET = utf8mb4
  COLLATE = utf8mb4_0900_bin;

-- 商家，来源 olist_sellers_dataset.csv
CREATE TABLE `olist_business_analytics`.`raw_sellers` (
    `source_record_no` BIGINT UNSIGNED NOT NULL,
    `seller_id` LONGTEXT NULL,
    `seller_zip_code_prefix` LONGTEXT NULL,
    `seller_city` LONGTEXT NULL,
    `seller_state` LONGTEXT NULL,
    PRIMARY KEY (`source_record_no`)
) ENGINE = InnoDB
  DEFAULT CHARACTER SET = utf8mb4
  COLLATE = utf8mb4_0900_bin;

-- 品类翻译，来源 product_category_name_translation.csv
CREATE TABLE `olist_business_analytics`.`raw_category_translation` (
    `source_record_no` BIGINT UNSIGNED NOT NULL,
    `product_category_name` LONGTEXT NULL,
    `product_category_name_english` LONGTEXT NULL,
    PRIMARY KEY (`source_record_no`)
) ENGINE = InnoDB
  DEFAULT CHARACTER SET = utf8mb4
  COLLATE = utf8mb4_0900_bin;
