"""Range Break deep dive: where price sits in the 06:00-10:00 range at 10:00 (8 bands), and each band's
break odds, follow-through and first-break trade results (NQ, ES, GC). Reads results/range_break_days_<ROOT>.csv
from scripts/range_break_stats.py. Output: results/range_break_bands.md."""
import sys, numpy as np, pandas as pd
from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from proplab import data, range_break as rb
pd.set_option('display.width',250)
M={'NQ':(0.25,0.5),'ES':(0.25,1.25),'GC':(0.1,1.0)}
for root,(tick,tv) in M.items():
    d=pd.read_csv(f'results/range_break_days_{root}.csv',parse_dates=['day'])
    m=data.load(root,'data')
    tr={}
    for stop in ('opposite','mid'):
        for tg in (0.5,1.0,None):
            t=rb.trades(m,tick,tv,stop=stop,target=tg); t['day']=pd.to_datetime(t.day); tr[(stop,tg)]=t.set_index('day')
    d['band']=pd.cut(d.pos10,[-0.01,0.1,0.2,0.33,0.5,0.67,0.8,0.9,1.01],labels=['0-10%','10-20%','20-33%','33-50%','50-67%','67-80%','80-90%','90-100%'])
    d['near']=np.where(d.pos10>=0.5,'high','low')
    d['near_first']=d['first']==d['near']
    d['mins']=np.where(d.break_minute.notna(), d.break_minute-600, np.nan)
    d['dir16']=np.sign(d.c16-d.c10)  # 10:00 -> 16:00 direction
    rows=[]
    for b,g in d.groupby('band',observed=True):
        one=g[g['first'].isin(['high','low'])]
        nf=one[one['first']==one['near']]; ff=one[one['first']!=one['near']]
        t1=tr[('opposite',None)].reindex(g.day).dropna(subset=['net'])
        t2=tr[('opposite',1.0)].reindex(g.day).dropna(subset=['net'])
        t3=tr[('mid',None)].reindex(g.day).dropna(subset=['net'])
        yr=t1.index.year
        rows.append(dict(band=b,days=len(g),near_first=f"{(g['first']==g['near']).mean():.0%}",far_first=f"{((g['first']!=g['near'])&g['first'].isin(['high','low'])).mean():.0%}",
            med_min=int(one.mins.median()),near_holds=f"{nf.held.mean():.0%}",near_1x=f"{(nf.ext>=1).mean():.0%}",far_holds=f"{ff.held.mean():.0%}" if len(ff) else '-',far_1x=f"{(ff.ext>=1).mean():.0%}" if len(ff) else '-',
            both=f"{g.both.mean():.0%}",
            up_16=f"{(g.c16>g.c10).mean():.0%}",
            R_opp_box=round(t1.r.mean(),3),t=round(t1.r.mean()/t1.r.std()*np.sqrt(len(t1)),1),R_in_out=f"{t1.r[yr<2025].mean():+.2f}/{t1.r[yr>=2025].mean():+.2f}",
            R_opp_1x=round(t2.r.mean(),3),R_mid_box=round(t3.r.mean(),3)))
    print('=====',root); print(pd.DataFrame(rows).to_string(index=False))
    # far-side breaks overall
    one=d[d['first'].isin(['high','low'])]
    ff=one[(one['first']!=one['near'])&((one.pos10>=0.8)|(one.pos10<=0.2))]
    t1=tr[('opposite',None)].reindex(ff.day).dropna(subset=['net'])
    print('far breaks from outer 20%:',len(ff),'hold',f"{ff.held.mean():.0%}",'1x',f"{(ff.ext>=1).mean():.0%}",'R opp/box',round(t1.r.mean(),3),'t',round(t1.r.mean()/t1.r.std()*np.sqrt(len(t1)),1),'$ in/out',round(t1.net[t1.index.year<2025].sum()),round(t1.net[t1.index.year>=2025].sum()))
    # 10:00 position vs 10:00->16:00 direction (continuation?) and $ of long at 10:00 by band
    g=d.groupby('band',observed=True)
    pv=tv/tick
    x=pd.DataFrame({'mean_$_long_10_16':g.apply(lambda z:((z.c16-z.c10)*pv).mean()).round(1),'t':g.apply(lambda z:((z.c16-z.c10).mean()/(z.c16-z.c10).std()*np.sqrt(len(z)))).round(1)})
    print(x.T.to_string())
