"""etapes.py <carte> <chapitre> <salles.json> <guide.json> <traj> <salle> <fin|-1> <etapes.json> [secondes] : une salle dure, morceau par morceau.
etapes.json : [[x,y,largeur,hauteur,{"froid":0/1}], ...] des endroits ou passer. A chaque etape : 4 recherches depuis le debut deja trouve, on renforce, on garde le plus tolerant.
Puis verification dans le jeu -> essais/bis_<traj>_<salle>.json"""
import os,sys,json,subprocess,re,shutil; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
from concurrent.futures import ThreadPoolExecutor
from trouver import mouvements,preparer; from monde import prelude,bits
carte,ch,fz,fg,traj,k,fin,fe=sys.argv[1:9]; sec=int(sys.argv[9]) if len(sys.argv)>9 else 45; NP=int(os.environ.get("BRAS",4)); G0=int(os.environ.get("GRAINE",1))
Z=json.load(open(fz)); G=json.load(open(fg)); p=Z[k]; c9=ch.startswith("9"); E="auto" if fe=="auto" else json.load(open(fe))[k] if os.path.exists(fe) else json.loads(fe); D=f"essais/etapes_{traj}_{k}"; os.makedirs(D,exist_ok=True)
def grande(f):     # plus de 14 blocs mobiles ou 40 cristaux : la version « grande » du chercheur
    import monde as Mo; t=[int(l.split()[1]) for l in open(f) if l.startswith("objet")]; N=[Mo.T[x] for x in ("BOUNCE","ZIP","ECHANGE","ETOILE","CHUTE","MOTEUR","GRILLE","KEVIN")]; M=[Mo.T[x] for x in ("REFILL","REFILL2","PLUME","BULLE","BUMPER")]; 
    if len({l.split()[6] for l in open(f) if l.startswith('objet %d '%Mo.T['LUNE'])})>12: return True
    return sum(x in N for x in t)>14 or sum(x in M for x in t)>40 or sum(x==Mo.T["TOGGLE"] for x in t)>40
def enorme(f):      # plus de 4 meduses ou de 24 groupes de blocs de lune (la derniere salle de Farewell)
    import monde as Mo; L=[l.split() for l in open(f) if l.startswith("objet")]; return sum(l[1]==str(Mo.T["MEDUSE"]) for l in L)>4 or len({l[6] for l in L if l[1]==str(Mo.T["LUNE"])})>24
def variante(f):      # le double malefique du chapitre 2 a aussi sa version (elle retient le passe de Madeline)
    import monde as Mo; return "_d" if any(l.startswith("objet %d "%Mo.T["RIVALE"]) for l in open(f)) else "_x" if enorme(f) else "_g" if grande(f) else ""
def run(*a): return subprocess.run(["simulateur/chercher"+variante(a[0]),*map(str,a)],capture_output=True,text=True).stdout.strip().split("\n")[-1]
def lot(f,L):
    with ThreadPoolExecutor(NP) as T: return list(T.map(f,L))
import fcntl; vc=open(os.environ.get("VERROU","/tmp/celeste_calcul.verrou"),"w"); fcntl.flock(vc,fcntl.LOCK_EX)     # une seule recherche a la fois : le Mac reste frais
debut=os.environ.get("DEBUT")
if E=="auto":     # la ou la trace recharge son dash (sol ou cristal), au moins ESPACE images entre deux
    im=[z for z in json.load(open(f"essais/tas_{traj}.json"))["im"] if z[2]==k.split("_")[0]]; E=[]; der=0; esp=int(os.environ.get("ESPACE",70))
    import math
    if "_" in k: i0=min(range(len(im)),key=lambda i:math.dist(im[i][:2],p["depart"])); b=p.get("but"); i1=min(range(i0,len(im)),key=lambda i:math.dist((im[i][0],im[i][1]-5),(b[0]+b[2]/2,b[1]+b[3]/2))) if b else len(im); im=im[i0:i1+30]     # un morceau de salle
    for i in range(1,len(im)-25):
        if im[i][3]=="StBoost" and im[i-1][3]!="StBoost" and i-der>=esp//2: E.append([round(im[i][0])-15,round(im[i][1])-20,30,30,{"bulle":1}]); der=i     # elle entre dans une bulle
        elif im[i][4]>im[i-1][4] and i-der>=esp: E.append([round(im[i][0])-15,round(im[i][1])-20,30,30,{"dashs":1}]); der=i
    import cartes,math; L=[(next(i for i,z in enumerate(im) if abs(z[0]-e[0]-15)<1.1 and abs(z[1]-e[1]-20)<1.1),e) for e in E]
    for o in cartes.lire_carte(carte)[k.split("_")[0]].objets:      # tous les boutons, dans l'ordre de la trace
        if o["nom"]=="touchSwitch": i=min(range(len(im)),key=lambda i:math.dist((im[i][0],im[i][1]-6),(o["x"],o["y"]))); L=[(j,e) for j,e in L if abs(j-i)>25 or e[2]==29]+[(i,[o["x"]-14,o["y"]-14,29,29,{"dashs":min(1,im[i][4])}])]
    E=[e for _,e in sorted(L,key=lambda v:v[0])]
    print("etapes",E,flush=True)
