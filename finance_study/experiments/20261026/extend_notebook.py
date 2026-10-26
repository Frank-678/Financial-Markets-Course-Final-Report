#!/usr/bin/env python3
"""Append reproducible mathematics cells without deleting earlier outputs."""
from pathlib import Path
import nbformat as nbf

ROOT=Path(__file__).resolve().parent


def main():
    path=ROOT/'research_notebook.ipynb'
    nb=nbf.read(path,as_version=4)
    nb.cells=[c for c in nb.cells if 'dynamics' not in c.metadata.get('tags',[])]
    md=nbf.v4.new_markdown_cell(
        '## 幅度、速度、加速度与概率分布\n\n'
        '新增补充见[数学关系报告](mathematical_dynamics.md)。'
        '区分对消息求导与对时间差分；给出实际幅度、三阶变化、AR(1)闭式解及180个经验预测情景。'
        '本节在前轮结果之后追加，不另称独立确认实验；三次响应曲线未通过本轮联合多重检验。'
        '\n\n同比对数增长的条件中心路径为：'
        '\n\n$$'+chr(92)+'widehat g_h=0.171455+0.264532(0.707678)^h.$$'
        '\n\n偏离模型均衡的幅度每月衰减29.2%，不等于营收每月下降29.2%。')
    first=nbf.v4.new_code_cell(
        "from pathlib import Path\nimport os,sys\nimport pandas as pd\n"
        "from IPython.display import display,Image\n"
        "ROOT=Path.cwd()\n"
        "if not (ROOT/'mathematical_dynamics.py').exists():\n"
        "    ROOT=ROOT/'finance_study/experiments/20261026'\n"
        "sys.path.insert(0,str(ROOT));os.chdir(ROOT)\n"
        "FONT=Path(os.environ.get('FINANCE_FONT_PATH',str(ROOT.parents[1]/'fonts/NotoSansCJKsc-Regular.otf')))\n"
        "import mathematical_dynamics as dynamics\nimport validate_dynamics\n"
        "dynamics.main(FONT)\nvalidate_dynamics.main()\n"
        "display(pd.read_csv(ROOT/'outputs/monthly_dynamics.csv')[['date','revenue_billion_ntd','revenue_d1','revenue_d2','revenue_d3']].tail(4))\n"
        "display(pd.read_csv(ROOT/'outputs/response_derivatives.csv').query('u == 0').round(4))\n"
        "display(Image(filename=str(ROOT/'figures/15_time_derivatives.png')))\n"
        "display(Image(filename=str(ROOT/'figures/16_response_derivatives.png')))")
    second=nbf.v4.new_code_cell(
        "display(pd.read_csv(ROOT/'outputs/forecast_probability_table.csv').query('horizon == 2'))\n"
        "display(pd.read_csv(ROOT/'outputs/forecast_empirical_quantiles.csv').round(2))\n"
        "display(pd.read_csv(ROOT/'outputs/empirical_distribution_coverage.csv').query('horizon == 1').round(4))\n"
        "display(Image(filename=str(ROOT/'figures/17_dynamic_decay.png')))\n"
        "display(Image(filename=str(ROOT/'figures/18_probability_distributions.png')))")
    for cell in [md,first,second]:cell.metadata['tags']=['dynamics']
    nb.cells.extend([md,first,second])
    nbf.validate(nb);nbf.write(nb,path)
    print('Mathematics cells appended; previous outputs retained')


if __name__=='__main__':main()
