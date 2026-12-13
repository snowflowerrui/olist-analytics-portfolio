# Olist 电商经营分析与策略价值评估

**业务问题：GMV 快速增长时，商家经营质量是否同步改善，哪些商家值得优先试点？**

这是基于 Olist 巴西历史交易数据的个人求职作品。项目覆盖数据审计、经营诊断、策略测算和管理层展示；策略尚未在真实业务中实施。

[完整商业报告](outputs/final/OLIST_BUSINESS_ANALYSIS_REPORT.md) · [数据模型](docs/ER_DIAGRAM.md) · [指标口径](docs/METRIC_DICTIONARY.md) · [Agent 验收摘要](docs/AGENT_EVALUATION_SUMMARY.md)

## 核心发现

| 发现 | 对经营决策的意义 |
|---|---|
| 核心同比商品 GMV **+134.42%** | 比较 2017 与 2018 年各自 2—7 月。消费者侧与商家侧归因均显示规模为主要贡献项，两套归因分别解释同一净增量。 |
| **553** 家持续交易商家中 **239** 家 GMV 下降 | 平台总量增长可以与部分存量商家经营下滑并存。恢复交易类别受比较窗口影响。 |
| 历史截点识别 **1,321** 家合资格商家，90 日自然交易率 **31.11%** | 先验证可触达、响应和实际成本，再按交易间隔分层设置对照。 |
| 中性演示情景 ROI **25.87%**，盈亏平衡需净提升 **5.56 个百分点** | 情景用于评估试点条件。真实效果与可招募规模仍需验证。 |

![Power BI 商家经营价值页，展示四类商家流转和交易持续性](outputs/final/power-bi-screenshots/03-seller-value.png)

[GMV 增长归因](outputs/final/power-bi-screenshots/02-gmv-attribution.png) · [策略商业价值](outputs/final/power-bi-screenshots/06-strategy-value.png) · [Excel 模型方法与情景](docs/phases/PHASE_05_VALUE_MODEL.md)

## 数据与方法

九个源 CSV，共 52 个原始字段、1,550,922 条源记录。主分析期为 2017-02-01 至 2018-07-31。商品 GMV 按下单日期计入，仅汇总已送达订单的商品价格，运费单独统计。

- **MySQL**。RAW 层保留原始文本，STG 层做类型转换和质量标记。订单事实 99,441 行、商品明细事实 112,650 行，商品、支付及评价先独立聚合，再按订单关联。[模型 SQL](sql/phase02/08_model_load.sql)
- **Python 与经营分析**。消费者、商家、量价三视角对账。另用独立计算核对结果。[归因 SQL](sql/phase03_04/02_gmv_attribution.sql) · [分解实现](scripts/summarize_phase03_04.py) · [商家截点 SQL](sql/phase05/01_seller_decision_baseline.sql)
- **Excel、Power BI、Agent**。工作簿用于财务情景、敏感性与试验功效。Power BI 六页用于浏览经营结果，Agent 使用具名查询工具和证据索引。公开版以截图、方法和源码展示这些成果。

## 本机复现

1. 从 Kaggle 下载九份原始 CSV，解压到本地 `data/raw/`。项目验证过的 Python 环境为 3.9.13、MySQL 为 8.0.45。创建独立项目数据库及最小权限账号，连接参数可参考 `.env.example`。密码由脚本在本机隐藏输入。
2. 在项目根目录用 PowerShell 安装依赖并核验源文件。实际建库、导入与分析请使用独立数据库。公开版保留了执行入口与 SQL。
   
   ```powershell
   py -3.9 -m venv .venv
   $py = '.\.venv\Scripts\python.exe'
   & $py -m pip install -r requirements.txt
   & $py scripts/import_raw_data.py --local-check
   ```
3. 按需依次使用 `import_raw_data.py --initialize`、`import_raw_data.py --import-data`、`verify_raw_import.py`、`run_phase02_model.py --build`、`run_phase02_model.py --verify`，再运行经营专题入口 `run_phase03_04.py` 与 `run_phase03_04_batch02.py`。在本机复现副本中，把第二批汇总脚本的 `FIRST` 更新为本轮实际第一批目录。生成 Phase 05 独立基准并运行 Phase 05 后，如继续重建专题导入或 Agent 快照，核对 `phase06_data.py` 的 B1/B2/B5 与本轮路径。
4. 部分 Agent、Power BI 与 Excel 脚本依赖本机快照、批次产物或工作簿。公开版提供源码供审查，开箱可浏览的成果见报告、截图和评测摘要。

## 贡献与许可

负责人确定经营问题和指标口径，独立编写并运行 Phase 02 Task 05 练习 01，并完成本机数据库、Excel 和 Power BI 验收。SQL、Python、模型和工具的其余主要实现有 AI 辅助。项目为个人作品，与 Olist 无委托关系。

数据来源为 Olist 发布的 **Brazilian E-Commerce Public Dataset by Olist**。项目对其做了类型标准化、关联、汇总及业务指标计算。数据许可为 **CC BY-NC-SA 4.0**，第三方材料沿用其适用许可。本仓库提供数据来源链接和分析成果，原始数据由读者自行取得。[Kaggle 数据页](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) · [许可条款](https://creativecommons.org/licenses/by-nc-sa/4.0/) · [研究局限](docs/LIMITATIONS.md)
