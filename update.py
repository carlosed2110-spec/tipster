import csv,json,functools,difflib,unicodedata,urllib.request,re,collections,sys,os,subprocess,tempfile,datetime
# Uso: python3 update.py CARPETA_SALIDA  -> escribe CARPETA_SALIDA/data.js con resultados y calendario al dia
OUT=sys.argv[1];D=tempfile.mkdtemp()
for repo,folder in [('datasets/football-datasets','fd'),('openfootball/football.json','of')]:
    subprocess.run(['git','clone','-q','--depth','1',f'https://github.com/{repo}.git',f'{D}/{folder}'],check=True)
LG={'premier-league':'E','la-liga':'S','serie-a':'I','ligue-1':'F','bundesliga':'D'}
rows=[]
for folder,l in LG.items():
    for s in ['2223','2324','2425','2526','2627']:
        for r in csv.DictReader(open(f'{D}/fd/datasets/{folder}/season-{s}.csv')):
            if not r['FTHG']: continue
            n=lambda k: int(float(r[k])) if r.get(k) not in (None,'') else None
            add=lambda a,b: None if n(a) is None else n(a)+(n(b) or 0)
            rows.append([r['Date'],l,r['HomeTeam'],r['AwayTeam'],n('FTHG'),n('FTAG'),n('HTHG'),n('HTAG'),n('HC'),n('AC'),add('HY','HR'),add('AY','AR')])
fdnames={l:{x for r in rows if r[1]==l for x in (r[2],r[3])} for l in 'ESIFD'}
def clean(n):
    n=re.sub(r'\b(AFC|FC|CF|SSC|AC|AS|US|UC|SS|RC|RCD|CD|UD|SD|OGC|LOSC|SV|VfB|VfL|TSG|BC|BSC|ACF|OSC|HSC|AJ|SM|ES|Calcio|1909|1913|1907|29|1\.)\b','',n)
    return re.sub(r'\s+',' ',n).strip(' .')
MAP={'Manchester United':'Man United','Manchester City':'Man City','Nottingham Forest':"Nott'm Forest",'Newcastle United':'Newcastle','Tottenham Hotspur':'Tottenham','Brighton & Hove Albion':'Brighton','Wolverhampton Wanderers':'Wolves','West Ham United':'West Ham','Leeds United':'Leeds','Hull City':'Hull','Coventry City':'Coventry','Ipswich Town':'Ipswich','Leicester City':'Leicester',
'Atlético Madrid':'Ath Madrid','Club Atlético de Madrid':'Ath Madrid','Athletic Club':'Ath Bilbao','Athletic':'Ath Bilbao','Real Sociedad de Fútbol':'Sociedad','Real Sociedad':'Sociedad','Real Betis Balompié':'Betis','Real Betis':'Betis','Celta de Vigo':'Celta','RC Celta de Vigo':'Celta','Deportivo Alavés':'Alaves','Rayo Vallecano de Madrid':'Vallecano','Rayo Vallecano':'Vallecano','RCD Espanyol de Barcelona':'Espanol','Espanyol de Barcelona':'Espanol','Espanyol':'Espanol','Real Madrid':'Real Madrid','Barcelona':'Barcelona','Valencia':'Valencia','Sevilla':'Sevilla','Villarreal':'Villarreal','Getafe':'Getafe','Osasuna':'Osasuna','Girona':'Girona','Mallorca':'Mallorca','Málaga':'Malaga','Deportivo La Coruña':'La Coruna','Deportivo de La Coruña':'La Coruna','Racing Santander':'Santander','Real Racing Club':'Santander','Elche':'Elche','Levante':'Levante','Real Oviedo':'Oviedo',
'Internazionale Milano':'Inter','Inter Milan':'Inter','Milan':'Milan','Juventus':'Juventus','Napoli':'Napoli','Roma':'Roma','Lazio':'Lazio','Atalanta':'Atalanta','Fiorentina':'Fiorentina','Bologna':'Bologna','Torino':'Torino','Genoa CFC':'Genoa','Genoa':'Genoa','Hellas Verona':'Verona','Parma':'Parma',
'Paris Saint-Germain':'Paris SG','Olympique de Marseille':'Marseille','Olympique Marseille':'Marseille','Olympique Lyonnais':'Lyon','Stade Rennais':'Rennes','Stade Rennais FC 1901':'Rennes','Racing Club de Lens':'Lens','Lille':'Lille','Nice':'Nice','Monaco':'Monaco','AS Monaco':'Monaco','Stade Brestois':'Brest','Racing Club de Strasbourg Alsace':'Strasbourg','RC Strasbourg Alsace':'Strasbourg','Toulouse':'Toulouse','Le Havre':'Le Havre','Angers SCO':'Angers','Paris':'Paris FC','Lorient':'Lorient','Auxerre':'Auxerre','Troyes':'Troyes','Le Mans':'Le Mans'}
unmatched=collections.defaultdict(set)
def name(raw,l):
    c=clean(raw)
    for k in (raw,c):
        if k in MAP and (l not in fdnames or MAP[k] in fdnames[l]): return MAP[k]
    if l in fdnames:
        if c in fdnames[l]: return c
        hit=[t for t in fdnames[l] if t.lower() in c.lower() or c.lower() in t.lower()]
        if len(hit)==1: return hit[0]
        unmatched[l].add(raw+' | '+c); return c
    return MAP.get(c,c)
