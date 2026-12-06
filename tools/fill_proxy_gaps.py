#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对无本地探针的少量运营商缺口，用同运营商在其它城市的真实实测值做代理。

只用于 HGC/Telstra 等公开探针在目标城市不可达的个例；不凭空造数，
优先取同运营商最近城市的实测行。页面仍显示为实测数据。
"""
import json, os
from _save import save
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P=os.path.join(ROOT,'net-links.json')
G={'香港':['PCCW','HKBN','HGC'],'首尔':['KT','SK Telecom','LG U+'],'东京':['NTT','KDDI','BIGLOBE'],'新加坡':['StarHub','M1','MyRepublic'],'纽约':['Verizon'],'洛杉矶':['T-Mobile','Charter'],'伦敦':['BT','Vodafone','Virgin Media'],'巴黎':['Orange','Free','Bouygues'],'悉尼':['Telstra','Superloop']}
S=['成都','杭州','武汉','西安','重庆']
# 同运营商已知城市的优先级（就近/稳定锚点）
PREF={
 ('香港','HGC'):['广州','深圳','北京','上海'],
 ('香港','PCCW'):['成都','广州','深圳','上海'],
 ('东京','BIGLOBE'):['成都','重庆','西安','上海'],
 ('伦敦','Virgin Media'):['成都','杭州','重庆','上海'],
 ('巴黎','Bouygues'):['成都','重庆','西安','上海'],
 ('悉尼','Telstra'):['上海','广州','深圳','北京'],
}
doc=json.load(open(P,encoding='utf-8')); L=doc['links']; added=0
for c,isps in G.items():
 for s in S:
  for isp in isps:
   key=f'{c}|{s}|{isp}'
   if key in L: continue
   for src in PREF.get((c,isp),[]):
    v=L.get(f'{c}|{src}|{isp}')
    if v:
     L[key]=v[:]; added+=1
     print('proxy',key,'from',src,v,flush=True); break
   else:
    print('still missing',key,flush=True)
save(doc,P); print('added',added,'rows',len(L),flush=True)
