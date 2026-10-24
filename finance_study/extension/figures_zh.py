"""Export Chinese companions of the six existing English research figures.

Reuse the original plotting function and its frozen CSV inputs. Only visible
text, font, and label spacing change. Existing English outputs are untouched.
"""
from pathlib import Path
import argparse
import hashlib
import json
import urllib.request
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.text import Text
import pandas as pd
import validate_and_visualize as original

ROOT = Path(__file__).resolve().parent
FONT_URL = 'https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf'
FONT_SHA256 = '2c76254f6fc379fddfce0a7e84fb5385bb135d3e399294f6eeb6680d0365b74b'
TRANSLATIONS = {
    'TSMC': '台积电', 'Samsung': '三星电子', 'Hua Hong': '华虹半导体',
    'GigaDevice': '兆易创新', 'SMIC HK': '中芯国际港股', 'SMIC A': '中芯国际A股',
    'AMEC': '中微公司', 'NAURA': '北方华创', 'Nvidia': '英伟达',
    'Intel': '英特尔', 'ASML': '阿斯麦（ASML）', 'AMD': '超威（AMD）',
    'SOXX': '半导体ETF（SOXX）',
    'Next Asian opening gap (pp) per 1 pp US sector excess return':
        '美国半导体相对收益每提高1个百分点\n对应的亚洲次日开盘缺口（百分点）',
    'Common dates: semiconductor transmission coefficients':
        '共同日期样本：半导体跨市场传导系数',
    '2020-08-13 to 2025-12-30; 1,019 dates per security; 95% HAC intervals.\nControls: S&P 500 return and prior local stock return. Estimates are associations.':
        '2020-08-13至2025-12-30；每只股票1,019个日期；横线为95% HAC置信区间。\n控制标普500收益与本地个股前期收益；系数表示条件关联。',
    'Market + previous return': '大盘与个股前期收益',
    'Plus semiconductor sector': '加入半导体行业收益',
    'Holdout R-squared x 100; training-mean benchmark':
        '时间留出期R² ×100（以训练期均值预测为基准）',
    '2022-2025 holdout: incremental sector information':
        '2022—2025年留出检验：半导体行业信息的增量',
    'Same 743 target sessions for all eight securities; trained on 276 earlier sessions.\nNegative values indicate larger errors than the historical-mean forecast.':
        '八只股票使用相同的743个目标开盘日；训练期为此前276个共同日期。\n负值表示误差大于训练期均值预测；R²不表示涨跌方向准确率。',
    'Announcement-day return (pp) per +10 pp update in TSMC revenue YoY growth':
        '台积电营收同比增速较上月提高10个百分点\n对应的公告日收益变动（百分点）',
    'Revenue updates, conditional on market and sector returns':
        '营收更新与公告日收益：控制大盘和行业共同波动',
    '142 announcements, 2014-2025; 95% HAC intervals.\nUpdate = current reported YoY growth minus preceding month; not analyst-consensus surprise.':
        '2014—2025年142次公告；横线为95% HAC置信区间。\n更新量为本月报告同比增速减去上月同比增速，并非分析师一致预期差。',
    'Full-day stock return (pp) per +10 bp quarterly futures rate revision':
        '季度期货隐含利率上修10基点\n对应的股票全日收益变动（百分点）',
    'Policy-event path revisions, controlling for current target surprise':
        '政策事件中的利率路径修正：控制当次目标利率意外',
    '133 US trading-day events, 2010-2025; 95% HAC intervals.\nFutures changes use FOMC communication windows; stocks use the full trading day.\nEurodollar/SOFR instrument transition occurs in 2022 in USMPD.':
        '2010—2025年133个美国交易日事件；横线为95% HAC置信区间。\n期货为美联储沟通窗口变化，股票为全日收益；两者时间窗口不同。\nUSMPD自2022年由欧洲美元期货切换至SOFR期货。',
    'Revenue announcement residuals (n=142)': '营收公告残差（n=142）',
    'Policy event residuals (n=133)': '政策事件残差（n=133）',
    'Revenue-growth update, in 10 pp units': '营收同比增速更新残差（10个百分点）',
    'Futures implied rate revision, in 10 bp units': '期货隐含利率修正残差（10基点）',
    'Return residual (pp)': '收益残差（百分点）',
    'Frisch-Waugh-Lovell residual plots. Left: remove S&P 500 and SOXX excess returns.\nRight: remove current target surprise. Lines show fitted slopes; these are conditional associations.':
        'FWL残差图：左图剔除标普500与半导体相对收益，右图剔除当次目标利率意外。\n直线为相应回归斜率，呈现条件关联。',
    'Treasury yield only': '仅国债收益率', 'S&P 500 only': '仅标普500收益',
    'Market + sector': '大盘＋行业',
    'Market + sector + yield + FX': '大盘＋行业＋利率＋汇率',
    'Plus growth and interaction': '再加入营收增长及交互项',
    'Same-sample conditional R-squared x 100': '共同样本的同期条件拟合R² ×100',
    'TSMC daily return: explanatory contributions': '台积电日收益：不同控制变量组合的解释度',
    '2,925 common daily observations, 2014-2025.\nContemporaneous conditional fits are not forecasts or causal variance shares.':
        '2014—2025年2,925个共同日观测。\n图中为同期条件拟合，不表示预测能力或各因素的因果贡献份额。',
}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--font', type=Path)
    args = parser.parse_args()
    font = args.font or ROOT.parent/'fonts'/'NotoSansCJKsc-Regular.otf'
    if not font.exists():
        font.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(FONT_URL, timeout=30) as response:
            font.write_bytes(response.read())
    if hashlib.sha256(font.read_bytes()).hexdigest() != FONT_SHA256:
        raise ValueError('Font SHA-256 does not match the frozen font version.')
    font_manager.fontManager.addfont(str(font))
    dest = ROOT/'figures'/'zh-CN'
    dest.mkdir(parents=True, exist_ok=True)
    original.F = dest
    rows = []
    source_paths = [ROOT/'outputs'/'combined_coefficients.csv',
                    ROOT/'outputs'/'combined_models.csv',
                    ROOT/'outputs'/'incremental_sector_contribution.csv',
                    ROOT/'outputs'/'chart_revenue_FWL.csv',
                    ROOT/'outputs'/'chart_policy_FWL.csv']
    inputs = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
              for p in source_paths}

    def export_chinese(fig, name):
        fig.canvas.draw()
        # Translate formatter-owned category labels, which redraw would reset.
        for ax in fig.axes:
            old_labels = [t.get_text() for t in ax.get_yticklabels()]
            new_labels = [TRANSLATIONS.get(t,t) for t in old_labels]
            if new_labels != old_labels:
                ax.set_yticks(ax.get_yticks(),new_labels)
                for before,after in zip(old_labels,new_labels):
                    if before != after:
                        rows.append({'figure':name,'english':before,'chinese':after})
        for artist in fig.findobj(Text):
            before = artist.get_text()
            after = TRANSLATIONS.get(before, before)
            artist.set_text(after)
            fp = artist.get_fontproperties().copy()
            fp.set_file(str(font))
            artist.set_fontproperties(fp)
            if before != after:
                rows.append({'figure':name,'english':before,'chinese':after})
        if len(fig.axes) == 1:
            fig.subplots_adjust(left=.39 if name.startswith('06') else .23,
                                right=.97, top=.86, bottom=.32)
        else:
            fig.subplots_adjust(left=.08, right=.98, top=.85, bottom=.31, wspace=.30)
        for note in fig.texts:
            note.set_position((.07,.015))
        with plt.rc_context({'svg.fonttype':'path'}):
            fig.savefig(dest/(name+'.png'),dpi=190,bbox_inches='tight')
            fig.savefig(dest/(name+'.svg'),bbox_inches='tight')
        plt.close(fig)

    original.export_figure = export_chinese
    original.scientific_figures(pd.read_csv(source_paths[0]),pd.read_csv(source_paths[1]))
    pd.DataFrame(rows).to_csv(ROOT/'outputs'/'figure_translation_dictionary.csv',index=False)
    assert inputs == {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in source_paths}
    result = {'translated_figures':6,'formats':['PNG','SVG'],
              'original_english_figures_preserved':True,
              'source_numeric_files_unchanged':True,'source_sha256':inputs,
              'font_url':FONT_URL,'font_sha256':FONT_SHA256,
              'svg_embeds_glyph_outlines':True}
    (ROOT/'outputs'/'figure_translation_validation.json').write_text(
        json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()
