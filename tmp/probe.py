import sys,re,json,urllib.parse; sys.path.insert(0,'scripts')
import collect as K
from common import *
A=load_artists(); T={}
for a in A:
    u=next((l['url'] for l in a['links'] if l['type']=='wikipedia' and 'ja.wikipedia' in l['url']),None)
    if u: T[urllib.parse.unquote(u.rsplit('/wiki/',1)[1]).replace('_',' ')]=a
ks=list(T)
for i in range(0,len(ks),20):
    for t,x in (K.attempt(K.wikipedia_intros,ks[i:i+20],default={})).items():
        if t in T:
            y=re.sub(r"[（(][^（()）]*[）)]","",re.sub(r"[（(][^（()）]*[）)]","",x)); f=re.split(r"。|\n",y.strip())[0].split('は、',1)[-1]
            print('W',T[t]['id'],T[t]['name'],'|',f[:130].replace('\n',' '))
q=[a['qid'] for a in A if a.get('qid')]; n={a.get('qid'):a for a in A}
for i in range(0,len(q),50):
    r=K.attempt(K.get,'https://www.wikidata.org/w/api.php',{'action':'wbgetentities','ids':'|'.join(q[i:i+50]),'props':'sitelinks','format':'json'},default={})
    for k,e in r.get('entities',{}).items():
        if k in n: print('F',n[k]['id'],n[k]['name'],len(e.get('sitelinks',{})))
