#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""境外服务器逐城多探针取最优 + 国内剩余缺口"""
import json, os, time
import netprobe as n
from fill5 import measure_city, ANCH

OVERSEAS = [('悉尼','Sydney','AU'),('东京','Tokyo','JP'),('首尔','Seoul','KR'),
            ('洛杉矶','Los Angeles','US'),('伦敦','London','GB'),('巴黎','Paris','FR'),
            ('香港','Hong Kong','HK')]

DOMESTIC = [  # (客户端, 服务器) 用客户端城市探针直测
    ('南京','杭州'),('南京','武汉'),('郑州','武汉'),('苏州','上海'),('苏州','杭州'),
    ('西安','重庆'),('香港','重庆'),('深圳','深圳'),('西安','西安'),('重庆','重庆'),
    ('纽约','纽约'),('伦敦','伦敦'),('洛杉矶','洛杉矶'),('纽约','洛杉矶'),('洛杉矶','纽约'),
]
SRC = {'南京':'Nanjing+CN','郑州':'Zhengzhou+CN','苏州':'Shanghai+CN','西安':"Xi'an+CN",
       '香港':'Hong+Kong+HK','深圳':'Shenzhen+CN','重庆':'Chongqing+CN','纽约':'New+York+US',
       '伦敦':'London+GB','洛杉矶':'Los+Angeles+US'}

def main():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'net-links.json')
    doc = json.load(open(p, encoding='utf-8')); L = doc['links']

    for server, city, country in OVERSEAS:
        for c, anchor in ANCH.items():
            if c == server or f'{c}|{server}' in L or c not in n.CITY:
                continue
            e = n.expected(c, server)
            got = measure_city(anchor, city, country)
            if not got:
                print('fail', c, server, flush=True); time.sleep(4); continue
            vals = sorted(x[0] for x in got if x[0] < 900)
            if not vals:
                print('noresp', c, server, flush=True); time.sleep(4); continue
            best = vals[0]; r = best / e
            print(f'{c}|{server} min={best:.1f} ratio={r:.2f} n={len(vals)}', flush=True)
            if 0.45 <= r <= 1.9:
                L[f'{c}|{server}'] = [round(best,1), 0.0, round(vals[-1]-best,2) if len(vals)>1 else 0.0, len(vals), 1]
                json.dump(doc, open(p,'w',encoding='utf-8'), ensure_ascii=False, separators=(',',':'))
            time.sleep(4)

    for c, s in DOMESTIC:
        if f'{c}|{s}' in L: continue
        anchor = ANCH.get(s); src = SRC.get(c)
        if not anchor or not src: continue
        e = n.expected(c, s)
        got = n.measure(anchor, [src], 3, packets=4)
        vals = sorted(x[0] for v in got.values() for x in v if x[0] < 900)
        if not vals:
            print('skip', c, s, flush=True); continue
        best = vals[0]; r = best / e
        print(f'{c}|{s} min={best:.1f} ratio={r:.2f}', flush=True)
        if (0.5 <= r <= 1.8) if (c != s) else (best < 12):
            L[f'{c}|{s}'] = [round(best,1), 0.0, round(vals[-1]-best,2) if len(vals)>1 else 0.0, len(vals), 1]
            json.dump(doc, open(p,'w',encoding='utf-8'), ensure_ascii=False, separators=(',',':'))
        time.sleep(4)
    print('done', len(L))

if __name__ == '__main__':
    main()
