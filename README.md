# 数据与来源材料

## 2026-10-26新增官方营收数据

[2026年1—9月营收与来源](finance_study/experiments/20261026/sources/)：9个月合计3,898,727百万新台币，未经审计；附官方页面快照、提取数据、哈希与第四季度美元营收指引。历史股票价格保持冻结，未新增2026年股票行情。

[计算与回测](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/ANALYSIS/finance_study/experiments/20261026)区分历史事实、当期估计、未来预测与公司经营指引。

归档研究所用的原始数值材料、行情快照、清洗面板、公告日历、来源目录和两份研究数据包。文件按原研究目录保留，未刷新行情或重估模型。

| 位置 | 内容 |
| --- | --- |
| `finance_study/data/` | 最初研究的国债拍卖、利率、汇率、企业行情、营收与事件面板 |
| `finance_study/raw/` | 最初下载的数值响应、营收页面、日历与来源清单 |
| `finance_study/extension/data/` | 半导体企业扩展行情、共同日期、配对及政策和营收事件面板 |
| `finance_study/extension/raw/` | 扩展研究的原始下载、官方政策数据、材料快照与下载记录 |
| `finance_study/references/` | 原稿参考来源目录 |
| `archives/` | 两份研究资料包；较大一份分卷保存，附整包及分卷校验值 |
| `CSV_DATA_INVENTORY.csv` | CSV逐文件行数、列数与字段名 |
| `ARCHIVE_MANIFEST.csv` | 本分支逐文件字节数、SHA-256与Git blob哈希 |

总体历史研究窗口为2010—2025年；原始官方政策工作簿和日历可含2026年记录，现有回归仍截至2025年。新一轮2026年行情验证尚未完成，不列作已完成成果。

原始下载目录同时保留失败尝试及错误记录；成功输入以来源清单、规范化面板和[分析分支](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/ANALYSIS)的校验结果为准。来源材料中的教学参数情景与历史实测数据分别标明。

原始数据提供方及研究文献的署名、来源链接与权利归属保持原样。没有下载到本地的参考文献以来源链接归档，不补造原文。

较大历史压缩包的分卷文件名以`.part001`、`.part002`结尾。在仓库根目录运行`python archives/reassemble.py`即可恢复完整ZIP，脚本逐卷和整包校验SHA-256。原始表格已全部单独归档，浏览数据无需先重组压缩包。

分析代码、图表和公式见[ANALYSIS](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/ANALYSIS)，作业要求见[ASSIGNMENT](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/ASSIGNMENT)，当前报告及历史稿见[REPORT](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/REPORT)。

## 当前 Markdown 报告的数据入口

[报告正文](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/blob/REPORT/finance_study/outputs/金融市场学_半导体跨市场定价报告.md) · [分析过程](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/blob/ANALYSIS/docs/report_analysis_process.md)

| 输入 | 用途 |
| --- | --- |
| `finance_study/extension/data/revenue_event_panel.csv` | 营收更新、AR(1)参考误差与公告日收益 |
| `finance_study/extension/data/policy_robust_panel.csv` | 当次目标意外、季度利率期货与股票收益 |
| `finance_study/extension/data/asian_balanced_panel.csv` | 八只股票共同日期的开盘比较 |
| `finance_study/extension/data/TSMC_intraday_panel.csv` | 台积电纯价格日内/隔夜及时间留出检验 |
| `finance_study/extension/data/SMIC_paired_panel.csv` | 同公司两地股票的历史比较 |

所用输入固定于 `701b09a27a997baec49c3939ae63b97dffac8462`。文件版本、字节数及校验值见[报告来源清单](docs/current_report_sources.json)。此轮整理新增来源映射，历史输入保持原样。更新时间：2026-10-25。

## 详尽研究版的数据口径

[课程版](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/blob/REPORT/finance_study/outputs/金融市场学_半导体跨市场定价报告.md)与[详尽研究版](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/blob/REPORT/finance_study/outputs/金融市场学_半导体跨市场定价报告_详尽研究版.md)共用现有冻结输入，历史样本仍截至2025年。详尽版18张证据表来自ANALYSIS既有结果，未新增市场下载或改写原始价格。

