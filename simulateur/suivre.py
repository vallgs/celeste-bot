"""suivre.py <salle> [secondes] : trouve, depuis le point de reapparition, des touches qui suivent de pres le trajet de la communaute (Farewell),
les rend plus tolerantes, puis les verifie dans la copie du jeu -> essais/parcours_w_<salle>.json"""
import sys,os,json,subprocess,fcntl,math,re,shutil; from concurrent.futures import ThreadPoolExecutor
R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur",R+"/essais"]; os.chdir(R); os.environ.setdefault("COPIES","1")
import cartes,monde as M; from trouver import mouvements
MODE={"StNormal":0,"StClimb":1,"StDash":2,"StLaunch":3,"StStarFly":4,"StDreamDash":5,"StBoost":6,"StRedDash":7,"StHitSquash":8,"StSwim":9,"StSummitLaunch":10,"StPickup":11,"StFlingBird":12}
nom=sys.argv[1]; sec=float(sys.argv[2]) if len(sys.argv)>2 else 40; cfg=json.load(open(f"essais/parcours_w_{nom}.cfg")); NP=int(os.environ.get("BRAS",3)); tous=cfg.get("tous",{})
im=json.load(open("essais/brut_9N3.json")); K=json.load(open("essais/tas_9N3.json"))["touches"]; salle=cfg["salle"]; suite=next(e for e in cfg["etapes"] if e[0]==">")[1:]; dep=cfg["depart"]
def GRANDE(f):      # la derniere salle a trop de meduses et de blocs de lune pour la version courante
    L=[l.split() for l in open(f) if l.startswith("objet")]; return "_x" if sum(l[1]==str(M.T["MEDUSE"]) for l in L)>4 or len({l[6] for l in L if l[1]==str(M.T["LUNE"])})>24 else ""
def huit(k):
    o=[]
    for x in k:
        if x[0].isdigit() or x[0]=="-": v=round(float(x)/45)%8; o+=[["U"],["U","R"],["R"],["D","R"],["D"],["D","L"],["L"],["U","L"]][v]
        elif len(x)==1 and x!="F": o.append(x)
    return sorted(set(o))
P=[]; i=0
while i<len(im):
    j=i
    while j<len(im) and im[j]["salle"]==im[i]["salle"]: j+=1
    if im[i]["salle"]==salle and j<len(im) and im[j]["salle"]==suite: P.append((i,j))
    i=j
if not P: sys.exit(f"{salle} -> {suite} : pas dans le trajet")
i0,i1=P[0]
while im[i0]["mode"]!="StNormal" and i0<i1-5 or (im[i0]["x"],im[i0]["y"])==(im[i0+1]["x"],im[i0+1]["y"]) and i0<i1-20: i0+=1      # le passage d'ecran
n=max((k for k in range(i0,min(i0+75,i1-20)) if all((im[k-u]["x"],im[k-u]["y"])==(im[k]["x"],im[k]["y"]) for u in range(1,9) if k-u>=i0) and k-i0>=8 and im[k]["mode"]=="StNormal"),default=i0); i0=n      # l'image reste figee pendant le changement de salle
B=M.bits([(1,huit(k)) for k in K[i0-1:i1+12]]); tenue=bool(cfg.get("apport")); L=[]
for n,i in enumerate(range(i0,i1+3)):
    z=im[i]
    if z["mode"]=="StPickup": tenue=True
    elif tenue and "G" not in K[min(i+1,len(K)-1)]: tenue=False
    if z["salle"]!=salle and n: break
    L.append("%.4f %.4f %.3f %.3f %d %d %d %d"%(z["x"],z["y"],z["vx"],z["vy"],z["dashs"],MODE.get(z["mode"],0),int(tenue),B[n+3]))
