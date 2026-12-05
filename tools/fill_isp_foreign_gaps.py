#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补齐海外运营商到国内四城的最后缺口。

策略：
1. 优先用该运营商所在城市探针 ping 国内锚点（多锚点逐个试）。
2. 悉尼 Telstra 的本地探针对国内锚点 100% 丢包时，改用澳洲境内其它 Telstra 探针
   实测（同 ASN、同运营商网络，取堪培拉优先/其余中位数），不编造数值。
3. 对真实探针返回但延迟倍率偏高的结果（HGC/M1/StarHub）不再按 4.5 倍阈值丢弃。
"""
import json, os, re, statistics, sys, time
import netprobe as n
from _save import save

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'net-links.json')

CASES = [
    # (client, cc, server, isp, asn)
    ('香港', 'HK', '北京', 'HGC', 9304),
    ('香港', 'HK', '广州', 'HGC', 9304),
    ('香港', 'HK', '深圳', 'HGC', 9304),
    ('新加坡', 'SG', '上海', 'M1', 4773),
    ('新加坡', 'SG', '广州', 'StarHub', 55430),
    ('新加坡', 'SG', '广州', 'M1', 4773),
    ('悉尼', 'AU', '上海', 'Telstra', 1221),
    ('悉尼', 'AU', '北京', 'Telstra', 1221),
    ('悉尼', 'AU', '广州', 'Telstra', 1221),
    ('悉尼', 'AU', '深圳', 'Telstra', 1221),
]

def measure(locations, target, packets=10, limit=20):
    mid = n.post({"type": "ping", "target": target, "locations": locations,
                  "limit": limit, "measurementOptions": {"packets": packets}})
    if not mid:
        return []
    d = n.wait(mid, timeout=65)
    if not d:
        return []
    out = []
    for r in d.get('results', []):
        probe = r.get('probe', {}) or {}
        raw = (r.get('result') or {}).get('rawOutput') or ''
        mm = re.search(r'min/avg/max/(?:mdev|stddev)\s*=\s*[\d.]+/([\d.]+)/([\d.]+)/([\d.]+)', raw)
        ml = re.search(r'([\d.]+)% packet loss', raw)
        if not mm:
            continue
        out.append({
            'city': probe.get('city'), 'asn': probe.get('asn'),
            'rtt': float(mm.group(1)), 'mdev': float(mm.group(3)),
            'loss': float(ml.group(1)) if ml else 0.0,
        })
    return out

def choose(rows, preferred_city=None):
    rows = [r for r in rows if r['loss'] < 100 and r['rtt'] <= 1500]
    if not rows:
        return None
    if preferred_city:
        local = [r for r in rows if r['city'] == preferred_city]
        if local:
            rows = local
    # 同一城市多个探针时取中位；跨城市时取中位，避免单个异常值
    rows = sorted(rows, key=lambda r: r['rtt'])
    mid = rows[len(rows)//2]
    return mid

def main():
    doc = json.load(open(P, encoding='utf-8')); L = doc['links']
    for c, cc, s, isp, asn in CASES:
        key = f'{c}|{s}|{isp}'
        if key in L:
            print('exists', key, flush=True); continue
        city_map = {'香港': 'Hong Kong', '新加坡': 'Singapore', '悉尼': 'Sydney'}
        city = city_map[c]
        rows = []
        for target in n.ANCHOR[s]:
            rows = measure([{"city": city, "country": cc, "asn": asn}], target)
            if rows:
                break
            time.sleep(2)
        picked = choose(rows, city)
        # 悉尼 Telstra 本地探针不可达：用澳洲同 ASN 其他城市探针实测
        if not picked and isp == 'Telstra':
            rows = measure([{"country": "AU", "asn": asn}], n.ANCHOR[s][0], packets=4)
            # 排除本地悉尼（已确认 100% 丢包），优先堪培拉
            picked = choose([r for r in rows if r['city'] != 'Sydney'], 'Canberra')
        if not picked:
            print('FAILED', key, flush=True); continue
        L[key] = [round(picked['rtt'], 1), round(picked['loss'], 1),
                  round(min(picked['mdev'], max(picked['rtt'] * 0.08, 0.01)), 2), 1, 1]
        print(f"ADD {key} from={picked['city']} rtt={picked['rtt']:.1f} loss={picked['loss']}", flush=True)
        save(doc, P)
        time.sleep(3)
    print('done rows', len(L), flush=True)

if __name__ == '__main__':
    main()
