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
            print('W',T[t]['id'],T[t]['name'],'|',f[:110].replace('\n',' '))
for n in ['柳まい','やなわらばー','Anly','Foi','ゆりっぺ','小山卓治']:
    r=K.attempt(K.get,'https://www.wikidata.org/w/api.php',{'action':'wbsearchentities','search':n,'language':'ja','format':'json','limit':5},default={})
    print('D',n,[(x['id'],x.get('label'),x.get('description')) for x in r.get('search',[])])
    r=K.attempt(K.get,'https://musicbrainz.org/ws/2/artist',{'query':f'artist:"{n}"','fmt':'json','limit':5},default={})
    print('M',n,[(x['id'],x['name'],x.get('disambiguation'),x.get('country'),x.get('score')) for x in r.get('artists',[])])
    r=K.attempt(K.get,'https://itunes.apple.com/search',{'term':n,'entity':'album','attribute':'artistTerm','country':'jp','lang':'ja_jp','limit':60},default={})
    h={}
    for x in r.get('results',[]): h.setdefault((x['artistName'],x.get('artistId')),[]).append(x['releaseDate'][:4]+' '+x['collectionName'])
    print('I',n,{f'{k}':v[:5] for k,v in list(h.items())[:8]})