def ralentir(L):      # au-dela de 370 pixels par seconde on ne suivra jamais : on etire le trajet dans le temps
    o=[L[0]]
    for q,l in zip(L,L[1:]):
        a,b=q.split(),l.split(); dx=float(b[0])-float(a[0]); n=math.ceil(abs(dx)/4.5) if abs(dx)>6.2 else 1
        for k in range(1,n): f=k/n; o.append("%.4f %.4f %.3f %.3f %s %s %s %d"%(float(a[0])+dx*f,float(a[1])+(float(b[1])-float(a[1]))*f,float(a[2])/n,float(a[3])/n,a[4],a[5],a[6],int(a[7])&127))
        o.append(l if n==1 else "%s %s %.3f %.3f %s %s %s %s"%(b[0],b[1],float(b[2])/n,float(b[3])/n,b[4],b[5],b[6],b[7]))
    return o
DT=json.load(open("essais/detours.json")) if os.path.exists("essais/detours.json") and not cfg.get("apport") else {}      # la ou la communaute passe trop vite pour nous : {salle: [[de, a, [[x,y,images],...]],...]}
for d0,d1,pts in reversed(DT.get(nom,[])):
    pres=lambda p:min(range(len(L)),key=lambda i:abs(float(L[i].split()[0])-p[0])+abs(float(L[i].split()[1])-p[1]))      # un endroit plutot qu'un numero d'image
    d0=pres(d0) if isinstance(d0,list) else d0; d1=pres(d1) if isinstance(d1,list) else d1
    x,y=map(float,L[d0].split()[:2]); da=L[d0].split()[4]; N=[]
    for p in pts:
        X,Y,n=p[:3]; da=str(p[3]) if len(p)>3 else da; ten=p[4] if len(p)>4 else 0; et=p[5] if len(p)>5 else 0
        for k in range(1,n+1): N.append("%.4f %.4f %.3f %.3f %s %d %d %d"%(x+(X-x)*k/n,y+(Y-y)*k/n,(X-x)/n*60,(Y-y)/n*60,da,et,ten,64*ten+(1 if X>x+3 else 2 if X<x-3 else 0)))
        x,y=X,Y
    L[d0+1:d1 if d1 is not None else len(L)]=N
L=ralentir(L); but=cfg.get("but")      # but : [x,y,l,h,{"sol":1}] = s'arreter dans cette zone ; puis : touches a ajouter ensuite, a la main
if but: n=next(i for i,l in enumerate(L) if but[0]<=float(l.split()[0])<=but[0]+but[2] and but[1]<=float(l.split()[1])<=but[1]+but[3]+8); L=L[:n+1]
D=f"essais/suivre_{nom}"; os.makedirs(D,exist_ok=True); open(D+"/trace.txt","w").write("\n".join(L)+"\n")
M.APPORT={salle:cfg['apport']} if cfg.get('apport') else {}; M.EXACT={salle:cfg['exact']} if cfg.get('exact') else {}; M.LUNE0=cfg.get('lune'); M.TENIR=cfg.get('tenir',0); M.DECALE=int(cfg.get('decale',0)); M.ATT[salle]=int(os.environ.get('ATTENTE',cfg.get('attente',0))); cfg['attente']=M.ATT[salle]
w,inc=M.monde(cfg["carte"],salle,suite,dep,int(tous.get("dashs",1)),0,0,sortie=D+"/monde.txt",**({"but":but} if but else {})); print(nom,"trace",len(L),"images, depart",dep,"entree",L[0][:40],"ignores",sorted(inc-{"player","strawberry","checkpoint"}),flush=True)
verrou=open(os.environ.get("VERROU","/tmp/celeste_calcul.verrou"),"w"); fcntl.flock(verrou,fcntl.LOCK_EX)
def un(g):
    s=f"{D}/{g}.sol"
    if os.path.exists(s): os.remove(s)
    r=subprocess.run(["simulateur/suivre"+GRANDE(w),w,D+"/trace.txt",str(g+int(os.environ.get("GRAINE",1))*10),str(sec),s],capture_output=True,text=True).stdout.strip(); return r,s
