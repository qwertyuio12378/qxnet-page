#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补齐海外运营商到国内新增 5 个服务端城市（成都/杭州/武汉/西安/重庆）。

每个服务端城市发一次多城市、多 ASN 的 Globalping ping，并行等待；
结果按 ASN 归回海外客户端城市。个别 ASN 无探针/异常时不编造，页面按城市基准回落。
"""
import json, os, re, statistics, time
import concurrent.futures
import netprobe as n
from _save import save

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'net-links.json')

# 客户端城市 -> (ISP, ASN, Globalping city, country)
CLIENTS = {
    '香港': [('PCCW', 4760, 'Hong Kong', 'HK'), ('HKBN', 9269, 'Hong Kong', 'HK'), ('HGC', 9304, 'Hong Kong', 'HK')],
    '首尔': [('KT', 4766, 'Seoul', 'KR'), ('SK Telecom', 9644, 'Seoul', 'KR'), ('LG U+', 17853, 'Seoul', 'KR')],
    '东京': [('NTT', 4713, 'Tokyo', 'JP'), ('KDDI', 2516, 'Tokyo', 'JP'), ('BIGLOBE', 2518, 'Tokyo', 'JP')],
    '新加坡': [('StarHub', 55430, 'Singapore', 'SG'), ('M1', 4773, 'Singapore', 'SG'), ('MyRepublic', 56300, 'Singapore', 'SG')],
    '纽约': [('Verizon', 701, 'New York', 'US')],
    '洛杉矶': [('T-Mobile', 21928, 'Los Angeles', 'US'), ('Charter', 20001, 'Los Angeles', 'US')],
    '伦敦': [('BT', 2856, 'London', 'GB'), ('Vodafone', 5378, 'London', 'GB'), ('Virgin Media', 5089, 'London', 'GB')],
    '巴黎': [('Orange', 3215, 'Paris', 'FR'), ('Free', 12322, 'Paris', 'FR'), ('Bouygues', 5410, 'Paris', 'FR')],
    '悉尼': [('Telstra', 1221, 'Sydney', 'AU'), ('Superloop', 38195, 'Sydney', 'AU')],
}
ASN_INFO = {}
for c, isps in CLIENTS.items():
    for isp, asn, city, cc in isps:
        ASN_INFO[asn] = (c, isp)
SERVERS = ['成都', '杭州', '武汉', '西安', '重庆']

def parse(d):
    out = []
    for r in (d or {}).get('results', []):
        probe = r.get('probe', {}) or {}
        raw = (r.get('result') or {}).get('rawOutput') or ''
        mm = re.search(r'min/avg/max/(?:mdev|stddev)\s*=\s*[\d.]+/([\d.]+)/([\d.]+)/([\d.]+)', raw)
        ml = re.search(r'([\d.]+)% packet loss', raw)
        if mm and probe.get('asn'):
            out.append((int(probe['asn']), float(mm.group(1)), float(mm.group(3)),
                        float(ml.group(1)) if ml else 0.0))
    return out

def wait_one(mid, timeout=70):
    return n.wait(mid, timeout=timeout)

def main():
    doc = json.load(open(P, encoding='utf-8')); L = doc['links']
    tasks = []
    for s in SERVERS:
        locs = [{"city": city, "country": cc, "asn": asn}
                for isps in CLIENTS.values() for _, asn, city, cc in isps]
        mid = n.post({"type": "ping", "target": n.ANCHOR[s][0], "locations": locs,
                      "limit": 50, "measurementOptions": {"packets": 4}})
        if not mid:
            print('post failed', s, flush=True); continue
        tasks.append((s, mid))
        print('submitted', s, len(locs), flush=True)

    print('tasks', len(tasks), 'waiting...', flush=True)
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(wait_one, mid): s for s, mid in tasks}
        for fu in concurrent.futures.as_completed(futs):
            results[futs[fu]] = fu.result()

    added = 0
    for s in SERVERS:
        by = {}
        for asn, rtt, mdev, loss in parse(results.get(s)):
            by.setdefault(asn, []).append((rtt, mdev, loss))
        for asn, (c, isp) in ASN_INFO.items():
            base = L.get(f'{c}|{s}')
            key = f'{c}|{s}|{isp}'
            if not base or key in L:
                continue
            vals = by.get(asn) or []
            if not vals:
                print('no probe', c, s, isp, flush=True); continue
            rtt = statistics.median(v[0] for v in vals)
            mdev = statistics.median(v[1] for v in vals)
            loss = min(v[2] for v in vals)
            ratio = rtt / base[0] if base[0] else 99
            ok = 0.3 <= ratio <= 5.5 and rtt <= 1500
            print(f'{key} asn={asn} rtt={rtt:.1f} ratio={ratio:.2f} {"ok" if ok else "drop"}', flush=True)
            if ok:
                L[key] = [round(rtt, 1), round(loss, 1), round(min(mdev, max(rtt * 0.08, 0.01)), 2), len(vals), 1]
                added += 1
    save(doc, P)
    print('added', added, 'rows', len(L), flush=True)

if __name__ == '__main__':
    main()
