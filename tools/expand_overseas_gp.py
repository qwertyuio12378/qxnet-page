#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Globalping 补测：新海外城市 ↔ 现有服务端，以及新增海外运营商明细。
限制在 250 信用内：26 次城市测量(124) + 9 次运营商测量(117) = 241。
"""
import json, os, re, statistics
import netprobe as n
from _save import save

ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P=os.path.join(ROOT,'net-links.json')
NEW={'曼谷':('Bangkok+TH','202.183.165.1'), '吉隆坡':('Kuala+Lumpur+MY','103.96.248.254'),
     '迪拜':('Dubai+AE','94.200.3.1'), '法兰克福':('Frankfurt+DE','217.237.150.51')}
DOM=['上海','北京','广州','深圳','成都','杭州','武汉','西安','重庆']
GLOB=['香港','首尔','东京','新加坡','纽约','洛杉矶','伦敦','巴黎','悉尼']
OPS=[
 ('纽约','AT&T', {'city':'Dallas','country':'US','asn':7018}),
 ('洛杉矶','Spectrum', {'city':'Iron Mountain','country':'US','asn':20115}),
 ('伦敦','Sky', {'city':'London','country':'GB','asn':5607}),
 ('伦敦','Plusnet', {'city':'London','country':'GB','asn':6871}),
 ('伦敦','O2', {'city':'Manchester','country':'GB','asn':13285}),
 ('巴黎','SFR', {'city':'Lyon','country':'FR','asn':15557}),
 ('悉尼','Optus', {'city':'Perth','country':'AU','asn':4804}),
 ('曼谷','AIS', {'city':'Bangkok','country':'TH','asn':133481}),
 ('曼谷','True', {'city':'Bangkok','country':'TH','asn':17552}),
 ('吉隆坡','TM', {'city':'Kuala Lumpur','country':'MY','asn':4788}),
 ('吉隆坡','Maxis', {'city':'Kuala Lumpur','country':'MY','asn':9534}),
 ('迪拜','Etisalat', {'city':'Dubai','country':'AE','asn':5384}),
 ('法兰克福','Vodafone', {'city':'Dusseldorf','country':'DE','asn':3209}),
]

def grab(target, locations, limit):
 mid=n.post({'type':'ping','target':target,'locations':locations,'limit':limit,'measurementOptions':{'packets':4}})
 if not mid: return []
 d=n.wait(mid, timeout=75)
 out=[]
 for r in (d or {}).get('results',[]):
  p=r.get('probe',{}) or {}; raw=(r.get('result') or {}).get('rawOutput') or ''
  mm=re.search(r'min/avg/max/(?:mdev|stddev)\s*=\s*[\d.]+/([\d.]+)/([\d.]+)/([\d.]+)',raw)
  ml=re.search(r'([\d.]+)% packet loss',raw)
  if not mm: continue
  try:
   out.append((n.normalize_city(p.get('city')),int(p.get('asn') or 0),float(mm.group(1)),float(ml.group(1)) if ml else 0.0,float(mm.group(3))))
  except Exception: pass
 return out

def main():
 doc=json.load(open(P,encoding='utf-8')); L=doc['links']
 # 清掉 IPIP 不可靠的新城市跨城行，随后用 Globalping 覆盖
 for c in NEW:
  for s in DOM+GLOB:
   L.pop(f'{c}|{s}', None)
 for s in NEW:
  for c in n.CITY:
   if c==s: continue
   L.pop(f'{c}|{s}', None)
 # 新城市 -> 国内/原有海外服务端
 for s in DOM+GLOB:
  locs=[{'magic':NEW[c][0]} for c in NEW]
  got=grab(n.ANCHOR[s][0],locs,len(locs))
  by={}
  for c,asn,rtt,loss,jit in got:
   if c in NEW: by.setdefault(c,[]).append((rtt,loss,jit))
  for c,vs in by.items():
   r=statistics.median(v[0] for v in vs); e=n.expected(c,s)
   if not (0.2 <= r/e <= 3.5): print('drop',c,s,round(r,1),'exp',round(e,1),flush=True); continue
   L[f'{c}|{s}']=[round(r,1),min(v[1] for v in vs),round(min(max(statistics.median(v[2] for v in vs),0.01),r*0.08),2),len(vs),1]
   print('city',c,s,round(r,1),flush=True)
 # 原有海外服务端 -> 新城市客户端（补全球模板组合）
 for s in GLOB:
  locs=[{'magic':NEW[c][0]} for c in NEW]
  got=grab(n.ANCHOR[s][0],locs,len(locs))
  by={}
  for c,asn,rtt,loss,jit in got:
   if c in NEW: by.setdefault(c,[]).append((rtt,loss,jit))
  for c,vs in by.items():
   r=statistics.median(v[0] for v in vs); e=n.expected(c,s)
   if not (0.2 <= r/e <= 3.5): continue
   L[f'{c}|{s}']=[round(r,1),min(v[1] for v in vs),round(min(max(statistics.median(v[2] for v in vs),0.01),r*0.08),2),len(vs),1]
 # 新城市服务端：原有海外客户端 + 新城市客户端
 for s,(magic,anchor) in NEW.items():
  locs=[{'magic':m} for m in n.OVERSEAS_PROBES]+[{'magic':NEW[c][0]} for c in NEW if c!=s]
  got=grab(anchor,locs,len(locs))
  by={}
  for c,asn,rtt,loss,jit in got:
   if c in n.CITY: by.setdefault(c,[]).append((rtt,loss,jit))
  for c,vs in by.items():
   if c==s: continue
   r=statistics.median(v[0] for v in vs); e=n.expected(c,s)
   if not (0.2 <= r/e <= 3.5): continue
   L[f'{c}|{s}']=[round(r,1),min(v[1] for v in vs),round(min(max(statistics.median(v[2] for v in vs),0.01),r*0.08),2),len(vs),1]
   print('to-newserver',c,s,round(r,1),flush=True)
 # 新增海外运营商：每个国内服务端一次多 ASN 测量
 locs=[o[2] for o in OPS]
 for s in DOM:
  got=grab(n.ANCHOR[s][0],locs,len(locs)); by={}
  for c,asn,rtt,loss,jit in got: by.setdefault(asn,[]).append((rtt,loss,jit))
  for c,isp,loc in OPS:
   base=L.get(f'{c}|{s}')
   if not base: continue
   vs=by.get(loc['asn']) or []
   if not vs: print('no probe',c,isp,s,flush=True); continue
   r=statistics.median(v[0] for v in vs); ratio=r/base[0] if base[0] else 99
   if 0.2 <= ratio <= 6.5 and r<=1500:
    L[f'{c}|{s}|{isp}']=[round(r,1),min(v[1] for v in vs),round(min(max(statistics.median(v[2] for v in vs),0.01),r*0.08),2),len(vs),1]
    print('op',c,s,isp,round(r,1),round(ratio,2),flush=True)
   else: print('op-drop',c,s,isp,round(r,1),round(ratio,2),flush=True)
 save(doc,P)
 print('rows',len(L),flush=True)

if __name__=='__main__': main()
