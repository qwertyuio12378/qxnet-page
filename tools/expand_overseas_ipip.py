#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 IPIP 全球多地 Ping 节点补齐海外城市扩展的城市级基准。

覆盖：
1) 新增海外城市（曼谷、吉隆坡、迪拜、法兰克福）到 9 个国内服务端 + 9 个原有海外服务端；
2) 原有国内/海外客户端到 4 个新增海外服务端。
只补缺失的城市基准行，不覆盖已有实测/运营商明细；运营商明细另由 Globalping 补。
"""
import json, os, re, statistics, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from _save import save
import netprobe as n

ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P=os.path.join(ROOT,'net-links.json')
NEW={'曼谷':('泰国曼谷','202.183.165.1'), '吉隆坡':('马来西亚吉隆坡','103.96.248.254'),
     '迪拜':('阿联酋迪拜','94.200.3.1'), '法兰克福':('德国法兰克福','217.237.150.51')}
DOM=['上海','北京','广州','深圳','成都','杭州','武汉','西安','重庆']
GLOB=['香港','首尔','东京','新加坡','纽约','洛杉矶','伦敦','巴黎','悉尼']
DOM_CLIENTS=[('北京','北京'),('上海','上海'),('广州','广东'),('深圳','广东'),('成都','四川'),('杭州','浙江'),
 ('武汉','湖北'),('西安','陕西'),('重庆','重庆'),('南京','江苏'),('天津','天津'),('苏州','江苏'),
 ('长沙','湖南'),('郑州','河南'),('南宁','广西'),('青岛','山东'),('沈阳','辽宁'),('乌鲁木齐','新疆'),
 ('昆明','云南'),('兰州','甘肃'),('哈尔滨','黑龙江'),('长春','吉林'),('石家庄','河北'),('太原','山西'),
 ('呼和浩特','内蒙古'),('银川','宁夏'),('西宁','青海'),('拉萨','西藏'),('海口','海南'),('厦门','福建'),
 ('大连','辽宁'),('合肥','安徽'),('福州','福建'),('南昌','江西'),('贵阳','贵州')]
GLOB_CLIENTS=['香港','首尔','东京','新加坡','纽约','洛杉矶','伦敦','巴黎','悉尼']

def fetch(host):
 url='https://tools.ipip.net/api/v1/ping?host='+host+'&v=4&method=icmp'
 req=urllib.request.Request(url,headers={'Referer':'https://tools.ipip.net/ping.php','User-Agent':'Mozilla/5.0'})
 s=urllib.request.urlopen(req,timeout=70).read().decode('utf-8','ignore')
 rows=[]
 for b in s.split('\n\n'):
  if 'event: node' not in b: continue
  m=re.search(r'data:\s*(\{.*\})',b,re.S)
  if not m: continue
  try: d=json.loads(m.group(1))
  except Exception: continue
  if not isinstance(d,dict): continue
  if d.get('rtt_avg') is None or d.get('loss') is None: continue
  if d['rtt_avg']<=0 or d.get('loss',0)>=100: continue
  rows.append(d)
 return rows

def city_values(rows, city, prov=None):
 vs=[]
 for r in rows:
  name=r.get('name') or ''
  if city not in name: continue
  if prov and r.get('state') and r.get('state')!=prov: continue
  try: vs.append((float(r['rtt_avg']),float(r.get('rtt_mdev') or 0)))
  except Exception: continue
 if not vs: return None
 return statistics.median(v[0] for v in vs), statistics.median(v[1] for v in vs), len(vs)

def main():
 doc=json.load(open(P,encoding='utf-8')); L=doc['links']; added=0; skipped=0
 targets={s:(n.ANCHOR.get(s) or [NEW.get(s,('', ''))[1]])[0] for s in DOM+GLOB}
 targets.update({c:NEW[c][1] for c in NEW})
 fetched={}
 with ThreadPoolExecutor(max_workers=4) as ex:
  futs={ex.submit(fetch,h):s for s,h in targets.items()}
  for f in as_completed(futs):
   s=futs[f]
   try: fetched[s]=f.result(); print('fetched',s,len(fetched[s]),flush=True)
   except Exception as e: print('fail',s,e,flush=True)
 # 新城市作为客户端，到 9 国内 +9 原有海外服务端
 for s in DOM+GLOB:
  rows=fetched.get(s) or []
  for c in NEW:
   if not rows: continue
   v=city_values(rows,c)
   if not v: print('nocover newclient',c,s,flush=True); continue
   key=f'{c}|{s}'
   if key in L: skipped+=1; continue
   L[key]=[round(v[0],1),0.0,round(min(max(v[1],0.01),v[0]*0.08),2),v[2],1]; added+=1
 # 原有客户端 + 新城市作为服务端
 for s in NEW:
  rows=fetched.get(s) or []
  if not rows: continue
  for c,p in DOM_CLIENTS:
   v=city_values(rows,c,p)
   if not v: continue
   key=f'{c}|{s}'
   if key in L: skipped+=1; continue
   L[key]=[round(v[0],1),0.0,round(min(max(v[1],0.01),v[0]*0.08),2),v[2],1]; added+=1
  for c in GLOB_CLIENTS:
   v=city_values(rows,c)
   if not v: continue
   key=f'{c}|{s}'
   if key in L: skipped+=1; continue
   L[key]=[round(v[0],1),0.0,round(min(max(v[1],0.01),v[0]*0.08),2),v[2],1]; added+=1
 save(doc,P)
 print('added',added,'skipped',skipped,'rows',len(L),flush=True)

if __name__=='__main__': main()
