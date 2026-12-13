-- [S06_DATES] 既有分析层最小列集，只读
SELECT date_key, month_start, year_no, month_no FROM dim_date;

-- [S06_CUSTOMERS] 既有分析层最小列集，只读
SELECT customer_unique_id, first_observed_effective_date FROM dim_customer;

-- [S06_PRODUCTS] 既有分析层最小列集，只读
SELECT product_id, product_category_name, product_category_name_english, category_unknown, translation_missing FROM dim_product;

-- [S06_SELLERS] 既有分析层最小列集，只读
SELECT seller_id, seller_state FROM dim_seller;

-- [S06_ORDERS] 既有分析层最小列集，只读
SELECT order_id, date_key, customer_unique_id, customer_state, order_status, is_effective, price_total, payment_total, on_time, review_latest FROM fct_orders;

-- [S06_ITEMS] 既有分析层最小列集，只读
SELECT order_id, order_item_id, date_key, customer_unique_id, product_id, seller_id, is_effective, price FROM fct_order_items;