with ThreadPoolExecutor(NP) as T: r=list(T.map(un,range(NP)))
for x,_ in r: print("  ",x,flush=True)
S=sorted([(float(re.search(r"solidite ([\d.-]+)",x).group(1)),s) for x,s in r if x.startswith("GAGNE")],reverse=True)
if not S: print(nom,"RATE",flush=True); sys.exit(1)
S=(S*NP)[:NP]
def dur(i):
    c=f"{D}/{i}.dur"; shutil.copy(S[i][1],c); x=subprocess.run(["simulateur/chercher"+(GRANDE(w) or "_g"),w,"-",str(i),str(max(15,sec*.5)),c,"-1"],capture_output=True,text=True).stdout; m=re.search(r"-> ([\d.]+)",x); return (float(m.group(1)) if m else S[i][0],c if m else S[i][1])
with ThreadPoolExecutor(NP) as T: S2=sorted(T.map(dur,range(NP)),reverse=True)
print("  renforce",[a for a,_ in S],"->",[a for a,_ in S2],flush=True)
import bot; v=open("/tmp/copie1.verrou","w"); fcntl.flock(v,fcntl.LOCK_EX); Q=bot.Equipe(); fait=set()
FILE=S2+S
for so,f in FILE:
    t=open(f).read(); 
    if t in fait: continue
    fait.add(t); m=mouvements([int(x) for x in t.split()]); d,av=M.prelude(cfg["chapitre"],{"salle":salle,"depart":dep,"froid":0,"retry":1,"attente":cfg.get("attente",0)}); (d,av)=(lambda x:(x[0],x[1]+[(n,list(t)) for n,t in cfg["avant"]]))(M.prelude(cfg["chapitre"],{"salle":cfg["salle_base"],"depart":cfg["base"],"froid":0,"retry":1})) if cfg.get("avant") else (d,av); m+=[(n,list(t)) for n,t in cfg.get("puis",[])]; J=Q.essayer(d,av,m+[(20,m[-1][1])]); j=next((i for i,z in enumerate(J) if z["salle"]==suite),None); mo=next((i for i,z in enumerate(J) if z["mort"]),None)
    if j is not None and (mo is None or mo>j):
        a=J[min(j+5,len(J)-1)]; json.dump({"0":{"etape":">"+suite,"salle":salle,"depart":dep,"froid":0,"m":m,"arrivee":[a["x"],a["y"],a["noyau"]],"dit":f"solidite {so}, {sum(n for n,_ in m)} images"}},open(f"essais/parcours_w_{nom}.json","w")); print(nom,"VALIDE",so,sum(n for n,_ in m),"images",flush=True); sys.exit(0)
    i=next((i for i,z in enumerate(J) if z["mode"]=="StDummy" and all(x["mode"]=="StDummy" for x in J[i:i+15])),None)
    if i is not None and (mo is None or i<mo):      # une scene part toute seule : on note le chemin qui y mene, elle sera passee avant d'essayer
        l=[]; r=i+1; FS="simulateur/scenes.json"; Z=json.load(open(FS)) if os.path.exists(FS) else {}; cle=cfg["chapitre"]+"|"+salle+"|%d,%d"%tuple(dep)
        for n,t2 in m:
            if r<=0: break
            l.append([min(n,r),list(t2)]); r-=n
        if cle not in Z: Z[cle]=l+[[60,[]]]; json.dump(Z,open(FS,"w")); print("   SCENE notee",cle,i,round(J[i]["x"]),round(J[i]["y"]),flush=True); fait.discard(t); FILE.append((so,f)); continue
    k=mo if mo is not None else -1; print("   pas valide : mort",mo,round(J[k]["x"]),round(J[k]["y"]),J[k]["salle"],flush=True)
print(nom,"RATE dans le jeu"); sys.exit(1)
