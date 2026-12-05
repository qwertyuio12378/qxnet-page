#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最后一批：多探针取最优，补同城与东北亚/跨洋残余行"""
import json, os, time
import netprobe as n
from fill5 import measure_city

CASES = [  # (客户端, 服务器, 被 ping 的客户端锚点, 探针城市, 国家)
 ('东京','新加坡','202.12.27.33','Singapore','SG'),
 ('新加坡','东京','165.21.83.88','Tokyo','JP'),
 ('东京','纽约','202.12.27.33','New York','US'),
 ('沈阳','首尔','219.148.204.66','Seoul','KR'),
 ('沈阳','东京','219.148.204.66','Tokyo','JP'),
 ('南京','武汉','218.2.135.1','Wuhan','CN'),
 ('郑州','武汉','222.88.88.88','Wuhan','CN'),
 ('西安','西安','211.137.130.3',"Xi'an",'CN'),
 ('重庆','重庆','211.139.5.29','Chongqing','CN'),
 ('纽约','纽约','4.2.2.1','New York','US'),
 ('伦敦','伦敦','195.99.66.220','London','GB'),
]

def main():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'net-links.json')
    doc = json.load(open(p, encoding='utf-8')); L = doc['links']
    for c, s, target, city, country in CASES:
        if f'{c}|{s}' in L and not (c == s):
            continue
        e = n.expected(c, s)
        got = measure_city(target, city, country)
        if not got:
            print('fail', c, s, flush=True); time.sleep(3); continue
        vals = sorted(x[0] for x in got if x[0] < 900)
        if not vals:
            print('noresp', c, s, [round(x[0],1) for x in got[:3]], flush=True); time.sleep(3); continue
        best = vals[0]; r = best / e
        print(f'{c}|{s} min={best:.1f} ratio={r:.2f} n={len(vals)}', flush=True)
        ok = (best < 12) if c == s else (0.45 <= r <= 1.9)
        if ok:
            L[f'{c}|{s}'] = [round(best,1), 0.0, 0.0, len(vals), 1]
            json.dump(doc, open(p,'w',encoding='utf-8'), ensure_ascii=False, separators=(',',':'))
        time.sleep(3)
    print('done', len(L))

if __name__ == '__main__':
    main()
