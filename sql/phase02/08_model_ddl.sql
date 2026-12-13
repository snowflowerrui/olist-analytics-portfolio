-- stg_orders：已确认粒度与显式索引。
CREATE TABLE stg_orders (
    source_record_no BIGINT UNSIGNED NOT NULL,
    order_id VARCHAR(32) NOT NULL,
    customer_id VARCHAR(32) NOT NULL,
    order_status VARCHAR(128),
    purchase_at DATETIME,
    purchase_at_missing TINYINT UNSIGNED NOT NULL,
    purchase_at_invalid TINYINT UNSIGNED NOT NULL,
    approved_at DATETIME,
    approved_at_missing TINYINT UNSIGNED NOT NULL,
    approved_at_invalid TINYINT UNSIGNED NOT NULL,
    carrier_at DATETIME,
    carrier_at_missing TINYINT UNSIGNED NOT NULL,
    carrier_at_invalid TINYINT UNSIGNED NOT NULL,
    delivered_at DATETIME,
    delivered_at_missing TINYINT UNSIGNED NOT NULL,
    delivered_at_invalid TINYINT UNSIGNED NOT NULL,
    estimated_at DATETIME,
    estimated_at_missing TINYINT UNSIGNED NOT NULL,
    estimated_at_invalid TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (order_id),
    KEY ix_stg_orders_customer (customer_id),
    KEY ix_stg_orders_status_purchase (order_status, purchase_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- stg_customers：已确认粒度与显式索引。
CREATE TABLE stg_customers (
    source_record_no BIGINT UNSIGNED NOT NULL,
    customer_id VARCHAR(32) NOT NULL,
    customer_unique_id VARCHAR(32) NOT NULL,
    customer_zip_code_prefix VARCHAR(5),
    customer_city VARCHAR(128),
    customer_state VARCHAR(2),
    PRIMARY KEY (customer_id),
    KEY ix_stg_customer_global (customer_unique_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- stg_order_items：已确认粒度与显式索引。
CREATE TABLE stg_order_items (
    source_record_no BIGINT UNSIGNED NOT NULL,
    order_id VARCHAR(32) NOT NULL,
    order_item_id INT UNSIGNED NOT NULL,
    product_id VARCHAR(32) NOT NULL,
    seller_id VARCHAR(32) NOT NULL,
    shipping_limit_at DATETIME,
    shipping_limit_at_missing TINYINT UNSIGNED NOT NULL,
    shipping_limit_at_invalid TINYINT UNSIGNED NOT NULL,
    shipping_after_source_period TINYINT UNSIGNED NOT NULL,
    price DECIMAL(12,2),
    price_invalid TINYINT UNSIGNED NOT NULL,
    freight_value DECIMAL(12,2),
    freight_value_invalid TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (order_id, order_item_id),
    KEY ix_stg_items_seller (seller_id, order_id),
    KEY ix_stg_items_product (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- stg_order_payments：已确认粒度与显式索引。
CREATE TABLE stg_order_payments (
    source_record_no BIGINT UNSIGNED NOT NULL,
    order_id VARCHAR(32) NOT NULL,
    payment_sequential INT UNSIGNED NOT NULL,
    payment_type VARCHAR(128),
    payment_installments INT UNSIGNED,
    payment_value DECIMAL(12,2),
    payment_value_invalid TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (order_id, payment_sequential)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- stg_order_reviews：已确认粒度与显式索引。
CREATE TABLE stg_order_reviews (
    source_record_no BIGINT UNSIGNED NOT NULL,
    order_id VARCHAR(32) NOT NULL,
    review_id VARCHAR(32) NOT NULL,
    review_score TINYINT UNSIGNED,
    review_score_invalid TINYINT UNSIGNED NOT NULL,
    review_comment_title LONGTEXT,
    review_comment_message LONGTEXT,
    review_created_at DATETIME,
    review_created_at_missing TINYINT UNSIGNED NOT NULL,
    review_created_at_invalid TINYINT UNSIGNED NOT NULL,
    review_answered_at DATETIME,
    review_answered_at_missing TINYINT UNSIGNED NOT NULL,
    review_answered_at_invalid TINYINT UNSIGNED NOT NULL,
    review_answer_negative TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (order_id, review_id),
    KEY ix_stg_review_answer (order_id, review_answered_at, source_record_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- stg_products：已确认粒度与显式索引。
CREATE TABLE stg_products (
    source_record_no BIGINT UNSIGNED NOT NULL,
    product_id VARCHAR(32) NOT NULL,
    product_category_name VARCHAR(128),
    product_name_lenght DECIMAL(16,6),
    product_description_lenght DECIMAL(16,6),
    product_photos_qty DECIMAL(16,6),
    product_weight_g DECIMAL(16,6),
    product_length_cm DECIMAL(16,6),
    product_height_cm DECIMAL(16,6),
    product_width_cm DECIMAL(16,6),
    product_attributes_invalid TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- stg_sellers：已确认粒度与显式索引。
CREATE TABLE stg_sellers (
    source_record_no BIGINT UNSIGNED NOT NULL,
    seller_id VARCHAR(32) NOT NULL,
    seller_zip_code_prefix VARCHAR(5),
    seller_city VARCHAR(128),
    seller_state VARCHAR(2),
    PRIMARY KEY (seller_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- stg_category_translation：已确认粒度与显式索引。
CREATE TABLE stg_category_translation (
    source_record_no BIGINT UNSIGNED NOT NULL,
    product_category_name VARCHAR(128) NOT NULL,
    product_category_name_english VARCHAR(128),
    PRIMARY KEY (product_category_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- dim_customer：已确认粒度与显式索引。
CREATE TABLE dim_customer (
    customer_unique_id VARCHAR(32) NOT NULL,
    first_observed_effective_date DATE,
    PRIMARY KEY (customer_unique_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- dim_seller：已确认粒度与显式索引。
CREATE TABLE dim_seller (
    seller_id VARCHAR(32) NOT NULL,
    seller_state VARCHAR(2),
    seller_city VARCHAR(128),
    first_observed_effective_date DATE,
    PRIMARY KEY (seller_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- dim_product：已确认粒度与显式索引。
CREATE TABLE dim_product (
    product_id VARCHAR(32) NOT NULL,
    product_category_name VARCHAR(128),
    product_category_name_english VARCHAR(128),
    category_unknown TINYINT UNSIGNED NOT NULL,
    translation_missing TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- dim_date：已确认粒度与显式索引。
CREATE TABLE dim_date (
    date_key DATE NOT NULL,
    year_no SMALLINT UNSIGNED NOT NULL,
    month_no TINYINT UNSIGNED NOT NULL,
    month_start DATE NOT NULL,
    PRIMARY KEY (date_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- fct_orders：已确认粒度与显式索引。
CREATE TABLE fct_orders (
    order_id VARCHAR(32) NOT NULL,
    customer_unique_id VARCHAR(32),
    customer_state VARCHAR(2),
    order_status VARCHAR(128),
    purchase_at DATETIME,
    date_key DATE,
    is_effective TINYINT UNSIGNED NOT NULL,
    approved_at DATETIME,
    carrier_at DATETIME,
    delivered_at DATETIME,
    estimated_at DATETIME,
    approval_seconds BIGINT,
    approval_negative TINYINT UNSIGNED NOT NULL,
    approval_missing TINYINT UNSIGNED NOT NULL,
    post_approval_seconds BIGINT,
    post_approval_negative TINYINT UNSIGNED NOT NULL,
    post_approval_missing TINYINT UNSIGNED NOT NULL,
    pre_ship_seconds BIGINT,
    pre_ship_negative TINYINT UNSIGNED NOT NULL,
    pre_ship_missing TINYINT UNSIGNED NOT NULL,
    transit_seconds BIGINT,
    transit_negative TINYINT UNSIGNED NOT NULL,
    transit_missing TINYINT UNSIGNED NOT NULL,
    end_to_end_seconds BIGINT,
    end_to_end_negative TINYINT UNSIGNED NOT NULL,
    end_to_end_missing TINYINT UNSIGNED NOT NULL,
    on_time TINYINT,
    item_count INT UNSIGNED NOT NULL,
    payment_count INT UNSIGNED NOT NULL,
    review_count INT UNSIGNED NOT NULL,
    item_missing TINYINT UNSIGNED NOT NULL,
    payment_missing TINYINT UNSIGNED NOT NULL,
    review_missing TINYINT UNSIGNED NOT NULL,
    price_total DECIMAL(20,2),
    freight_total DECIMAL(20,2),
    payment_total DECIMAL(20,2),
    amount_difference DECIMAL(20,2),
    amount_minor_difference TINYINT UNSIGNED NOT NULL,
    valid_review_count INT UNSIGNED NOT NULL,
    review_time_unknown_count INT UNSIGNED NOT NULL,
    review_average DECIMAL(9,6),
    review_min TINYINT UNSIGNED,
    review_latest TINYINT UNSIGNED,
    multiple_reviews TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (order_id),
    KEY ix_orders_date_state (date_key, order_status),
    KEY ix_orders_customer_date (customer_unique_id, date_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;

-- fct_order_items：已确认粒度与显式索引。
CREATE TABLE fct_order_items (
    order_id VARCHAR(32) NOT NULL,
    customer_unique_id VARCHAR(32),
    customer_state VARCHAR(2),
    order_status VARCHAR(128),
    purchase_at DATETIME,
    date_key DATE,
    is_effective TINYINT UNSIGNED NOT NULL,
    order_item_id INT UNSIGNED NOT NULL,
    product_id VARCHAR(32) NOT NULL,
    seller_id VARCHAR(32) NOT NULL,
    price DECIMAL(12,2),
    freight_value DECIMAL(12,2),
    shipping_limit_at DATETIME,
    source_record_no BIGINT UNSIGNED NOT NULL,
    PRIMARY KEY (order_id, order_item_id),
    KEY ix_items_date_state (date_key, order_status),
    KEY ix_items_product_date (product_id, date_key),
    KEY ix_items_seller_date (seller_id, date_key),
    KEY ix_items_customer_date (customer_unique_id, date_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin;
