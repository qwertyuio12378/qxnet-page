#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补齐单城市单运营商的缺口：每个缺口准备多个候选 DNS 锚点，逐个试，取第一个能大面积响应的。
一次测量覆盖全部 18 个服务器城市。"""
import json, os, re, sys, time, urllib.request
import netprobe as n
from _save import save
from fill_isp_rev import SERVER_EN, measure

CC = {'香港': 'HK', '首尔': 'KR', '东京': 'JP', '新加坡': 'SG', '纽约': 'US',
      '洛杉矶': 'US', '伦敦': 'GB', '巴黎': 'FR', '悉尼': 'AU'}

# 缺口 -> 候选锚点（按可信度排序）
CAND = {
 '杭州': {'中国电信': ['202.101.172.35', '202.101.172.47', '61.153.81.75', '60.191.134.206', '202.96.104.15', '61.153.177.196']},
 '苏州': {'中国联通': ['221.6.4.67', '58.240.57.33', '218.104.32.106', '221.6.4.66']},
 '南京': {'中国联通': ['221.6.4.67', '58.240.57.33', '218.104.32.106', '221.6.4.66']},
 '西安': {'中国联通': ['221.11.1.68', '221.11.1.67']},
 '沈阳': {'中国联通': ['202.96.64.68', '202.96.69.38']},
 '乌鲁木齐': {'中国移动': ['218.201.4.3', '211.138.34.1']},
 '天津': {'中国电信': ['219.146.0.132', '219.150.32.132'], '中国移动': ['211.137.160.185']},
}

CN_EN = {v: k for k, v in SERVER_EN.items()}
DOM = [k for k in SERVER_EN if k not in ('香港','首尔','东京','新加坡','纽约','洛杉矶','伦敦','巴黎','悉尼')]

def main():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'net-links.json')
    doc = json.load(open(p, encoding='utf-8')); L = doc['links']
    only = None
    for a in sys.argv:
        if a.startswith('--cities='):
            only = a.split('=', 1)[1].split(',')
    locs = [{"city": v, "country": CC.get(k, "CN")} for k, v in SERVER_EN.items()]
    for c, isps in CAND.items():
        if only and c not in only:
            continue
        for isp, ips in isps.items():
            if all(f'{c}|{s}|{isp}' in L for s in DOM if s != c):
                continue
            for ip in ips:
                got = measure(ip, locs)
                hit = sum(1 for pc in got if CN_EN.get(pc) in DOM and CN_EN.get(pc) != c)
                print(f'try {c}|{isp} {ip} -> {hit} cities', flush=True)
                if hit < 6:
                    time.sleep(2); continue
                for probe_city, (avg, mdev, _cc) in got.items():
                    s = CN_EN.get(probe_city)
                    if not s or s == c or s not in DOM:
                        continue
                    base = L.get(f'{c}|{s}')
                    if not base:
                        continue
                    r = avg / base[0]
                    ok = 0.75 <= r <= 1.6
                    print(f'  {c}|{s}|{isp} rtt={avg:.1f} ratio={r:.2f} {"ok" if ok else "drop"}', flush=True)
                    if ok:
                        L[f'{c}|{s}|{isp}'] = [round(avg, 1), 0.0, round(min(mdev, avg*0.08), 2), 1, 1]
                save(doc, p)
                break
            time.sleep(3)
    print('done rows', len(L))

if __name__ == '__main__':
    main()
