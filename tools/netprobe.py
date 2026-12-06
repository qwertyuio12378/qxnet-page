#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QXNET 云端城际链路拨测
- 用 Globalping 公共探针网络，从各地探针 ping 目标城市的运营商锚点
- 结果按「客户端城市 → 服务器城市」聚合，写 net-links.json 供页面读取
- 未被探针覆盖的城市对不出行，页面自动回落到内置基准表
"""
import json, math, re, statistics, sys, time, urllib.request, concurrent.futures, datetime, os, threading

API = "https://api.globalping.io/v1/measurements"

CITY = {
    '北京': (39.904, 116.407), '上海': (31.230, 121.474), '广州': (23.129, 113.264),
    '深圳': (22.543, 114.058), '成都': (30.572, 104.066), '杭州': (30.274, 120.155),
    '武汉': (30.593, 114.305), '西安': (34.341, 108.940), '重庆': (29.563, 106.551),
    '南京': (32.060, 118.797), '天津': (39.084, 117.201), '苏州': (31.299, 120.585),
    '长沙': (28.228, 112.939), '郑州': (34.746, 113.625), '青岛': (36.067, 120.383),
    '沈阳': (41.805, 123.431), '乌鲁木齐': (43.825, 87.617), '香港': (22.319, 114.169),
    '首尔': (37.567, 126.978), '东京': (35.690, 139.692), '新加坡': (1.352, 103.820),
    '纽约': (40.713, -74.006), '洛杉矶': (34.052, -118.244), '伦敦': (51.507, -0.128),
    '巴黎': (48.857, 2.352), '悉尼': (-33.868, 151.209), '南宁': (22.817, 108.367),
    '昆明': (25.038, 102.718), '兰州': (36.061, 103.834), '哈尔滨': (45.803, 126.535),
    '长春': (43.817, 125.324), '石家庄': (38.042, 114.515), '太原': (37.870, 112.549),
    '呼和浩特': (40.842, 111.749), '银川': (38.487, 106.231), '西宁': (36.617, 101.778),
    '拉萨': (29.652, 91.172), '海口': (20.044, 110.199), '厦门': (24.480, 118.089),
    '大连': (38.914, 121.615), '合肥': (31.820, 117.227), '福州': (26.074, 119.296),
    '南昌': (28.682, 115.858), '贵阳': (26.647, 106.630),
    '曼谷': (13.756, 100.502), '吉隆坡': (3.139, 101.687), '迪拜': (25.205, 55.271), '法兰克福': (50.111, 8.682),
}
FOREIGN = {'香港', '首尔', '东京', '新加坡', '纽约', '洛杉矶', '伦敦', '巴黎', '悉尼', '曼谷', '吉隆坡', '迪拜', '法兰克福'}
SERVERS = ['上海','北京','广州','深圳','成都','杭州','武汉','西安','重庆','香港',
           '首尔','东京','新加坡','纽约','洛杉矶','伦敦','巴黎','悉尼',
           '曼谷','吉隆坡','迪拜','法兰克福']

# 服务器城市锚点（按优先级，逐个验证，取第一个可用）
ANCHOR = {
    '上海': ['202.96.209.133', '210.22.70.3'],
    '北京': ['211.136.17.107', '219.141.136.10', '202.96.0.133'],
    '广州': ['202.96.128.86', '210.21.196.6'],
    '深圳': ['202.96.134.133', '210.21.196.6'],
    '成都': ['61.139.2.69', '119.6.6.6'],
    '杭州': ['221.12.1.227', '202.101.172.35'],
    '武汉': ['202.103.24.68', '211.137.58.20'],
    '西安': ['211.137.130.3', '218.30.19.40'],
    '重庆': ['211.139.5.29', '61.128.128.68'],
    '香港': ['205.252.144.228', '202.14.67.4'],
    '首尔': ['168.126.63.1', '164.124.101.2'],
    '东京': ['202.12.27.33', '210.140.92.183'],
    '新加坡': ['165.21.83.88', '202.65.248.1'],
    '纽约': ['4.2.2.1', '4.2.2.3'],
    '洛杉矶': ['4.2.2.6', '4.2.2.5'],
    '伦敦': ['195.99.66.220', '212.139.151.1'],
    '巴黎': ['128.93.162.123', '129.175.212.146', '194.51.3.57'],
    '悉尼': ['203.12.160.35', '203.12.160.28'],
    '曼谷': ['202.183.165.1'],
    '吉隆坡': ['103.96.248.254'],
    '迪拜': ['94.200.3.1'],
    '法兰克福': ['217.237.150.51'],
}

CN_PROBES = ['Shanghai+CN','Beijing+CN','Guangzhou+CN','Shenzhen+CN','Chengdu+CN','Hangzhou+CN',
             'Wuhan+CN','Xi\'an+CN','Chongqing+CN','Nanjing+CN','Changsha+CN','Zhengzhou+CN',
             'Jinan+CN','Qingdao+CN','Wuxi+CN','Nanchang+CN','Guiyang+CN','Guilin+CN','Wuhu+CN',
             'Dongguan+CN','Taishan+CN','Tianjin+CN','Suzhou+CN','Nanning+CN','Shenyang+CN',
             'Urumqi+CN','Kunming+CN','Lanzhou+CN','Harbin+CN','Changchun+CN','Shijiazhuang+CN',
             'Taiyuan+CN','Hohhot+CN','Yinchuan+CN','Xining+CN','Lhasa+CN','Haikou+CN',
             'Xiamen+CN','Dalian+CN','Hefei+CN','Fuzhou+CN']
OVERSEAS_PROBES = ['Hong+Kong+HK','Tokyo+JP','Seoul+KR','Singapore+SG','Los+Angeles+US',
                   'New+York+US','London+GB','Paris+FR','Sydney+AU',
                   'Bangkok+TH','Kuala+Lumpur+MY','Dubai+AE','Frankfurt+DE']

def haversine(a, b):
    la1, lo1 = CITY[a]; la2, lo2 = CITY[b]
    p = math.pi / 180
    x = math.sin((la2-la1)*p/2)**2 + math.cos(la1*p)*math.cos(la2*p)*math.sin((lo2-lo1)*p/2)**2
    return 2 * 6371 * math.asin(math.sqrt(x))

def expected(c, s):
    d = haversine(c, s)
    if c in FOREIGN or s in FOREIGN:
        return 0.017 * d + 15
    return 0.0253 * d + 3.2

_lock = threading.Lock()
_last = [0.0]

def post(body, retry=6):
    req = urllib.request.Request(API, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    for i in range(retry):
        with _lock:
            gap = 6.5 - (time.time() - _last[0])
            if gap > 0:
                time.sleep(gap)
            _last[0] = time.time()
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r).get("id")
        except Exception as e:
            if "429" in str(e):
                time.sleep(20 + i * 10); continue
            if "timed out" in str(e) or "timed" in str(e):
                time.sleep(10 + i * 5); continue
            time.sleep(5)
    return None

def wait(mid, timeout=45):
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(2)
        try:
            with urllib.request.urlopen(f"{API}/{mid}", timeout=20) as r:
                d = json.load(r)
        except Exception:
            continue
        if d.get("status") == "finished":
            return d
        if d.get("status") == "failed":
            return None
    return None

def measure(target, locations, limit, packets=3):
    mid = post({"type": "ping", "target": target,
                "locations": [{"magic": m} for m in locations],
                "limit": limit,
                "measurementOptions": {"packets": packets}})
    if not mid:
        return {}
    d = wait(mid)
    if not d:
        return {}
    out = {}
    for res in d.get("results", []):
        city = res.get("probe", {}).get("city")
        raw = (res.get("result") or {}).get("rawOutput") or ""
        mm = re.search(r"=\s*([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+)", raw)
        ml = re.search(r"([\d.]+)% packet loss", raw)
        if not city or not mm:
            continue
        rtt, jit = float(mm.group(2)), float(mm.group(4))
        loss = float(ml.group(1)) if ml else 0.0
        if rtt <= 0 or rtt > 2000:
            continue
        out.setdefault(city, []).append((rtt, loss, jit))
    return out

def probe_city(anchor_city):
    """锚点城市对应的探针城市名（探针 city 字段用英文）"""
    return anchor_city

def run_server(server):
    """对某个服务器城市：验证锚点 + 采集所有探针的 RTT"""
    if DEADLINE[0] and time.time() > DEADLINE[0]:
        return server, None, {}, 0
    for idx, ip in enumerate(ANCHOR[server]):
        PROBES_ALL = CN_PROBES + OVERSEAS_PROBES
        got = measure(ip, PROBES_ALL, len(PROBES_ALL))
        if not got:
            continue
        # 有效性：与地理期望比值
        ok = {}
        for c, samples in got.items():
            c = normalize_city(c)
            if c not in CITY or not samples:
                continue
            exp = expected(c, server)
            if exp <= 0:
                continue
            good = [x for x in samples if 0.5 <= x[0] / exp <= 1.8 and x[1] < 10]
            if not good:
                continue
            zero = [x for x in good if x[1] == 0]
            best = min(zero or good, key=lambda x: x[0])
            ok[c] = (best[0], best[1], best[2], len(good))
        if len(ok) >= 3:
            return server, ip, ok, len(got)
    return server, None, {}, 0

EN2CN = {
    'Shanghai': '上海', 'Beijing': '北京', 'Guangzhou': '广州', 'Shenzhen': '深圳',
    'Chengdu': '成都', 'Hangzhou': '杭州', 'Wuhan': '武汉', "Xi'an": '西安', 'Xian': '西安',
    'Chongqing': '重庆', 'Nanjing': '南京', 'Changsha': '长沙', 'Zhengzhou': '郑州',
    'Jinan': '济南', 'Qingdao': '青岛', 'Wuxi': '无锡', 'Nanchang': '南昌', 'Guiyang': '贵阳',
    'Guilin': '桂林', 'Wuhu': '芜湖', 'Dongguan': '东莞', 'Taishan': '台山',
    'Tianjin': '天津', 'Suzhou': '苏州', 'Nanning': '南宁', 'Shenyang': '沈阳',
    'Urumqi': '乌鲁木齐', 'Kunming': '昆明', 'Lanzhou': '兰州', 'Harbin': '哈尔滨',
    'Changchun': '长春', 'Shijiazhuang': '石家庄', 'Taiyuan': '太原', 'Hohhot': '呼和浩特',
    'Yinchuan': '银川', 'Xining': '西宁', 'Lhasa': '拉萨', 'Haikou': '海口',
    'Xiamen': '厦门', 'Dalian': '大连', 'Hefei': '合肥', 'Fuzhou': '福州',
    'Hong Kong': '香港', 'Tokyo': '东京', 'Seoul': '首尔', 'Singapore': '新加坡',
    'Los Angeles': '洛杉矶', 'New York': '纽约', 'London': '伦敦', 'Paris': '巴黎',
    'Sydney': '悉尼', 'Bangkok': '曼谷', 'Kuala Lumpur': '吉隆坡', 'Dubai': '迪拜', 'Frankfurt': '法兰克福',
}

def normalize_city(name):
    return EN2CN.get(name, name)

DEADLINE = [0.0]

def main():
    DEADLINE[0] = time.time() + 22 * 60
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "net-links.json")
    # 以现有文件为底：保留运营商明细与未参与本轮拨测的城市，避免定时任务把整表覆盖成纯城市数据
    out = {}
    meta = {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            prev_doc = json.load(f)
        if isinstance(prev_doc.get("links"), dict):
            out = dict(prev_doc["links"])
        if isinstance(prev_doc.get("meta"), dict):
            meta = dict(prev_doc["meta"])
    except Exception as e:
        print(f"read existing net-links failed: {e}", flush=True)
    def flush():
        doc = {
            "updated": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": "globalping",
            "meta": meta,
            "links": out,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(run_server, s): s for s in SERVERS}
        for fut in concurrent.futures.as_completed(futs):
            server, ip, ok, total = fut.result()
            meta[server] = {"anchor": ip, "probes": len(ok), "seen": total}
            print(f"{server:<5} anchor={ip} valid={len(ok)}/{total}", flush=True)
            for c, (rtt, loss, jit, cnt) in ok.items():
                prev = out.get(f"{c}|{server}")
                if prev and prev[0] <= rtt:
                    continue
                out[f"{c}|{server}"] = [round(rtt, 1), round(loss, 1), round(jit, 2), cnt, 1]
            flush()
    doc = {
        "updated": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "globalping",
        "meta": meta,
        "links": out,
    }
    flush()
    print(f"wrote {path}: {len(out)} links")

if __name__ == "__main__":
    main()
