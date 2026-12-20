"""Render a private, offline dashboard from the local database (no data publishing)."""
import argparse
from collections import defaultdict
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
from datetime import date,timedelta
from liquiditywatch.concentration import load_concentration

def load_data(db_path):
    db_path=Path(db_path).resolve()
    if not db_path.is_file(): raise FileNotFoundError(db_path)
    series=defaultdict(dict)
    sources={}
    with sqlite3.connect(db_path.as_uri()+"?mode=ro",uri=True) as db:
        rows=db.execute("""SELECT o.source_id,o.series,o.period,o.value,s.url
        FROM observation o JOIN source s ON s.id=o.source_id
        WHERE o.raw_id=(SELECT max(r.id) FROM raw_file r WHERE r.source_id=o.source_id)
        ORDER BY o.period""")
        for source,name,period,value,url in rows:
            series[(source,name)][period]=None if value=="published_empty" else Decimal(value)
            sources[source]=url
        result={}
        for (source,name),points in series.items():
            if source.startswith("bulletin_interbank_"): continue
            key=source+"/"+name
            result[key]={"source":sources[source],"points":[[d,float(v) if v is not None else None] for d,v in points.items()]}
        historical=defaultdict(lambda:defaultdict(set))
        for (source,name),points in series.items():
            if source.startswith("bulletin_interbank_"):
                for d,v in points.items(): historical[name][d].add(v)
        for name,points in historical.items():
            conflicts=[d for d,vs in points.items() if len(vs)!=1]
            result["historical/"+name]={"source":"https://cbu.uz/en/statistics/","conflicts":sorted(conflicts),
                "points":[[d,float(next(iter(vs))) if len(vs)==1 and None not in vs else None] for d,vs in sorted(points.items())]}
        policy=[]
        disputed=[]
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='policy_interval'").fetchone():
            latest=db.execute("SELECT source_id,max(end_date) FROM policy_interval GROUP BY source_id ORDER BY max(end_date) DESC,source_id DESC LIMIT 1").fetchone()[0]
            policy=[[a,b,float(Decimal(v))] for a,b,v in db.execute("SELECT start_date,end_date,rate_percent FROM policy_interval WHERE source_id=? AND raw_id=(SELECT max(raw_id) FROM policy_interval WHERE source_id=?) ORDER BY start_date",(latest,latest))]
            policy_source=db.execute("SELECT url FROM source WHERE id=?",(latest,)).fetchone()[0]
            if latest=="policy_rate_workbook" and db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='policy_conflict'").fetchone():
                disputed=db.execute("SELECT start_date,end_date,bulletin_rate,workbook_rate FROM policy_conflict WHERE raw_id=(SELECT max(raw_id) FROM policy_interval WHERE source_id=?) ORDER BY start_date",(latest,)).fetchall()
                for a,b,_,_ in disputed:
                    clean=[]
                    for start,end,v in policy:
                        if end<a or start>b: clean.append([start,end,v]);continue
                        if start<a: clean.append([start,str(date.fromisoformat(a)-timedelta(days=1)),v])
                        if end>b: clean.append([str(date.fromisoformat(b)+timedelta(days=1)),end,v])
                    policy=clean
        else: policy_source=None
    return {"series":result,"policy":{"intervals":policy,"source":policy_source,"disputed":disputed},"concentration":load_concentration()}

def render(db_path,output,template=None):
    render_data(load_data(db_path),output,template)

def render_data(data,output,template=None):
    template=Path(template) if template else Path(__file__).resolve().parent.parent/"dashboard"/"index.html"
    payload=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("<","\\u003c")
    html=template.read_text()
    token="/*__LIQUIDITY_DATA__*/null"
    if html.count(token)!=1: raise ValueError("Template payload marker missing or repeated")
    output=Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(html.replace(token,payload))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    render(a.db,a.output)
