#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按伺服器批量为「有探针但缺行」的客户端城市补测：一次测量打一个锚点，多城市探针同时 ping"""
import json, os, time
import netprobe as n

LOC = {
 '北京':'Beijing+CN','上海':'Shanghai+CN','广州':'Guangzhou+CN','深圳':'Shenzhen+CN',
 '成都':'Chengdu+CN','杭州':'Hangzhou+CN','武汉':'Wuhan+CN','西安':"Xi'an+CN",
 '重庆':'Chongqing+CN','南京':'Nanjing+CN','长沙':'Changsha+CN','郑州':'Zhengzhou+CN',
 '青岛':'Qingdao+CN','香港':'Hong+Kong+HK','首尔':'Seoul+KR','东京':'Tokyo+JP',
 '新加坡':'Singapore+SG','纽约':'New+York+US','洛杉矶':'Los+Angeles+US','伦敦':'London+GB',
 '巴黎':'Paris+FR','悉尼':'Sydney+AU',
}
SERVERS = ['上海','北京','广州','深圳','成都','杭州','武汉','西安','重庆','香港',
           '首尔','东京','新加坡','纽约','洛杉矶','伦敦','巴黎','悉尼']

def gate(c, s, rtt, loss):
    e = n.expected(c, s)
    if e <= 0: return False
    r = rtt / e
    lo, hi = (0.5, 1.8) if s in n.CITY and c in n.CITY and c not in n.FOREIGN and s not in n.FOREIGN else (0.62, 1.9)
    return lo <= r <= hi and loss < 10

def main():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'net-links.json')
    doc = json.load(open(p, encoding='utf-8')); L = doc['links']
    for s in SERVERS:
        miss = [c for c in LOC if f'{c}|{s}' not in L and c != s]
        if not miss:
            continue
        anchor = n.ANCHOR[s][0]
        got = n.measure(anchor, [LOC[c] for c in miss], len(miss))
        add = 0
        for raw_city, samples in got.items():
            c = n.normalize_city(raw_city)
            if c not in miss: continue
            good = [x for x in samples if gate(c, s, x[0], x[1])]
            if not good:
                print('  skip', f'{c}|{s}', [(round(a,1), b) for a, b, _ in samples][:3], flush=True)
                continue
            b = min(good, key=lambda x: x[0])
            L[f'{c}|{s}'] = [round(b[0],1), round(b[1],1), round(b[2],2), len(good), 1]
            add += 1
        print(s, anchor, 'miss', len(miss), 'add', add, 'total', len(L), flush=True)
        json.dump(doc, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        time.sleep(2)
    print('done total', len(L))

if __name__ == '__main__':
    main()
