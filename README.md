# 分析、公式、代码与图表

保留两轮研究的计算材料。所有已有统计结果原样归档；本次新增图表中文版本和材料索引，没有重写最终论文，也没有重新筛选模型。

| 入口 | 内容 |
| --- | --- |
| [研究状态](docs/research_status.md) | 研究范围、已完成成果和方法说明 |
| [图像目录](docs/figure_index.md) | 26幅既有中文图与6组扩展中英文图 |
| [原报告公式](docs/formulas_original.md) | 从既有报告源码提取的公式 |
| [扩展研究公式](docs/formulas_exploration.md) | 变量、回归、HAC、残差图与留出评分 |
| `finance_study/scripts/` | 最初研究代码；含当时生成报告所用代码，但本次不执行生成 |
| `finance_study/extension/` | 半导体扩展研究、复算及中文图输出代码 |
| `finance_study/outputs/` | 最初统计结果、来源及校验文件 |
| `finance_study/extension/outputs/` | 全部274组模型、完整系数表、留出预测及校验记录 |

## 复算

普通克隆后切到ANALYSIS分支，再从STATISTICS取回冻结输入，保持原目录结构：

```bash
git fetch origin
git switch ANALYSIS
git restore --source origin/STATISTICS -- finance_study/data finance_study/raw finance_study/references finance_study/extension/data finance_study/extension/raw
cd finance_study
python -m pip install -r requirements.txt
python extension/run_analysis.py
```

该管线顺序运行并保留日志。原始研究另见`docs/original_package_README.md`；不需要重新下载行情。

中文图：`python extension/figures_zh.py --font /path/to/NotoSansCJKsc-Regular.otf`。不指定字体时脚本从Noto官方仓库取得冻结哈希对应版本；SVG内嵌字形轮廓，查看图像不依赖本机中文字体。字体许可见`docs/LICENSE-NotoCJK.txt`。

[数据分支](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/STATISTICS) · [作业要求](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/ASSIGNMENT) · [既有报告](https://github.com/Frank-678/Financial-Markets-Course-Final-Report/tree/REPORT)
