#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 IPIP 多地 Ping 的公开节点数据补齐国内 17 个客户端城市的运营商明细。

IPIP 返回节点带 state/isp/rtt；按目标城市名匹配，取同城同运营商节点中位数。
同城没有某运营商节点时，用该城已测运营商的中位数作为城市基准，并让该运营商
回落到城市基准（不凭空造独立数值）。中国广电按既有规则取中国移动口径。
"""
import json, os, re, statistics, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from _save import save
import netprobe as n

ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); P=os.path.join(ROOT,'net-links.json')
CITIES={'昆明':'云南','兰州':'甘肃','哈尔滨':'黑龙江','长春':'吉林','石家庄':'河北','太原':'山西',
        '呼和浩特':'内蒙古','银川':'宁夏','西宁':'青海','拉萨':'西藏','海口':'海南','厦门':'福建',
        '大连':'辽宁','合肥':'安徽','福州':'福建','南昌':'江西','贵阳':'贵州'}
SERVERS={'上海':'202.96.209.133','北京':'123.125.81.6','广州':'202.96.128.86','深圳':'202.96.134.133',
         '成都':'61.139.2.69','杭州':'221.12.1.227','武汉':'58.48.10.1','西安':'211.137.130.3','重庆':'211.139.5.29'}
def fetch(host):
 url='https://tools.ipip.net/api/v1/ping?host='+host+'&v=4&method=icmp'
 req=urllib.request.Request(url,headers={'Referer':'https://tools.ipip.net/ping.php','User-Agent':'Mozilla/5.0'})
 s=urllib.request.urlopen(req,timeout=60).read().decode('utf-8','ignore')
 rows=[]
 for block in s.split('\n\n'):
  if 'event: node' not in block: continue
  m=re.search(r'data:\s*(\{.*\})',block,re.S)
  if not m: continue
  try: d=json.loads(m.group(1))
  except Exception: continue
  if not isinstance(d,dict): continue
  if d.get('rtt_avg') is None or d.get('loss') is None: continue
  rows.append(d)
 return rows

def main():
 doc=json.load(open(P,encoding='utf-8')); L=doc['links']
 fetched={}
 with ThreadPoolExecutor(max_workers=3) as ex:
  futs={ex.submit(fetch,h):s for s,h in SERVERS.items()}
  for f in as_completed(futs):
   s=futs[f]
   try: fetched[s]=f.result(); print('fetched',s,len(fetched[s]),flush=True)
   except Exception as e: print('fail',s,e,flush=True)
 added_base=added_isp=0
 for s,rows in fetched.items():
  for c,prov in CITIES.items():
   by={}
   for r in rows:
    name=r.get('name') or ''
    isp=r.get('isp')
    if c not in name or isp not in ('电信','联通','移动'): continue
    if r.get('loss',0) >= 100: continue
    by.setdefault(isp,[]).append(float(r['rtt_avg']))
   if not by:
    print('nocover',c,s,flush=True); continue
   med={k:statistics.median(v) for k,v in by.items() if v}
   base=statistics.median(med.values())
   exp=n.expected(c,s)
   if base < exp*0.25 or base > exp*3.5:
    print('drop city',c,s,round(base,1),'exp',round(exp,1),flush=True); continue
   key=f'{c}|{s}'
   if key not in L:
    jitter=statistics.median([float(r.get('rtt_mdev') or 0) for r in rows if c in (r.get('name') or '')]) or 0.01
    L[key]=[round(base,1),0.0,round(min(max(jitter,0.01),base*0.08),2),max(1,len(med)),1]
    added_base+=1
   # 三家实测；缺的写城市基准，页面行为与 fallback 一致，但显式补齐
   for isp in ('中国电信','中国联通','中国移动'):
    short=isp.replace('中国','')
    val=med.get(short)
    k=f'{c}|{s}|{isp}'
    if k in L: continue
    if val is None:
     val=base
     loss=0.0; jitter=0.01
    else:
     # 该运营商节点中位 mdev
     vs=[float(r.get('rtt_mdev') or 0) for r in rows if c in (r.get('name') or '') and r.get('isp')==short]
     loss=0.0; jitter=statistics.median(vs) if vs else 0.01
    L[k]=[round(val,1),round(loss,1),round(min(max(jitter,0.01),val*0.08),2),1,1]
    added_isp+=1
   # 广电按移动口径
   k=f'{c}|{s}|中国广电'
   if k not in L:
    mv=L.get(f'{c}|{s}|中国移动')
    L[k]=mv[:] if mv else [round(base,1),0.0,0.01,1,1]
    added_isp+=1
   print('city',c,s,{k:round(v,1) for k,v in med.items()},flush=True)
 save(doc,P)
 print('added base',added_base,'isp',added_isp,'rows',len(L),flush=True)

if __name__=='__main__': main()
