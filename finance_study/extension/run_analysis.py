"""Run dependent analysis stages strictly in order, retaining complete logs."""
from pathlib import Path
import subprocess
import sys
import pandas as pd

R=Path(__file__).resolve().parent

def main():
    logs=R/'outputs'/'run_logs'
    logs.mkdir(exist_ok=True)
    for script in ['analyze_extension.py','compare_markets.py','robustness_checks.py',
                   'revenue_events.py','information_decomposition.py','validate_and_visualize.py']:
        with (logs/(Path(script).stem+'.log')).open('w') as log:
            result=subprocess.run([sys.executable,str(R/script)],stdout=log,stderr=subprocess.STDOUT)
        if result.returncode:
            print((logs/(Path(script).stem+'.log')).read_text(),flush=True)
            raise SystemExit(result.returncode)
        p=pd.read_csv(R/'data'/'extended_daily.csv',usecols=['date'])
        assert len(p)==4024 and p.date.iloc[-1]=='2025-12-31'
        print('Complete:',script,'; daily panel:',len(p),p.date.min(),p.date.max(),flush=True)
    print((R/'outputs'/'validation.json').read_text(),flush=True)

if __name__=='__main__':main()
