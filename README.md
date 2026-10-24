# 数据与来源材料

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

分析代码、图表和公式见[ANALYSIS](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/ANALYSIS)，作业要求见[ASSIGNMENT](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/ASSIGNMENT)，既有报告见[REPORT](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/REPORT)。
