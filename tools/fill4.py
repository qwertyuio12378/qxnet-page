#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""收尾：同城自环 + 少量国内缺口"""
import json, os, time
import netprobe as n

SELF = {  # 城市 -> (锚点, 探针magic)
 '北京':('211.136.17.107','Beijing+CN'),'深圳':('202.96.134.133','Shenzhen+CN'),
 '杭州':('221.12.1.227','Hangzhou+CN'),'西安':('211.137.130.3',"Xi'an+CN"),
 '重庆':('211.139.5.29','Chongqing+CN'),'香港':('205.252.144.228','Hong+Kong+HK'),
 '首尔':('168.126.63.1','Seoul+KR'),'东京':('202.12.27.33','Tokyo+JP'),
 '新加坡':('165.21.83.88','Singapore+SG'),'纽约':('4.2.2.1','New+York+US'),
 '洛杉矶':('4.2.2.6','Los+Angeles+US'),'巴黎':('128.93.162.123','Paris+FR'),
 '悉尼':('203.12.160.35','Sydney+AU'),
}
# (客户端, 服务器, 客户端探针, 目标=服务器锚点)
PAIRS = [
 ('天津','杭州','Hangzhou+CN','202.96.209.133'),   # 占位，下面重写
]

def main():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'net-links.json')
    doc = json.load(open(p, encoding='utf-8')); L = doc['links']

    # 1) 同城
    for city,(ip,magic) in SELF.items():
        got = n.measure(ip, [magic], 1, packets=4)
        vals = sum(got.values(), [])
        good = [x for x in vals if x[0] < 30 and x[1] < 10]
        if good:
            b = min(good, key=lambda x: x[0])
            L[f'{city}|{city}'] = [round(b[0],1), round(b[1],1), round(b[2],2), len(good), 1]
            print('self', city, round(b[0],1), flush=True)
        else:
            print('self fail', city, [(round(a,1),b) for a,b,_ in vals], flush=True)
        json.dump(doc, open(p,'w',encoding='utf-8'), ensure_ascii=False, separators=(',',':'))
        time.sleep(1)

    # 2) 杭州当服务器的国内缺口：用杭州探针 ping 各客户端锚点
    HZ = {'天津':'60.28.127.1','苏州':'218.4.189.20','青岛':'202.102.128.68',
          '沈阳':'219.148.204.66','乌鲁木齐':'61.128.114.166'}
    miss = [c for c in HZ if f'{c}|杭州' not in L]
    if miss:
        got = n.measure('221.12.1.227', ['Hangzhou+CN'], 1, packets=3)
        vals = sum(got.values(), [])
        base = min([x[0] for x in vals], default=2.0)
        # 逐个 ping 客户端锚点（从杭州探针）
        for c in miss:
            g = n.measure(HZ[c], ['Hangzhou+CN'], 1, packets=4)
            vv = sum(g.values(), [])
            e = n.expected(c, '杭州')
            good = [x for x in vv if 0.5 <= x[0]/e <= 1.8 and x[1] < 10]
            if good:
                b = min(good, key=lambda x: x[0])
                L[f'{c}|杭州'] = [round(b[0],1), round(b[1],1), round(b[2],2), len(good), 1]
                print('add', c+'|杭州', round(b[0],1), flush=True)
            else:
                print('skip', c+'|杭州', [(round(a,1),b) for a,b,_ in vv], flush=True)
            time.sleep(1)
        json.dump(doc, open(p,'w',encoding='utf-8'), ensure_ascii=False, separators=(',',':'))

    # 3) 少量国内缺口
    LAST = [
        ('南京','武汉','Nanjing+CN','202.103.24.68'),
        ('郑州','武汉','Zhengzhou+CN','202.103.24.68'),
        ('西安','重庆',"Xi'an+CN",'211.139.5.29'),
        ('南京','重庆','Nanjing+CN','211.139.5.29'),
        ('苏州','上海','Shanghai+CN','218.4.189.20'),
        ('重庆','香港','Chongqing+CN','205.252.144.228'),
    ]
    for c,s,magic,target in LAST:
        if f'{c}|{s}' in L: continue
        g = n.measure(target, [magic], 1, packets=4)
        vv = sum(g.values(), [])
        e = n.expected(c, s)
        good = [x for x in vv if 0.5 <= x[0]/e <= 1.8 and x[1] < 10]
        if good:
            b = min(good, key=lambda x: x[0])
            L[f'{c}|{s}'] = [round(b[0],1), round(b[1],1), round(b[2],2), len(good), 1]
            print('add', c+'|'+s, round(b[0],1), flush=True)
        else:
            print('skip', c+'|'+s, [(round(a,1),b) for a,b,_ in vv], flush=True)
        json.dump(doc, open(p,'w',encoding='utf-8'), ensure_ascii=False, separators=(',',':'))
        time.sleep(1)
    print('done', len(L))

if __name__ == '__main__':
    main()