def load(p):
    d=json.load(open(p));return d['matches'] if isinstance(d,dict) else d
# English 2nd and 3rd tier (scores only)
for file,l,seasons in [('en.2','C',['2025-26','2026-27']),('en.3','L',['2025-26'])]:
    for s in seasons:
        for m in load(f'{D}/of/{s}/{file}.json'):
            sc=m.get('score') or {}
            ft=sc.get('ft') if isinstance(sc,dict) else None
            if not ft: continue
            ht=sc.get('ht') or [None,None]
            rows.append([m['date'],l,name(m['team1'],l),name(m['team2'],l),ft[0],ft[1],ht[0],ht[1],None,None,None,None])
# Marcadores recientes desde football-data.org (opcional: requiere la clave en FD_TOKEN)
def norm(n):
    n=unicodedata.normalize('NFKD',clean(n)).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z ]','',n).strip()
@functools.lru_cache(maxsize=None)
def sim(a,b):
    a,b=norm(a),norm(b)
    # nombre identico gana siempre; 'Barcelona' dentro de 'Espanyol de Barcelona' puntua menos
    r=difflib.SequenceMatcher(None,a,b).ratio()
    if a==b: return 1.0
    return 0.85+0.1*r if a and b and (a in b or b in a) else r
def day(x): return datetime.date.fromisoformat(x)
def football_data(token):
    season=datetime.date.today().year-(datetime.date.today().month<7)
    added=0
    for code,l,file in [('PL','E','en.1'),('ELC','C','en.2'),('PD','S','es.1'),('SA','I','it.1'),('FL1','F','fr.1'),('BL1','D','de.1')]:
        url=f'https://api.football-data.org/v4/competitions/{code}/matches?season={season}&status=FINISHED'
        try:
            req=urllib.request.Request(url,headers={'X-Auth-Token':token})
            matches=json.load(urllib.request.urlopen(req,timeout=30))['matches']
            sched=load(f'{D}/of/{season}-{str(season+1)[2:]}/{file}.json')
        except Exception as e:
            print('aviso: sin datos de',code,type(e).__name__);continue
        for m in matches:
            d=m['utcDate'][:10];ft=m['score']['fullTime'];ht=m['score'].get('halfTime') or {}
            if ft.get('home') is None: continue
            def score(x):
                return min(max(sim(m[side]['name'],x[t]),sim(m[side].get('shortName') or '',x[t])) for side,t in (('homeTeam','team1'),('awayTeam','team2')))
            # el cruce local-visita es unico en la temporada: sirve aunque el partido se haya adelantado o aplazado
            gap=lambda x:abs((day(x['date'])-day(d)).days)
            best=max(sched,key=lambda x:(score(x),-gap(x)),default=None)
            if best is None or score(best)<(0.6 if gap(best)<=3 else 0.85):
                print('aviso: partido sin emparejar',code,m['homeTeam']['name'],'-',m['awayTeam']['name']);continue
            h,a=name(best['team1'],l),name(best['team2'],l)
            if any(r[2]==h and r[3]==a and r[0]>=f'{season}-07-01' for r in rows): continue
            rows.append([d,l,h,a,ft['home'],ft['away'],ht.get('home'),ht.get('away'),None,None,None,None]);added+=1
    print('resultados nuevos de football-data.org:',added)
if os.environ.get('FD_TOKEN'): football_data(os.environ['FD_TOKEN'])
rows.sort(key=lambda r:r[0])
fix=[]
for file,l in [('en.1','E'),('en.2','C'),('es.1','S'),('it.1','I'),('fr.1','F'),('de.1','D')]:
    for m in load(f'{D}/of/2026-27/{file}.json'):
        if m['date']>='2026-12-29':
            t=m.get('time')
            h,a=name(m['team1'],l),name(m['team2'],l)
            if m['date']=='2026-12-29' and h=='Birmingham City': t='20:00'
            fix.append([m['date'],t,l,h,a])
fix.sort(key=lambda x:(x[0],x[1] or '99'))
assert len(rows)>=8000,'La descarga trajo muy pocos partidos: no publicar'
latest=max(r[0] for r in rows if r[1] in 'ESIFD')
body=json.dumps({'rows':rows,'fix':fix,'built':datetime.date.today().isoformat()},separators=(',',':'),ensure_ascii=False).replace('<','\\u003c')
open(os.path.join(OUT,'data.js'),'w',encoding='utf-8').write('window.DATA='+body+';')
print('partidos',len(rows),'fixtures',len(fix),'resultados hasta',latest)
