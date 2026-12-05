#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多探针取最优路径：同一境外城市放 limit=10 个探针 ping 国内锚点，取最小 RTT"""
import json, os, re, time, urllib.request
import netprobe as n

ANCH = {
 '上海':'202.96.209.133','北京':'211.136.17.107','广州':'202.96.128.86','深圳':'202.96.134.133',
 '成都':'61.139.2.69','杭州':'221.12.1.227','武汉':'202.103.24.68','西安':'211.137.130.3',
 '重庆':'211.139.5.29','南京':'218.2.135.1','郑州':'222.88.88.88','苏州':'218.4.189.20',
 '沈阳':'219.148.204.66','天津':'60.28.127.1','青岛':'202.102.128.68','乌鲁木齐':'61.128.114.166',
 '长沙':'202.103.96.68',
}
TASKS = [('新加坡','Singapore','SG'), ('纽约','New York','US')]

def measure_city(target, city, country, limit=10, packets=4):
    body = {"type":"ping","target":target,
            "locations":[{"city":city,"country":country}],
            "limit":limit,"measurementOptions":{"packets":packets}}
    req = urllib.request.Request(n.API, data=json.dumps(body).encode(),
                                 headers={"Content-Type":"application/json"})
    for i in range(5):
        try:
            mid = json.load(urllib.request.urlopen(req))['id']; break
        except Exception as e:
            print('  post retry', e, flush=True); time.sleep(5)
    else:
        return None
    for _ in range(40):
        time.sleep(2)
        d = json.load(urllib.request.urlopen(f"{n.API}/{mid}"))
        if d.get('status') == 'finished':
            out = []
            for r in d.get('results', []):
                raw = r.get('result', {}).get('rawOutput', '')
                mm = re.search(r'min/avg/max/(?:mdev|stddev)\s*=\s*[\d.]+/([\d.]+)/([\d.]+)/([\d.]+)', raw)
                if mm:
                    out.append((float(mm.group(1)), 0.0))
                else:
                    lm = re.search(r'(\d+(?:\.\d+)?)% packet loss', raw)
                    out.append((9999.0, float(lm.group(1)) if lm else 100.0))
            return out
    return None

def main():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'net-links.json')
    doc = json.load(open(p, encoding='utf-8')); L = doc['links']
    for server, city, country in TASKS:
        for c, anchor in ANCH.items():
            if c == server or f'{c}|{server}' in L:
                continue
            if c not in n.CITY:
                continue
            e = n.expected(c, server)
            got = measure_city(anchor, city, country)
            if not got:
                print('  fail', c, flush=True); continue
            vals = sorted(x[0] for x in got if x[0] < 900)
            if not vals:
                print('  noresp', c, [round(a[0],1) for a in got[:3]], flush=True); continue
            best = vals[0]
            r = best / e
            print(f'  {c}|{server} min={best:.1f} ratio={r:.2f} n={len(vals)}', flush=True)
            if 0.45 <= r <= 1.9:
                L[f'{c}|{server}'] = [round(best,1), 0.0, round((vals[-1]-best),2) if len(vals)>1 else 0.0, len(vals), 1]
                json.dump(doc, open(p,'w',encoding='utf-8'), ensure_ascii=False, separators=(',',':'))
            time.sleep(4)
    print('done', len(L))

if __name__ == '__main__':
    main()
