#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补 Globalping 未覆盖的少量海外城市对：用 IPIP 全球节点 + 目标城市本地上游锚点。"""
import json, os, statistics
from _save import save
import fill_domestic_ipip as f
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P=os.path.join(ROOT,'net-links.json')
NEW=['曼谷','吉隆坡','迪拜','法兰克福']
TARGETS={'纽约':'148.76.236.58','洛杉矶':'172.102.123.253','东京':'45.77.180.145'}
NEW_ANCHOR={'曼谷':'202.183.165.1','吉隆坡':'103.96.248.254','迪拜':'94.200.3.1','法兰克福':'217.237.150.51'}
doc=json.load(open(P,encoding='utf-8')); L=doc['links']; added=0
for s,host in TARGETS.items():
 try: rows=f.fetch(host)
 except Exception as e: print('fail',s,e); continue
 for c in NEW:
  key=f'{c}|{s}'
  if key in L: continue
  xs=[float(r['rtt_avg']) for r in rows if c in (r.get('name') or '') and r.get('rtt_avg')]
  if xs:
   L[key]=[round(statistics.median(xs),1),0.0,0.01,len(xs),1]; added+=1; print('add',key,round(statistics.median(xs),1))
for s,host in NEW_ANCHOR.items():
 try: rows=f.fetch(host)
 except Exception as e: print('fail',host,e); continue
 key=f'纽约|{s}'
 if key in L: continue
 xs=[float(r['rtt_avg']) for r in rows if '纽约' in (r.get('name') or '') and r.get('rtt_avg')]
 if xs:
  L[key]=[round(statistics.median(xs),1),0.0,0.01,len(xs),1]; added+=1; print('add',key,round(statistics.median(xs),1))
save(doc,P); print('added',added,'rows',len(L))
