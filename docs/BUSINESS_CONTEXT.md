# Olist 商业背景与历史交易流程

Phase 01 · Task 01｜研究日期 2026-12-04

## 一、2016—2018 年的业务定位

**公开资料已证实。** Olist Store 在巴西第三方电商交易平台（Marketplace，即由渠道运营方承载多家商家销售的线上市场）内以官方店铺聚合供给。商家通过一份与 Olist 的合同接入多个渠道。Olist 介于供货商家与销售渠道之间，同时提供软件即服务（Software as a Service，SaaS，即通过在线系统提供经营功能）。公司沿革把主要渠道官方店铺列在 2016 年，创始人在 2017 年把模式描述为 SaaS 与 Marketplace 的结合。[^timeline][^founder][^data]

| 参与方 | 2016—2018 年场景中的角色 |
|---|---|
| 第三方电商渠道 | 提供面向消费者的销售入口，展示 Olist 店铺及其商品。同期资料提到 B2W、Walmart 等合作方，具体样本订单对应哪个渠道待确认。[^founder][^gazeta] |
| Olist Store | 对接渠道、组织商品上架，集中管理商品、库存、订单、交付、客服和支付相关运营，为商家提供统一工作入口。[^founder][^gazeta] |
| 合作商家 | 提供商品并履约。一份 2017 年报道描述了商家打包后交给巴西邮政的做法。Olist 官方复刊的 2017 年商家访谈也举例说明了集中管理多渠道销售的实际用途。[^gazeta][^merchant] |
| 消费者和物流伙伴 | 消费者在第三方渠道的 Olist 店铺购买，商家使用 Olist 的物流伙伴向消费者发货。[^data] |

研究对象是历史 Olist Store 交易。公司 2021 年收购企业资源计划系统（Enterprise Resource Planning，ERP）Tiny 和电商平台 Vnda，后续推出品牌化的物流等产品。这些沿革帮助划定时期，历史物流合作可由数据集说明与同期报道直接支持。[^timeline][^data][^gazeta]

## 二、订单到评价的业务流程

| 环节 | 已有证据与分析边界 |
|---|---|
| 商品上架与下单 | 商家供货，Olist 管理商品在合作渠道展示，消费者通过渠道下单。发布方说明一笔订单可含多个商品，各商品可能由不同商家履约。[^gazeta][^data] |
| 支付及商家结算 | 发布方说明订单数据覆盖支付维度。2017 年创始人说明 Olist 集中管理支付，同期报道提到 Olist 向商家转付销售款。各渠道的收款主体、订单确认与支付的精确时序、结算日程及退款扣减规则未知。[^data][^founder][^mercado] |
| 发货与配送 | 消费者购买后，商家收到履约通知，通过物流伙伴把商品发给消费者。同期报道描述了一个邮政交接流程，各渠道、商家或地区的实际交接规则仍待确认。[^data][^gazeta] |
| 评价 | 消费者收货或到达预计送达日期时，发布方描述会发送邮件满意度调查，消费者可给购买体验打分并留言。评价可能涉及整笔订单的经历，按商家归因需先核实订单与商品、评价的关系。[^data] |

## 三、收入和成本的证据边界

| 证据状态 | 业务判断 |
|---|---|
| 已证实的收费方式 | 创始人 2017 年公开说明，Olist 收取来自商家的周期性订阅费和随销售变化的佣金。两项分别对应服务使用和交易完成后的收费来源。[^founder] |
| 同期公开报价，适用范围待确认 | 2017 年 6 月报道提到按商品销售额表述的佣金，11 月报道则明确写到按包含运费的订单最终价格收费。两者都报道过 20%，但表述和报价时间不同。资料无法确认是费基改变、方案差异还是报道详略所致，也无法把单一费率或费基应用到 2016—2018 年每笔订单。[^mercado][^gazeta] |
| 合理推断的成本项 | 从渠道协作、系统建设、订单及客服运营可以推断，渠道费用、技术和人员投入可能构成成本。若 Olist 承担配送、支付处理、售后赔付或促销补贴，也可能产生相应可变成本。实际承担主体、金额及是否净额列示未知。[^founder][^gazeta] |
| 未知的财务口径 | 历史订单逐笔费率、商家套餐与实收订阅费、渠道分成、物流结算、退款及补贴负担、商品成本和平台利润均缺少可核对证据。平台营业收入的确认需要合同、结算及会计记录。 |

