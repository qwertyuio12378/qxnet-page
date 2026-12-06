#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QXNET 运营商链路周更
- 每周按 3 周轮转，刷新 GLOBAL_ISP_MAP 中的运营商到各服务端城市的数据
- 使用 Globalping 按 ASN 选择探针，结果写回 net-links.json
- 未拿到探针或异常值不覆盖现有数据
"""
import datetime
import json
import os
import re
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

from netprobe import ANCHOR

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "net-links.json")
INDEX = os.path.join(ROOT, "index.html")
API = "https://api.globalping.io/v1/measurements"

# 页面运营商 -> 公开 ASN
ISP_ASN = {
    "PCCW": 4760, "HKBN": 9269, "HGC": 9304,
    "KT": 4766, "SK Telecom": 9644, "LG U+": 3786,
    "NTT": 4713, "KDDI": 2516, "BIGLOBE": 2518,
    "StarHub": 4657, "M1": 17547, "MyRepublic": 56300,
    "Verizon": 701, "AT&T": 7018,
    "T-Mobile": 21928, "Charter": 20115, "Spectrum": 20115,
    "BT": 2856, "Vodafone": 5378, "Virgin Media": 5089,
    "Sky": 5607, "Plusnet": 6871, "O2": 13285, "EE": 2856,
    "Orange": 3215, "Free": 12322, "Bouygues": 5410, "SFR": 15557,
    "Telstra": 1221, "Superloop": 58511, "Optus": 4804,
    "AIS": 133481, "True": 17552, "TM": 4788,
    "Maxis": 9534, "Etisalat": 5384, "Vodafone DE": 3209,
}


def load_isp_map():
    text = open(INDEX, encoding="utf-8").read()
    block = re.search(r"var GLOBAL_ISP_MAP\s*=\s*\{(.*?)\n\s*\};", text, re.S)
    if not block:
        raise RuntimeError("GLOBAL_ISP_MAP not found")
    out = {}
    for line in block.group(1).splitlines():
        m = re.match(r"\s*'([^']+)':\s*\[(.*?)\]", line)
        if m:
            out[m.group(1)] = re.findall(r"'([^']+)'", m.group(2))
    return out


def shard_rows(week_no=None):
    isp_map = load_isp_map()
    servers = list(ANCHOR)
    rows = []
    for client, isps in isp_map.items():
        for server in servers:
            if server == client:
                continue
            for isp in isps:
                rows.append((client, server, isp))
    rows.sort()
    week = week_no if week_no is not None else datetime.date.today().isocalendar()[1]
    return [r for i, r in enumerate(rows) if i % 4 == week % 4]


_rate_lock = threading.Lock()
_last_post = [0.0]

def post(body):
    req = urllib.request.Request(
        API,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "qxnet-weekly/1.0"},
        method="POST",
    )
    for attempt in range(4):
        with _rate_lock:
            gap = 6.0 - (time.time() - _last_post[0])
            if gap > 0:
                time.sleep(gap)
            _last_post[0] = time.time()
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r).get("id")
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(12 + attempt * 8)
                continue
            return None
        except Exception:
            time.sleep(3 + attempt * 2)
    return None


def wait(mid, timeout=35):
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(2)
        try:
            with urllib.request.urlopen(f"{API}/{mid}", timeout=20) as r:
                d = json.load(r)
        except Exception:
            continue
        if d.get("status") == "finished":
            return d
        if d.get("status") == "failed":
            return None
    return None


def measure(row):
    client, server, isp = row
    asn = ISP_ASN.get(isp)
    if not asn:
        return row, None, "no_asn"
    target = (ANCHOR.get(server) or [None])[0]
    if not target:
        return row, None, "no_target"
    mid = post({
        "type": "ping",
        "target": target,
        "locations": [{"asn": asn}],
        "limit": 3,
        "measurementOptions": {"packets": 3},
    })
    if not mid:
        return row, None, "no_probe_or_rate"
    d = wait(mid)
    if not d:
        return row, None, "timeout"
    vals, losses, jitters = [], [], []
    for res in d.get("results", []):
        st = (res.get("result") or {}).get("stats") or {}
        if st.get("avg") is None or st.get("loss", 100) >= 100:
            continue
        vals.append(float(st["avg"]))
        losses.append(float(st.get("loss", 0)))
        ts = [x.get("rtt") for x in (res.get("result") or {}).get("timings", [])
              if isinstance(x.get("rtt"), (int, float))]
        if len(ts) > 1:
            jitters.append(max(ts) - min(ts))
    if not vals:
        return row, None, "all_loss"
    return row, [
        round(statistics.median(vals), 1),
        round(statistics.median(losses), 1),
        round(statistics.median(jitters), 2) if jitters else 0.0,
        len(vals),
        1,
    ], None


def main():
    dry = "--dry-run" in sys.argv
    rows = shard_rows()
    print(f"week_shard={len(rows)} rows", flush=True)
    if dry:
        for r in rows[:8]:
            print(r)
        return
    doc = json.load(open(DATA, encoding="utf-8"))
    links = doc.setdefault("links", {})
    ok = miss = 0
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = [ex.submit(measure, r) for r in rows]
        for f in as_completed(futs):
            row, val, err = f.result()
            client, server, isp = row
            key = f"{client}|{server}|{isp}"
            if not val:
                miss += 1
                print(f"MISS {key} {err}", flush=True)
                continue
            base = links.get(f"{client}|{server}")
            if base and (val[0] < base[0] * 0.35 or val[0] > base[0] * 2.8):
                miss += 1
                print(f"SKIP {key} {val[0]} vs base {base[0]}", flush=True)
                continue
            links[key] = val
            ok += 1
            print(f"OK {key} {val}", flush=True)
    doc["updated"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(DATA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    print(f"done ok={ok} miss={miss} total={len(links)}", flush=True)


if __name__ == "__main__":
    main()
