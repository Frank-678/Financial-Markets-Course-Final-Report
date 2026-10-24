from __future__ import annotations
import concurrent.futures as cf
import json, calendar
from pathlib import Path
import sys
import pandas as pd
from lxml import html
from acquire import fetch, MANIFEST, ROOT

SOURCES = [
('auction_rules','TreasuryDirect','FAQs about Additional Auction Related Subjects','https://www.treasurydirect.gov/help-center/faqs/additional-auction-related-faqs/'),
('auction_faq','TreasuryDirect','FAQs about Auctions','https://www.treasurydirect.gov/help-center/faqs/auction-faqs/'),
('auction_how','TreasuryDirect','How Auctions Work','https://www.treasurydirect.gov/auctions/how-auctions-work/'),
('treasury_pricing','TreasuryDirect','Understanding Pricing and Interest Rates','https://www.treasurydirect.gov/marketable-securities/understanding-pricing/'),
('uniform1998','Malvey P F, Archibald C M','Uniform-Price Auctions Update of the Treasury Experience','https://home.treasury.gov/system/files/276/update-of-the-treasury-experience-october-1998.pdf'),
('uniform1995','U.S. Treasury','Uniform-Price Auctions Evaluation of the Treasury Experience','https://home.treasury.gov/system/files/276/uniform-price-auctions-evaluation-october-1995.pdf'),
('auction_strategy','Hortacsu A, Kastl J, Zhang A','Bid Shading and Bidder Surplus in the US Treasury Auction System','https://www.aeaweb.org/articles?id=10.1257/aer.20160675'),
('policy_implementation','Federal Reserve Bank of New York','Monetary Policy Implementation','https://www.newyorkfed.org/markets/domestic-market-operations/monetary-policy-implementation'),
('iorb','Board of Governors of the Federal Reserve System','Interest on Reserve Balances Frequently Asked Questions','https://www.federalreserve.gov/monetarypolicy/iorb-faqs.htm'),
('onrrp','Board of Governors of the Federal Reserve System','Overnight Reverse Repurchase Agreement Operations','https://www.federalreserve.gov/monetarypolicy/overnight-reverse-repurchase-agreements.htm'),
('effr','Federal Reserve Bank of New York','Effective Federal Funds Rate','https://www.newyorkfed.org/markets/reference-rates/effr'),
('sofr','Federal Reserve Bank of New York','Secured Overnight Financing Rate','https://www.newyorkfed.org/markets/reference-rates/sofr'),
('fed_treasuries','Federal Reserve Bank of New York','Treasury Securities','https://www.newyorkfed.org/markets/domestic-market-operations/monetary-policy-implementation/treasury-securities'),
('fomc_calendar','Board of Governors of the Federal Reserve System','FOMC Calendars','https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm'),
('policy_surprises','Federal Reserve Bank of San Francisco','Monetary Policy Surprises','https://www.frbsf.org/research-and-insights/data-and-indicators/monetary-policy-surprises/'),
('bauer_swanson','Bauer M D, Swanson E T','A Reassessment of Monetary Policy Surprises and High-Frequency Identification','https://www.michaeldbauer.com/files/mps.pdf'),
('gss','Gurkaynak R S, Sack B, Swanson E','Do Actions Speak Louder Than Words The Response of Asset Prices to Monetary Policy Actions and Statements','https://www.federalreserve.gov/pubs/feds/2004/200466/200466pap.pdf'),
('bernanke_kuttner','Bernanke B S, Kuttner K N','What Explains the Stock Market Reaction to Federal Reserve Policy','https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr174.pdf'),
('auction_pressure','Fleming M J, Liu W, Nguyen G','Intraday Price Pressure and Order Flow Around U.S. Treasury Auctions','https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr1188.pdf'),
('phillot','Phillot M','US Treasury Auctions A High-Frequency Identification of Supply Shocks','https://www.aeaweb.org/articles?id=10.1257/mac.20210243'),
('long_rates_equity','Kiley M T','The Response of Equity Prices to Movements in Long-Term Interest Rates Associated with Monetary Policy Statements','https://www.federalreserve.gov/pubs/feds/2013/201315/index.html'),
('fedfutures','CME Group','30 Day Federal Funds Futures Overview','https://www.cmegroup.com/markets/interest-rates/stirs/30-day-federal-fund.html'),
('fedfutures_rules','CME Group','CBOT Rulebook Chapter 22 30-Day Federal Funds Futures','https://www.cmegroup.com/rulebook/CBOT/III/22.pdf'),
('treasury_futures','CME Group','Understanding Treasury Futures','https://www.cmegroup.com/education/files/understanding-treasury-futures.pdf'),
('treasury_basis','CME Group','The Basics of Treasuries Basis','https://www.cmegroup.com/education/courses/introduction-to-treasuries/the-basics-of-treasuries-basis'),
('tsmc_faq','TSMC','Frequently Asked Questions','https://investor.tsmc.com/english/faq'),
('tsmc2024','TSMC','2024 Annual Report Form 20-F','https://investor.tsmc.com/sites/ir/sec-filings/2024%2020-F.pdf'),
('tsmc2025','TSMC','2025 Annual Report','https://investor.tsmc.com/sites/ir/annual-report/2025/2025%20Annual%20Report.E.pdf'),
('tsmc2023','TSMC','2023 Annual Report','https://investor.tsmc.com/static/annualReports/2023/english/index.html'),
('adr_sec','U.S. Securities and Exchange Commission','Investor Bulletin American Depositary Receipts','https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins-88'),
('newey_west','Newey W K, West K D','A Simple Positive Semi-Definite Heteroskedasticity and Autocorrelation Consistent Covariance Matrix','https://www.nber.org/papers/t0055'),
('holm','Holm S','A Simple Sequentially Rejective Multiple Test Procedure','https://www.jstor.org/stable/4615733'),
('mackinlay','MacKinlay A C','Event Studies in Economics and Finance','https://www.jstor.org/stable/2729691'),
('gao2026','U.S. Government Accountability Office','Federal Debt Management Treasury Is Meeting Borrowing Needs but the Deteriorating Fiscal Outlook Poses Risks','https://files.gao.gov/reports/GAO-26-107529/index.html'),
('contingency2019','U.S. Treasury','Live Small-Value Contingency Auction Operation 9-Year 11-Month Note','https://www.treasurydirect.gov/instit/annceresult/press/preanre/2019/BPD_SPL_20190620_4.pdf'),
]