**分析上要区分三种金额。** 商品交易总额（Gross Merchandise Value，GMV）描述交易规模，用户支付额反映消费者支付，平台营业收入要依据 Olist 实际提供的服务和对应结算确认。举例而言，消费者支付一笔含运费的款项，款项可能在商家、渠道和物流服务商之间分配。历史报道能说明收费结构，无法替我们还原这笔款项的分配。后续价值测算如需要费率，须注明假设来源和适用范围。

## 四、公开数据的范围与下一步边界

Olist 在 Kaggle 将其说明为 2016—2018 年巴西多个电商渠道中经 Olist Store 发生的约 10 万笔匿名化真实订单。评价文本中的部分商家及合作方名称被替换。Kaggle 官方元数据标注许可为 CC BY-NC-SA 4.0（署名、非商业性使用、相同方式共享）。约 10 万笔是发布方描述，本地 CSV 的版本一致性、实际记录数、日期覆盖与关联质量待 Task 02–04 核验。样本代表性及其与同期公司整体交易的关系仍未知。[^data][^metadata]

本研究使用 2017 年同期材料解释交易模式，以官方数据说明确认发布范围和流程，以后续公司材料辅助核对沿革。项目中的历史费率、策略和正式指标口径仍待负责人确认。

## 五、资料与日期

[^data]: Olist 发布的 [Kaggle 数据卡](https://www.kaggle.com/olistbr/brazilian-ecommerce)。说明所覆盖的交易发生于 2016—2018 年，支持数据范围、匿名化与履约评价流程。
[^metadata]: [Kaggle 官方数据集元数据](https://www.kaggle.com/api/v1/datasets/view/olistbr/brazilian-ecommerce)。记录最近更新为 2021-10-01（UTC），列明发布许可。
[^founder]: Tiago Dalvi（Olist 创始人），[关于 Olist 客户关系运营的自述](https://medium.com/@tiago_dalvi/a-revolu%C3%A7%C3%A3o-na-%C3%A1rea-de-relacionamento-com-o-cliente-no-olist-b9a764da2f68)，2017-05-03。支持当期渠道协议、集成服务及收入结构。
[^timeline]: Olist [官方公司沿革](https://olist.com/sobre-nos/)，页面未标发布日期，2026-12-04 查阅。用于区分 2016 年的官方店铺与后续产品演进。
[^merchant]: Olist [Real Times 商家案例](https://olist.com/blog/pt/olist/casos-de-uso/case-olist-e-real-times/)，访谈于 2017 年 11 月，网页发布于 2021-07-28。商家自述，用于说明集中管理的具体场景。
[^gazeta]: Gazeta do Povo [Olist 在主要电商渠道内的店铺模式](https://www.gazetadopovo.com.br/economia/nova-economia/olist-quer-ser-a-maior-loja-virtual-dentro-dos-principais-marketplaces-do-pais-3xbe9k4mn13uzs1pm60ym6znz/)，2017-11-14。同期报道，含创始人访谈，支持上架和发货示例及当时报价。
[^mercado]: Mercado & Consumo [Olist 帮助小商家进入电商渠道](https://mercadoeconsumo.com.br/26/06/2017/noticias/startup-ajuda-pequenos-lojistas-a-vender-produtos-em-marketplaces/)，2017-06-26。转载自 Pequenas Empresas & Grandes Negócios，支持商家转款描述及当期收费报道。

## Task 01 负责人验收

2026-12-04，负责人确认历史研究对象及佣金报道用途，见 [决策记录](DECISION_LOG.md)。候选研究主线与复盘要点见 [业务问题](BUSINESS_QUESTIONS.md)。
