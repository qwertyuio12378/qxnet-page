#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""反向拨测补运营商覆盖：从各服务器城市探针 ping 目标城市该运营商的 DNS 锚点。
得到 RTT ≈ 该城市该运营商 → 服务器城市 的链路时延（国内路由基本对称）。"""
import json, os, re, sys, time, urllib.request
import netprobe as n
from _save import save

# 未覆盖城市 -> 运营商 -> 该运营商在本地的递归 DNS（按 IP 归属判定运营商）
ANCH = {
 '深圳': {'中国电信': '202.96.134.133', '中国联通': '221.5.88.88', '中国移动': '211.136.192.6'},
 '杭州': {'中国电信': '202.96.96.68', '中国联通': '221.12.1.227', '中国移动': '211.140.13.188'},
 '西安': {'中国电信': '61.134.1.4', '中国联通': '221.11.1.67', '中国移动': '211.137.130.3'},
 '南京': {'中国电信': '218.2.135.1', '中国联通': '221.6.4.66', '中国移动': '211.138.180.4'},
 '天津': {'中国电信': '219.150.32.132', '中国联通': '202.99.104.68', '中国移动': '211.137.160.5'},
 '苏州': {'中国电信': '61.177.7.1', '中国联通': '221.6.4.66', '中国移动': '211.138.180.4'},
 '青岛': {'中国电信': '219.146.0.130', '中国联通': '202.102.128.68', '中国移动': '218.201.108.2'},
 '沈阳': {'中国电信': '219.148.204.66', '中国联通': '202.96.69.38', '中国移动': '211.137.32.178'},
 '乌鲁木齐': {'中国电信': '61.128.114.166', '中国联通': '221.7.1.20', '中国移动': '211.138.34.1'},
}
SERVER_EN = {
 '上海': 'Shanghai', '北京': 'Beijing', '广州': 'Guangzhou', '深圳': 'Shenzhen',
 '成都': 'Chengdu', '杭州': 'Hangzhou', '武汉': 'Wuhan', '西安': "Xi'an",
 '重庆': 'Chongqing', '香港': 'Hong Kong', '首尔': 'Seoul', '东京': 'Tokyo',
 '新加坡': 'Singapore', '纽约': 'New York', '洛杉矶': 'Los Angeles',
 '伦敦': 'London', '巴黎': 'Paris', '悉尼': 'Sydney',
}

def measure(target, locs, limit=18, packets=4):
    body = {"type": "ping", "target": target, "locations": locs, "limit": limit,
            "measurementOptions": {"packets": packets}}
    req = urllib.request.Request(n.API, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    mid = None
    for _ in range(10):
        try:
            mid = json.load(urllib.request.urlopen(req))['id']; break
        except Exception as e:
            code = getattr(e, 'code', 0)
            wait = 180 if code == 429 else 10
            print('  post retry', e, 'wait', wait, flush=True); time.sleep(wait)
    if not mid:
        return {}
    for _ in range(70):
        time.sleep(2)
        try:
            d = json.load(urllib.request.urlopen(f"{n.API}/{mid}"))
        except Exception as e:
            print('  poll retry', e, flush=True); time.sleep(8); continue
        if d.get('status') == 'finished':
            out = {}
            for r in d.get('results', []):
                loc = r.get('probe', {}) or {}
                city = loc.get('city')
                raw = r.get('result', {}).get('rawOutput', '')
                mm = re.search(r'min/avg/max/(?:mdev|stddev)\s*=\s*[\d.]+/([\d.]+)/([\d.]+)/([\d.]+)', raw)
                if city and mm:
                    avg = float(mm.group(1)); mdev = float(mm.group(3))
                    if city not in out or avg < out[city][0]:
                        out[city] = (avg, mdev, loc.get('country'))
            return out
    return {}

CN_CITY_EN = {v: k for k, v in SERVER_EN.items()}

def main():
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'net-links.json')
    doc = json.load(open(p, encoding='utf-8')); L = doc['links']
    only = None
    for a in sys.argv:
        if a.startswith('--cities='):
            only = a.split('=', 1)[1].split(',')
    CC = {'香港': 'HK', '首尔': 'KR', '东京': 'JP', '新加坡': 'SG', '纽约': 'US',
          '洛杉矶': 'US', '伦敦': 'GB', '巴黎': 'FR', '悉尼': 'AU'}
    locs = [{"city": v, "country": CC.get(k, "CN")} for k, v in SERVER_EN.items()]
    for c, isps in ANCH.items():
        if only and c not in only:
            continue
        for isp, ip in isps.items():
            if all(f'{c}|{s}|{isp}' in L for s in SERVER_EN if s != c and s not in ('香港','首尔','东京','新加坡','纽约','洛杉矶','伦敦','巴黎','悉尼')):
                continue
            got = measure(ip, locs)
            if not got:
                print('fail', c, isp, flush=True); continue
            for probe_city, (avg, mdev, _cc) in got.items():
                s = CN_CITY_EN.get(probe_city)
                if not s or s == c:
                    continue
                key = f'{c}|{s}|{isp}'
                if s in ('香港','首尔','东京','新加坡','纽约','洛杉矶','伦敦','巴黎','悉尼'):
                    continue  # 跨境反向路由不对称，只补国内
                base = L.get(f'{c}|{s}')
                if not base:
                    print('  nobase', key); continue
                r = avg / base[0]
                ok = 0.75 <= r <= 1.6
                print(f'{key} rtt={avg:.1f} ratio={r:.2f} {"ok" if ok else "drop"}', flush=True)
                if ok:
                    L[key] = [round(avg, 1), 0.0, round(min(mdev, avg*0.08), 2), 1, 1]
            save(doc, p)
            time.sleep(5)
    print('done rows', len(L))

if __name__ == '__main__':
    main()
