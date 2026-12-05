#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补海外城市各运营商到国内城市的实测链路（Globalping ASN 探针）。"""
import json, os, re, statistics, sys, time
import netprobe as n
from _save import save

# 海外客户端城市 -> [(运营商, ASN)]
CLIENTS = {
    '香港': [('PCCW', 4760), ('HKBN', 9269), ('HGC', 9304)],
    '首尔': [('KT', 4766), ('SK Telecom', 9644), ('LG U+', 17853)],
    '东京': [('NTT', 4713), ('KDDI', 2516), ('BIGLOBE', 2518)],
    '新加坡': [('StarHub', 55430), ('M1', 4773), ('MyRepublic', 56300)],
    '纽约': [('Verizon', 701)],
    '洛杉矶': [('T-Mobile', 21928), ('Charter', 20001)],
    '伦敦': [('BT', 2856), ('Vodafone', 5378), ('Virgin Media', 5089)],
    '巴黎': [('Orange', 3215), ('Free', 12322), ('Bouygues', 5410)],
    '悉尼': [('Telstra', 1221), ('Superloop', 38195)],
}
CITY_EN = {'香港': ('Hong Kong', 'HK'), '首尔': ('Seoul', 'KR'), '东京': ('Tokyo', 'JP'),
           '新加坡': ('Singapore', 'SG'), '纽约': ('New York', 'US'), '洛杉矶': ('Los Angeles', 'US'),
           '伦敦': ('London', 'GB'), '巴黎': ('Paris', 'FR'), '悉尼': ('Sydney', 'AU')}
SERVERS = ['上海', '北京', '广州', '深圳']

def measure(target, locs, limit=10):
    mid = n.post({"type": "ping", "target": target, "locations": locs, "limit": limit,
                  "measurementOptions": {"packets": 4}})
    if not mid:
        return []
    d = n.wait(mid, timeout=55)
    if not d:
        return []
    out = []
    for r in d.get('results', []):
        probe = r.get('probe', {}) or {}
        raw = (r.get('result') or {}).get('rawOutput') or ''
        mm = re.search(r'min/avg/max/(?:mdev|stddev)\s*=\s*[\d.]+/([\d.]+)/([\d.]+)/([\d.]+)', raw)
        ml = re.search(r'([\d.]+)% packet loss', raw)
        if not mm or not probe.get('asn'):
            continue
        out.append((probe['asn'], float(mm.group(1)), float(mm.group(3)), float(ml.group(1)) if ml else 0.0))
    return out

def main():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'net-links.json')
    doc = json.load(open(p, encoding='utf-8')); L = doc['links']
    for c, isps in CLIENTS.items():
        city, cc = CITY_EN[c]
        for s in SERVERS:
            base = L.get(f'{c}|{s}')
            if not base:
                print('skip no base', c, s, flush=True); continue
            if all(f'{c}|{s}|{isp}' in L for isp, _ in isps):
                continue
            # 先整城一次，再对缺失 ASN 单独重试
            pending = list(isps)
            for attempt in range(2):
                if not pending:
                    break
                locs = [{"city": city, "country": cc, "asn": asn} for _, asn in pending]
                got = measure(n.ANCHOR[s][0], locs, limit=max(10, len(locs) * 3))
                by = {}
                for asn, rtt, mdev, loss in got:
                    by.setdefault(asn, []).append((rtt, mdev, loss))
                still = []
                for isp, asn in pending:
                    vals = by.get(asn) or []
                    if not vals:
                        still.append((isp, asn)); continue
                    rtt = statistics.median(v[0] for v in vals)
                    mdev = statistics.median(v[1] for v in vals)
                    loss = min(v[2] for v in vals)
                    ratio = rtt / base[0] if base[0] else 99
                    ok = 0.35 <= ratio <= 4.5 and rtt <= 1200
                    key = f'{c}|{s}|{isp}'
                    print(f'{key} asn={asn} rtt={rtt:.1f} ratio={ratio:.2f} {"ok" if ok else "drop"}', flush=True)
                    if ok and key not in L:
                        L[key] = [round(rtt, 1), round(loss, 1), round(min(mdev, max(rtt * 0.08, 0.01)), 2), len(vals), 1]
                pending = still
                save(doc, p)
                time.sleep(3)
            if pending:
                print('unfilled', c, s, pending, flush=True)
    print('done rows', len(L))

if __name__ == '__main__':
    main()
