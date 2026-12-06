#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""过滤 IPIP 城市节点里明显不可能的单运营商值（同城节点落错/本地环回）。
保留其它两家实测，异常值回落到该城三家中位数，不改变城市基准。"""
import json, os, statistics
from _save import save
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P=os.path.join(ROOT,'net-links.json')
CITIES=['昆明','兰州','哈尔滨','长春','石家庄','太原','呼和浩特','银川','西宁','拉萨','海口','厦门','大连','合肥','福州','南昌','贵阳']
SERV=['上海','北京','广州','深圳','成都','杭州','武汉','西安','重庆']
doc=json.load(open(P,encoding='utf-8')); L=doc['links']; changed=[]
for c in CITIES:
 for s in SERV:
  k=f'{c}|{s}'
  if k not in L: continue
  base=L[k][0]
  vals=[]
  for isp in ('中国电信','中国联通','中国移动'):
   kk=f'{c}|{s}|{isp}'
   if kk in L: vals.append(L[kk][0])
  if len(vals)<2: continue
  med=statistics.median(vals)
  for isp in ('中国电信','中国联通','中国移动'):
   kk=f'{c}|{s}|{isp}'
   if kk not in L: continue
   v=L[kk][0]
   if v > med*2.6 or v < med*0.38:
    changed.append((kk,v,round(med,1),round(base,1)))
    L[kk][0]=round(med,1); L[kk][1]=0.0; L[kk][2]=0.01
  # 广电跟随移动
  kg=f'{c}|{s}|中国广电'; km=f'{c}|{s}|中国移动'
  if kg in L and km in L: L[kg]=L[km][:]
save(doc,P)
print('changed',len(changed))
for x in changed: print(x)
print('rows',len(L))
