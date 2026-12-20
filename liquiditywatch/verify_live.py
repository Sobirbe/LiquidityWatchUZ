"""Fetch and verify live official exports; no data is uploaded or published."""
import argparse
import os
import time
from pathlib import Path
import json
from urllib.request import Request, build_opener
from urllib.robotparser import RobotFileParser
from liquiditywatch.acquire import acquire, SafeRedirect
from liquiditywatch.daily import SOURCES, page_url, import_export, audit_display
from liquiditywatch.diagnostics import diagnose

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",default="data")
    a=p.parse_args()
    root=Path(a.root)
    contact=os.environ.get("CBU_CONTACT","https://github.com/Sobirbe/LiquidityWatchUZ")
    agent=f"LiquidityWatchUZ ({contact})"
    opener=build_opener(SafeRedirect())
    payloads={}
    for source in SOURCES:
        digest=acquire(source,page_url(source),root,contact)
        payload=(root/"raw"/source/digest).read_bytes()
        payloads[source]=payload
        summary=import_export(root,source,payload)
        time.sleep(3)
        robot=RobotFileParser()
        with opener.open(Request("https://cbu.uz/robots.txt",headers={"User-Agent":agent}),timeout=30) as response:
            robot.parse(response.read(1_000_000).decode("utf-8").splitlines())
        if not robot.can_fetch(agent,page_url(source)):
            raise PermissionError("Source page blocked")
        time.sleep(3)
        with opener.open(Request(page_url(source),headers={"User-Agent":agent}),timeout=60) as response:
            display=response.read(50_000_001)
        if not display or len(display)>50_000_000: raise ValueError("Invalid source response size")
        summary["sample_matches"]=audit_display(root,source,display,payload,13 if source in ("uzonia","aggregate_liquidity") else 12)
        print(json.dumps(summary),flush=True)
        time.sleep(3)
    print(json.dumps(diagnose(payloads)),flush=True)
if __name__=="__main__": main()
