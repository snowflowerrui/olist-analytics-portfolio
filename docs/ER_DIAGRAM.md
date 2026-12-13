# 九张原始数据表逻辑关系图

以下基数依据 Task 03 本地精确匹配。虚线表示原始逻辑关联，CSV 没有物理数据库约束。图中的 PK 表示当前样本通过非空唯一验证的**建议候选键**，FK 表示**逻辑引用字段**。多个 PK 标记共同表示联合键，正式声明等待后续建模。邮编是匹配字段，地理表无合格候选主键。

```mermaid
erDiagram
    ORDERS ||..|| CUSTOMERS : "客户标识 双向完整"
    ORDERS ||..o{ ORDER_ITEMS : "订单号 775笔无明细"
    ORDERS ||..o{ ORDER_PAYMENTS : "订单号 1笔无支付"
    ORDERS ||..o{ ORDER_REVIEWS : "订单号 768笔无评价"
    PRODUCTS ||..|{ ORDER_ITEMS : "商品标识 双向完整"
    SELLERS ||..|{ ORDER_ITEMS : "商家标识 双向完整"
    TRANSLATION o|..|{ PRODUCTS : "葡语品类 623个商品未匹配"
    CUSTOMERS }o..o{ GEOLOCATION : "邮编 多对多 278条客户未匹配"
    SELLERS }o..o{ GEOLOCATION : "邮编 多对多 7条商家未匹配"
    ORDERS {
        string order_id PK "一行一订单"
        string customer_id FK "订单关联客户标识"
    }
    CUSTOMERS {
        string customer_id PK "一行一订单关联客户记录"
        string customer_unique_id "跨订单标识 可重复"
        string customer_zip_code_prefix "邮编连接字段"
    }
    ORDER_ITEMS {
        string order_id PK, FK "一行一商品明细"
        int order_item_id PK "订单内商品明细序号"
        string product_id FK "商品"
        string seller_id FK "商家"
    }
    ORDER_PAYMENTS {
        string order_id PK, FK "一行一支付明细"
        int payment_sequential PK "订单内支付序号"
    }
    ORDER_REVIEWS {
        string order_id PK, FK "一行一评价记录"
        string review_id PK "单列可重复 联合唯一"
    }
    PRODUCTS {
        string product_id PK "一行一商品"
        string product_category_name FK "可空或未翻译"
    }
    SELLERS {
        string seller_id PK "一行一商家"
        string seller_zip_code_prefix "邮编连接字段"
    }
    GEOLOCATION {
        string geolocation_zip_code_prefix "一行一位置观测 前缀可重复"
        string geolocation_city "同前缀可能多城市"
        string geolocation_state "同前缀可能多州"
    }
    TRANSLATION {
        string product_category_name PK "一行一葡语品类翻译"
    }
```

商品明细、支付与评价共享订单号，分别保有各自的记录粒度。直接把这三个分支接到订单上，会对具有多条同类明细的订单产生组合行。

## 计划中的分析模型

计划将订单事实与商品明细事实分别组织在订单和明细粒度上，通过已核验的用户、日期、商品及商家维度开展分析。支付和评价可保留辅助事实，在需要订单汇总时先统一粒度。地理维度仅在明确代表点和冲突处理后设计。此设计待确认，原始关系图描述的是当前文件实测关系。

## Task 08 已批准的分析层约定

以下为已批准设计，实际 MySQL 实施待认证。

- dim_customer（跨订单客户标识）与 dim_date（下单日期）是一对多地分别过滤 fct_orders 和 fct_order_items。
- dim_product 按 product_id 一对多过滤 fct_order_items；dim_seller 按 seller_id 一对多过滤 fct_order_items。品类及翻译位于商品维度，商家和客户州各自保留。
- fct_orders 为一行一订单，独立左连接订单粒度的商品、支付及评价汇总。fct_order_items 为一行一商品明细，无订单级付款与评价。两个事实在 Power BI 不建立直接互筛。
- 八张标准化表的原始记录可由 source_record_no 回溯。原始地理观测不接事实。每张表、键、索引及全部字段见 [DDL](../sql/phase02/08_model_ddl.sql) 与 [Model DDL](../sql/phase02/08_model_ddl.sql)。