def signature(n): return json.dumps([E[:n+1],p["depart"],p.get("attente",0)])
for n,e in enumerate(E+[None]):
    fp=f"{D}/{n}.reserve.json"      # les etapes deja reussies (memes consignes) sont gardees : une relance repart de la
    if e and os.path.exists(fp) and os.environ.get("REPRISE")!="0":
        r=json.load(open(fp))
        if r["sig"]==signature(n) and r["l"]: d=[tuple(x) for x in r["l"]]; j=G0%len(d); d=d[j:]+d[:j]; debut=d[0][1]; print(f"etape {n} : reprise ({len(d)} variantes)",flush=True); continue
    q=dict(p); f_=int(fin)
    if e: q["but"]=e[:4]; f_=(e[4] if len(e)>4 else {}).get("froid",-1)
    q.pop("fin",None)
    if p.get("devant"):      # tres longue salle : on ne simule que ce qui est derriere elle et un peu devant le but en cours
        pts=[p.get("exact") or p["depart"]]+[[x[0]+x[2]/2,x[1]+x[3]/2] for x in E[:n+1]]; m_=p["devant"]; X0,Y0=min(u[0] for u in pts)-m_,min(u[1] for u in pts)-m_; q["fenetre"]=[X0,Y0,max(u[0] for u in pts)+m_-X0,max(u[1] for u in pts)+m_-Y0]
    if f_>=0: q["fin"]=f_
    kk=k+"_e"; alts=(d if n and "d" in globals() and d else [(0,debut)]); d=[]
    for tour,(_,debut) in enumerate(alts[:4]):      # si l'etape bloque, on repart d'une autre variante de l'etape d'avant
        w,g,inc=preparer(carte,{**Z,kk:q},G,{},kk,traj,int(p.get("sans",c9)),int(p.get("dashs",2 if c9 else 1)),{"elan":int(p.get("elan",30))})
        if e: s=open(w).read(); o=e[4] if len(e)>4 else {}; s=re.sub(r"(objet 26 \S+ \S+ \S+ \S+) \S+ \S+ \S+ 0",rf"\1 {-o.get('vitesse',0)} {o.get('bulle',0) or (7 if o.get('monte') else 0) or (2 if o.get('accroche') else 0) or (3 if o.get('sol') else 0) or (6 if o.get('boite') else 0) or (10+o['kevin'] if 'kevin' in o else 0)} {o.get('dashs',0)+10*o.get('boutons',0)} {'1 1 0' if o.get('meduse') else '0'}",s); open(w,"w").write(s)
        elif p.get("flotte"): s=open(w).read(); s=re.sub(r"(objet 26 \S+ \S+ \S+ \S+) \S+ \S+ \S+",r"\1 0 3 0",s); open(w,"w").write(s)      # une plateforme qui flotte : etre posee dessus suffit
        elif p.get("sol"): s=open(w).read(); s=re.sub(r"(objet 26 \S+ \S+ \S+ \S+) \S+ \S+ \S+",r"\1 0 5 0",s)+" ".join(["objet 26",*map(str,next((x for x in reversed(E) if len(x)>4 and x[4].get("baie")),E[-1])[:4]),"0 4 0 0\n"]); open(w,"w").write(s)     # la fin : posee au sol, n'importe ou
        if p.get("ailee"): open(w,"a").write("envol\n" if p.get("envol") else "ailee\n")
        open(g,"a").write(f"assez {400 if e else 200}\n"+(f"debut {debut}\n" if debut else "")+(f"maxt {p['maxt']}\n" if "maxt" in p else "")+(f"boules {p['boules']}\n" if "boules" in p else ""))
        if e and len(e)>4 and e[4].get("garde"): open(g,"a").write("garde 1\n")      # meduse en main du debut a la fin
        if e: open(w,"a").write("interm 1\n")      # quitter la salle n'est pas reussir une etape
        if debut and e: open(w,"a").write(f"attendre {max(0,len(open(debut).read().split())-20,(e[4].get('apres',0) if len(e)>4 else 0))}\n")     # le but de l'etape ne compte qu'apres la partie deja trouvee
        if e and len(e)>4 and e[4].get("libre"): open(w,"a").write("medbut %g %g %g %g\n"%tuple(e[4]["libre"]))      # la meduse lachee doit flotter dans cette zone
        if e and len(e)>4 and e[4].get("surkev"): e[4].setdefault("kevmax",9999999); open(w,"a").write("surkev 1\n")      # debout sur le gros bloc, pas ailleurs
        if e and len(e)>4 and e[4].get("kevmax"): open(w,"a").write("kevmax %d\n"%e[4]["kevmax"])      # le gros bloc ne doit pas avoir depasse cette position
        W,H=f"{D}/{n}.txt",f"{D}/{n}.guide"; shutil.copy(w,W); shutil.copy(g,H); S=[f"{D}/{n}_{i}.sol" for i in range(NP)]
        for s in S:
            if os.path.exists(s): os.remove(s)
        RP=os.environ.get("RECUP")
        if RP and e:      # un trajet complet deja verifie : on y coupe directement chaque etape
            Z_=[l.split() for l in subprocess.run(["simulateur/rejouer",W,RP],capture_output=True,text=True).stdout.splitlines()]; i_=next((i for i,z in enumerate(Z_) if len(z)>9 and (z[9]=="1" or z[8]=="1")),None)
            if i_ is not None and Z_[i_][9]=="1": c=f"{D}/{n}_0.dur"; open(c,"w").write(" ".join(open(RP).read().split()[:i_+1])); d=[(0.5,c)]; bon=[(0.5,c)]; print(f"etape {n} : reprise du trajet verifie, {i_+1} images",flush=True); break
        os.environ.pop("GREFFE",None); A_=os.environ.get("ANCIEN")
        if A_ and e and debut and tour<2:      # l'ancienne solution de cette etape (avant une correction du simulateur) sert de depart
            vieux=lambda j:[open(f"{A_}/"+os.path.basename(x)).read().split() for _,x in json.load(open(f"{A_}/{j}.reserve.json"))["l"]] if os.path.exists(f"{A_}/{j}.reserve.json") else []; lg=[len(x) for x in vieux(n-1)]; O=vieux(n)[:12]; c0=min(lg) if lg else 0; O=[o[c0:] for o in O if len(o)>c0+2]
            if lg and O: open(f"{D}/{n}.greffe","w").write("\n".join(f"{len(o)} "+" ".join(o) for o in O)); os.environ["GREFFE"]=f"{D}/{n}.greffe"
        r=lot(lambda i:run(W,H,G0*10+i,sec,S[i]),range(NP)); bon=[(float(re.search(r"solidite ([\d.]+)",x).group(1)),s) for x,s in zip(r,S) if x.startswith("GAGNE")]
        if not bon: print(f"etape {n} : rien trouve (variante {tour+1})",r[0],flush=True); continue
        bon=sorted(bon,reverse=True)[:NP]; bon=(bon*NP)[:NP]; C=[]
        for i,(q0,s) in enumerate(bon): c=f"{D}/{n}_{i}.dur"; shutil.copy(s,c); C.append(c)
        r=lot(lambda i:run(W,"-",G0*10+i,max(15,sec*2//3),C[i],f_),range(NP)); d=sorted([(float(re.search(r"-> ([\d.]+)",x).group(1)),c) for x,c in zip(r,C) if "->" in x],reverse=True)
        if d: break
        print("renforcement impossible",r[0])
    if not d: sys.exit(1)
    if e and len(e)>4 and e[4].get("puis"):      # des touches ecrites a la main apres l'etape (ex. : rester accrochee)
        for _,c in d: open(c,"a").write(" "+" ".join(map(str,bits(e[4]["puis"]))))
    if e:
        r=json.load(open(fp)) if os.path.exists(fp) else {}; r=r if r.get("sig")==signature(n) else {"sig":signature(n),"l":[]}
        for a_,c in d:
            if len(r["l"])<16: x=f"{D}/{n}_{len(r['l'])}.reserve"; shutil.copy(c,x); r["l"].append([a_,x])
        json.dump(r,open(fp,"w"))
    debut=f"{D}/{n}.choix"; shutil.copy(d[0][1],debut); print(f"etape {n} {e[:2] if e else 'sortie'} : trouve {[b[0] for b in bon]} -> renforce {[a for a,_ in d]}",flush=True)
meilleur=d[0][0]
import copies
import time
for _ in range(60):      # la copie est parfois fermee le temps des photos : on l'attend
    if os.environ.get("SANSJEU") or copies.actives(): break
    time.sleep(3)
if os.environ.get("SANSJEU") or not copies.actives():     # le vrai jeu est ouvert : on verifiera dans la copie plus tard
    m=mouvements([int(v) for v in open(debut).read().split()]); json.dump({"m":m,"fin":int(fin),"froid":p.get("froid",0),"dit":f"solidite {d[0][0]}, {sum(a for a,_ in m)} images","suite":p["suite"],"depart":p["depart"],"but":p.get("but")},open(f"essais/sim_{traj}_{k}.json","w")); print(k,"trouvee, a verifier",d[0][0]); sys.exit(0)
def sans_dash(m):      # fraise ailee : avant de l'avoir, on enleve tous les appuis de dash, sauf dans une bulle (ils n'y comptent pas)
    from monde import bits as bi; open(f"{D}/ailee.txt","w").write(" ".join(map(str,bi(m)))); S=[l.split() for l in subprocess.run(["simulateur/rejouer",w,f"{D}/ailee.txt"],capture_output=True,text=True).stdout.splitlines()]
    T=[list(k) for n,k in m for _ in range(n)]; b=E[-1][:4]; prise=next((i for i,z in enumerate(S) if float(z[0])+4>b[0] and float(z[0])-4<b[0]+b[2] and float(z[1])>b[1] and float(z[1])-11<b[1]+b[3]),len(T)); garde=False
    for i in range(min(prise+1,len(T))):
        if S[max(0,i-1)][4]!="StBoost": T[i]=[t for t in T[i] if t not in "XCZV"]
    o=[]
    for t in T:
        if o and o[-1][1]==t: o[-1][0]+=1
        else: o.append([1,t])
    print("ailee : prise a l'image",prise); return [(n,t) for n,t in o]
import bot,fcntl; verrou=open('/tmp/copie1.verrou','w'); fcntl.flock(verrou,fcntl.LOCK_EX)     # une seule chose a la fois sur la copie
m=mouvements([int(v) for v in open(debut).read().split()])+([(p["queue"],["D"] if any(l.startswith("vent ") and l.split()[1]!="0" for l in open(w)) else [])] if p.get("queue") else []); m=sans_dash(m) if p.get("ailee") and not p.get("envol") else m; q=dict(p); q["retry"]=1; q.update({"depart":p["base"],"salle":p["salle_base"]} if p.get("avant") else {}); deb,av=prelude(ch,q,os.environ.get("CONSOLE")); av=av+[(n,t) for n,t in p.get("avant",[])]; im=bot.Equipe().essayer(deb,av,m+[(20,m[-1][1])]); mo=next((i for i,z in enumerate(im) if z["mort"]),None)
from monde import T as TYPES
vite=None
if p.get("fraise") and any(l.startswith("objet %d "%TYPES["NEIGE"]) for l in open(w)):      # les boules de neige finissent par la tuer sur place : on s'arrete des que la fraise est acquise
    N=sum(n for n,_ in m); d0=len(im)-N-20; vite=next((i-d0+2 for i in range(max(d0,70),mo if mo is not None else len(im)) if len(im[i]["baies"])<len(im[70]["baies"])),None)
    if vite:
        o=[]; r=vite
        for n,t in m:
            if r>0: o.append((min(n,r),t)); r-=n
        m=o
if vite: ok=True; print("fraise acquise a l'image",vite)
elif p.get("fraise"): ok=mo is None and len(im[-1]["baies"])<len(im[70]["baies"]) and im[-1]["salle"]==p["suite"]; print("fraises",len(im[70]["baies"]),"->",len(im[-1]["baies"]))
if p.get("fraise") and p.get("mourir") and ok and not vite:      # la fraise est comptee : plutot que de chercher le retour, elle court dans les epines et reapparait a l'entree de la salle
    N=sum(n for n,_ in m); d0=len(im)-N-20; t2=[(n,list(k)) for n,k in p["mourir"]]; im2=bot.Equipe().essayer(deb,av,m+t2); mo2=next((i for i,z in enumerate(im2) if z["mort"] and i>d0+N),None); ok=mo2 is not None; print("elle meurt a l'image",mo2,"sur",d0+N)
    if ok:
        r=mo2-d0-1; o=[]
        for n,t in m+t2:
            if r>0: o.append((min(n,r),t)); r-=n
        m=o; vite=1
elif p.get("but") and not p.get("queue"): ok=mo is None and abs(im[-1]["x"]-p["but"][0]-p["but"][2]/2)<(50 if p.get("flotte") else 20) and any(z["sol"] and p["but"][1]-2<=z["y"]<=p["but"][1]+p["but"][3]+2 for z in im[-24:])      # posee pour de vrai contre le drapeau
else: j=next((i for i,z in enumerate(im) if z["salle"]==p["suite"]),None); ok=j is not None and (mo is None or mo>j)
if not ok:      # une scene s'est declenchee en route ? on note le trajet qui y mene : la prochaine fois on la passe d'abord
    i=next((i for i,z in enumerate(im) if z["mode"]=="StDummy" and all(w["mode"]=="StDummy" for w in im[i:i+15])),None); FS=R+"/simulateur/scenes.json" if "R" in globals() else "simulateur/scenes.json"; cle=ch+"|"+p["salle"]+"|%d,%d"%tuple(p["depart"]); S=json.load(open(FS)) if os.path.exists(FS) else {}
    if i is not None and (mo is None or i<mo) and not any(o["nom"]=="badelineBoost" for o in __import__("cartes").lire_carte(carte)[p["salle"]].objets):
        l=[]; r=i+1
        for n,k in m:
            if r<=0: break
            l.append([min(n,r),list(k)]); r-=n
        S.setdefault(cle,[]); S[cle]=S[cle]+l+[[60,[]]] if not S[cle] else S[cle]+[["passer"]]+l+[[60,[]]]; json.dump(S,open(FS,"w")); print("SCENE notee",cle,i,round(im[i]["x"]),round(im[i]["y"]))
json.dump({"m":m,"fin":int(fin),"froid":p.get("froid",0),"dit":f"solidite {d[0][0]}, {sum(a for a,_ in m)} images","suite":p["suite"],"depart":p["depart"],"but":p.get("but"),**({"vite":1} if vite else {}),**({"arrivee":[im[min(j+5,len(im)-1)][c] for c in ("x","y","noyau")]} if not p.get("but") and j is not None else {})},open(f"essais/{'bis' if ok else 'faux'}_{traj}_{k}.json","w"))
print(k,"VALIDE" if ok else f"PAS valide (mort {mo}, x={im[mo or -1]['x']:.0f} y={im[mo or -1]['y']:.0f})",d[0][0])
