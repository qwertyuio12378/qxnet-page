#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按运营商（ASN）实测链路：同一城市选不同运营商探针 ping 服务器锚点"""
import json, os, re, sys, time, urllib.request
import netprobe as n
from _save import save

# 客户端城市 -> [(运营商, ASN)]
CLIENTS = {
 '北京': [('中国电信', 4811), ('中国联通', 4808), ('中国移动', 56041)],
 '上海': [('中国电信', 4812), ('中国联通', 4837), ('中国联通', 17621), ('中国电信', 23724)],
 '广州': [('中国移动', 56040), ('中国电信', 4134)],
 '长沙': [('中国联通', 4837), ('中国移动', 56047)],
 '成都': [('中国移动', 9808)],
 '重庆': [('中国电信', 4134)],
 '武汉': [('中国联通', 4837), ('中国移动', 9808)],
 '郑州': [('中国移动', 24445)],
 '南宁': [('中国移动', 9808)],
}
CITY_EN = {'北京': 'Beijing', '上海': 'Shanghai', '广州': 'Guangzhou', '长沙': 'Changsha',
           '成都': 'Chengdu', '重庆': 'Chongqing', '武汉': 'Wuhan', '郑州': 'Zhengzhou', '南宁': 'Nanning'}
SERVERS = ['上海','北京','广州','深圳','成都','杭州','武汉','西安','重庆','香港',
           '首尔','东京','新加坡','纽约','洛杉矶','伦敦','巴黎','悉尼']
ASN_ISP = {}
for city, lst in CLIENTS.items():
    for isp, asn in lst:
        ASN_ISP[asn] = isp

def measure_locs(target, locs, limit=6, packets=4):
    body = {"type": "ping", "target": target, "locations": locs, "limit": limit,
            "measurementOptions": {"packets": packets}}
    req = urllib.request.Request(n.API, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    for i in range(5):
        try:
            mid = json.load(urllib.request.urlopen(req))['id']; break
        except Exception as e:
            print('  post retry', e, flush=True); time.sleep(6)
    else:
        return None
    for _ in range(40):
        time.sleep(2)
        try:
            d = json.load(urllib.request.urlopen(f"{n.API}/{mid}"))
        except Exception as e:
            print('  poll retry', e, flush=True); time.sleep(8); continue
        if d.get('status') == 'finished':
            out = []
            for r in d.get('results', []):
                asn = r.get('probe', {}).get('asn')
                raw = r.get('result', {}).get('rawOutput', '')
                mm = re.search(r'min/avg/max/(?:mdev|stddev)\s*=\s*[\d.]+/([\d.]+)/([\d.]+)/([\d.]+)', raw)
                if mm:
                    out.append((asn, float(mm.group(1)), float(mm.group(3))))
            return out
    return None

def main():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'net-links.json')
    doc = json.load(open(p, encoding='utf-8')); L = doc['links']
    missing_only = '--missing' in sys.argv
    only = None
    for a in sys.argv:
        if a.startswith('--cities='):
            only = a.split('=', 1)[1].split(',')
    for c, isps in CLIENTS.items():
        if only and c not in only:
            continue
        if missing_only:
            isps = [(i, a) for i, a in isps if any(f'{c}|{s}|{i}' not in L for s in SERVERS if s != c)]
            if not isps:
                continue
        locs = [{"city": CITY_EN[c], "country": "CN", "asn": asn} for _, asn in isps]
        for s in SERVERS:
            if c == s:
                continue
            e = n.expected(c, s)
            got = measure_locs(n.ANCHOR[s][0], locs)
            if not got:
                print('fail', c, s, flush=True); time.sleep(3); continue
            base = L.get(f'{c}|{s}')
            base_rtt = base[0] if base else e
            for asn, rtt, mdev in got:
                isp = ASN_ISP.get(asn)
                if not isp or (missing_only and f'{c}|{s}|{isp}' in L):
                    continue
                r = rtt / base_rtt
                foreign = (c in n.FOREIGN) or (s in n.FOREIGN)
                ok = (0.55 <= r <= 3.0) if foreign else (0.7 <= r <= 2.6)
                print(f'{c}|{s}|{isp} asn={asn} rtt={rtt:.1f} ratio={r:.2f} {"ok" if ok else "drop"}', flush=True)
                if ok:
                    L[f'{c}|{s}|{isp}'] = [round(rtt,1), 0.0, round(mdev,2), 1, 1]
            save(doc, p)
            time.sleep(4)
    print('done rows', len(L))

if __name__ == '__main__':
    main()