def main():
    successes=[]
    def one(row):
        key,author,title,url=row
        try:
            b=fetch('ref_'+key,url,'.pdf' if '.pdf' in url else '.html')
            return {'key':key,'author':author,'title':title,'url':url,'bytes':len(b),'downloaded':True}
        except Exception as exc:
            return {'key':key,'author':author,'title':title,'url':url,'downloaded':False,'error':repr(exc)}
    with cf.ThreadPoolExecutor(max_workers=5) as ex:
        for v in ex.map(one,SOURCES):
            successes.append(v);print('reference',v['key'],v['downloaded'],flush=True)
    (ROOT/'references/catalog.json').write_text(json.dumps(successes,ensure_ascii=False,indent=2))
    cal=html.fromstring((ROOT/'raw/tsmc_calendar.html').read_bytes())
    rows=[]
    for item in cal.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," item ")][@data-year]'):
        d=item.xpath('.//time/@datetime')
        text=item.xpath('.//*[contains(@class,"field-event-title")]//text()')
        if d:rows.append({'date':d[0][:10],'title':' '.join(x.strip() for x in text if x.strip()),'source':'TSMC Financial Calendar'})
    pd.DataFrame(rows).drop_duplicates().to_csv(ROOT/'data/tsmc_event_calendar.csv',index=False)
    mrows=[]
    for yr in range(2013,2026):
        url=f'https://investor.tsmc.com/english/monthly-revenue/{yr}'
        b=fetch(f'tsmc_revenue_{yr}',url,'.html')
        tree=html.fromstring(b)
        for tr in tree.xpath('//table//tr'):
            cells=[' '.join(' '.join(c.itertext()).split()) for c in tr.xpath('./td')]
            if len(cells)>1:
                month=cells[0]
                try:
                    mo={name[:3].lower():i for i,name in enumerate(calendar.month_name) if name}[month[:3].lower()]
                    rev=float(cells[1].replace(',','').replace('*',''))
                    mrows.append({'date':f'{yr}-{mo:02d}-01','revenue_ntd_million':rev,'source':url})
                except Exception:pass
        print('revenue',yr,len(mrows),flush=True)
    pd.DataFrame(mrows).drop_duplicates('date').sort_values('date').to_csv(ROOT/'data/tsmc_monthly_revenue.csv',index=False)
    (ROOT/'raw/references_manifest.json').write_text(json.dumps(MANIFEST,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
