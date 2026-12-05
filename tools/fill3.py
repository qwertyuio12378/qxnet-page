#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""境外服务器侧反向补测：用境外探针 ping 国内客户端锚点，利用链路对称性补 C|S 行"""
import json, os, time
import netprobe as n

# 客户端城市 -> 本地单播锚点
ANCH = {
 '上海':'202.96.209.133','北京':'211.136.17.107','广州':'202.96.128.86','深圳':'202.96.134.133',
 '成都':'61.139.2.69','杭州':'221.12.1.227','武汉':'202.103.24.68','西安':'211.137.130.3',
 '重庆':'211.139.5.29','南京':'218.2.135.1','郑州':'222.88.88.88','苏州':'218.4.189.20',
 '沈阳':'219.148.204.66','天津':'60.28.127.1','青岛':'202.102.128.68','乌鲁木齐':'61.128.114.166',
 '香港':'205.252.144.228',
}
# 探针城市 -> magic（同时也是服务器城市）
PM = {
 '香港':'Hong+Kong+HK','东京':'Tokyo+JP','首尔':'Seoul+KR','新加坡':'Singapore+SG',
 '洛杉矶':'Los+Angeles+US','纽约':'New+York+US','伦敦':'London+GB','巴黎':'Paris+FR','悉尼':'Sydney+AU',
}

def main():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'net-links.json')
    doc = json.load(open(p, encoding='utf-8')); L = doc['links']
    for c, anchor in ANCH.items():
        need = [s for s in PM if f'{c}|{s}' not in L and s != c]
        if not need:
            continue
        got = n.measure(anchor, [PM[s] for s in need], len(need), packets=4)
        add = 0
        for raw, samples in got.items():
            s = n.normalize_city(raw)
            if s not in need: continue
            e = n.expected(c, s)
            good = [x for x in samples if 0.55 <= x[0]/e <= 2.0 and x[1] < 10]
            if not good:
                print('  skip', f'{c}|{s}', [(round(a,1), b) for a, b, _ in samples][:3], flush=True)
                continue
            b = min(good, key=lambda x: x[0])
            L[f'{c}|{s}'] = [round(b[0],1), round(b[1],1), round(b[2],2), len(good), 1]
            add += 1
        print(c, anchor, 'need', len(need), 'add', add, 'total', len(L), flush=True)
        json.dump(doc, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        time.sleep(1)
    print('done', len(L))

if __name__ == '__main__':
    main()
