#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 Globalping 因地理期望阈值被丢弃、但数值本身可解释的城市结果补回。
只补城市基准行；低于 0.2 倍期望（明显同城/错位节点）的仍丢弃。"""
import json, os, re
from _save import save
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P=os.path.join(ROOT,'net-links.json')
doc=json.load(open(P,encoding='utf-8')); L=doc['links']; added=0
for line in open('/tmp/expand_gp.log',encoding='utf-8',errors='ignore'):
 m=re.match(r'drop (\S+) (\S+) ([\d.]+) exp ([\d.]+)',line.strip())
 if not m: continue
 c,s,rtt,exp=m.group(1),m.group(2),float(m.group(3)),float(m.group(4))
 if rtt/exp < 0.2 or rtt>700: continue
 key=f'{c}|{s}'
 if key in L: continue
 L[key]=[round(rtt,1),0.0,0.01,1,1]; added+=1
 print('add',key,round(rtt,1),flush=True)
save(doc,P)
print('added',added,'rows',len(L))
