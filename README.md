# 分析、公式、代码与图表

保存当前[半导体报告](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/blob/REPORT/finance_study/outputs/金融市场学_半导体跨市场定价报告.md)的分析过程、复算代码和校验结果，同时保留两轮既有研究的完整统计材料。股票历史样本截至2025年；新增月营收截至2026年9月。

| 入口 | 内容 |
| --- | --- |
| [2026-10-26扩展实验](finance_study/experiments/20261026/README.md) | 18幅新图、非线性检验、机器学习比较与未来营收试算 |
| [幅度、速度、加速度与分布](finance_study/experiments/20261026/mathematical_dynamics.md) | 各阶导数、具体幅度、动态闭式解与概率表 |
| [已执行研究笔记本](finance_study/experiments/20261026/research_notebook.ipynb) | 13个计算单元、可编辑代码与全部图表 |
| [当前报告分析过程](docs/report_analysis_process.md) | 数据选择、模型、结果解释及逐项复核范围 |
| [当前报告复核脚本](finance_study/extension/verify_report.py) | 离线重估核心事件模型与纯价格留出模型 |
| [当前报告复核结果](finance_study/extension/outputs/report_verification/verification.json) | 7类校验、冻结来源及运行环境 |
| [研究状态](docs/research_status.md) | 研究范围、已完成成果和方法说明 |
| [图像目录](docs/figure_index.md) | 26幅既有中文图与6组扩展中英文图 |
| [原报告公式](docs/formulas_original.md) | 从既有报告源码提取的公式 |
| [扩展研究公式](docs/formulas_exploration.md) | 变量、回归、HAC、残差图与留出评分 |
| `finance_study/scripts/` | 最初研究代码；含当时生成报告所用代码，但本次不执行生成 |
| `finance_study/extension/` | 半导体扩展研究、复算及中文图输出代码 |
| `finance_study/outputs/` | 最初统计结果、来源及校验文件 |
| `finance_study/extension/outputs/` | 全部274组模型、完整系数表、留出预测及校验记录 |

## 当前报告数字复核

先按下节命令恢复冻结输入并安装依赖，再从 `finance_study` 目录执行：

```bash
python extension/verify_report.py
```

结果写入 `extension/outputs/report_verification/`，包含营收表、政策模型、投影分解、留出预测和校验摘要。共同日期表按保留的模型输出交叉核对；完整数据清洗与全部模型重估使用下节管线。

## 完整研究复算

普通克隆后切到ANALYSIS分支，再从STATISTICS取回冻结输入，保持原目录结构：

```bash
git fetch origin
git switch ANALYSIS
git restore --source 701b09a27a997baec49c3939ae63b97dffac8462 -- finance_study/data finance_study/raw finance_study/references finance_study/extension/data finance_study/extension/raw
cd finance_study
python -m pip install -r requirements.txt
python extension/run_analysis.py
```

该管线顺序运行并保留日志。原始研究另见`docs/original_package_README.md`；不需要重新下载行情。

中文图：`python extension/figures_zh.py --font /path/to/NotoSansCJKsc-Regular.otf`。不指定字体时脚本从Noto官方仓库取得冻结哈希对应版本；SVG内嵌字形轮廓，查看图像不依赖本机中文字体。字体许可见`docs/LICENSE-NotoCJK.txt`。

[数据分支](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/STATISTICS) · [作业要求](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/ASSIGNMENT) · [报告](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/REPORT)

更新时间：2026-10-25。

当前[Markdown正文](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/blob/REPORT/finance_study/outputs/金融市场学_半导体跨市场定价报告.md)已嵌入6幅中文PNG，并提供SVG；正文图号与研究图号的对应关系见[图像目录](docs/figure_index.md)。

## 详尽研究版的证据表

[详尽研究版](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/blob/REPORT/finance_study/outputs/金融市场学_半导体跨市场定价报告_详尽研究版.md) · [分析过程](docs/report_analysis_process.md) · [18张表及校验](finance_study/extension/outputs/extended_report_evidence/)

从finance_study运行 `python extension/build_extended_tables.py` 可从冻结结果重建证据表。该步骤不重估模型，不刷新数据；完整重估仍按上文管线执行。

