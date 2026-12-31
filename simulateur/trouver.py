"""trouver.py <carte> <chapitre> <salles.json> <guide.json> <jalons.json> <traj> <secondes> <salles...> : cherche dans le simulateur, puis verifie dans le vrai jeu"""
import os,sys,json,math,heapq,subprocess; os.environ.setdefault("COPIES","1,2,3"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
from monde import *; import monde as Mo
from concurrent.futures import ThreadPoolExecutor
PAS,ECART=2.2,1.6
def lire_grille(f):
    L=open(f).read().split("\n"); i=next(i for i,l in enumerate(L) if l.startswith("grille")); x0,y0,W,H=map(int,L[i].split()[1:]); return x0,y0,W,H,L[i+1:i+1+H],[tuple(map(int,l.split()[1:])) for l in L if l.startswith("cible")][0]
def geo(g,src,cout):
    x0,y0,W,H,G,_=g; D={}; t=[]
    for c,k in src:
        if k<D.get(c,1e9): D[c]=k; t.append((k,c))
    heapq.heapify(t)
    while t:
        d,(a,b)=heapq.heappop(t)
        if d>D[a,b]: continue
        for i in(-1,0,1):
            for j in(-1,0,1):
                n=(a+i,b+j)
                if not(i or j) or not(0<=n[0]<W and 0<=n[1]<H) or G[n[1]][n[0]]=="#": continue
                if i and j and (G[b][a+i]=="#" or G[b+j][a]=="#"): continue
                e=d+cout*(1.414 if i and j else 1)
                if e<D.get(n,1e9): D[n]=e; heapq.heappush(t,(e,n))
    return D
def guide(f,p,jal,sortie,sans=False,elan=35):
    g=lire_grille(f); x0,y0,W,H,G,cb=g; cel=lambda x,y:(int((x-x0)//8),int((y-5-y0)//8)); T=(p or {}).get("p") or []; K=(p or {}).get("t") or []
    but=[(cel(cb[0]+i*8+4,cb[1]+j*8+9),0.) for i in range(cb[2]//8) for j in range(cb[3]//8)]; but=[(c,k) for c,k in but if 0<=c[0]<W and 0<=c[1]<H and G[c[1]][c[0]]!="#"]
    if T and not sans:
        r=[0.]; 
        for a,b in zip(T[::-1],T[::-1][1:]): r.append(r[-1]+min(20,math.dist(a,b))/PAS)
        src=[(cel(*q),k) for q,k in zip(T,r[::-1])]; fin=geo(g,[(c,k) for c,k in src if 0<=c[0]<W and 0<=c[1]<H],8/ECART)
    else: fin=geo(g,but,8/ECART)
    C=[fin]; suite=fin
    for q in jal[::-1]:
        c=cel(q[0],q[1]+5); base=min(suite.get((c[0]+i,c[1]+j),2500) for i in(-1,0,1) for j in(-1,0,1))+30; suite=geo(g,[(c,base)],8/ECART); C.insert(0,suite)
    with open(sortie,"w") as o:
        for q in jal: z=q[2] if len(q)>2 else {}; o.write(f"jalon {q[0]} {q[1]} {z.get('r',12)} {z.get('dashs',0)} {int(bool(z.get('pris')))} {int(bool(z.get('sol')))} {z.get('froid',-1)} {z.get('vy',1e9)}\n")
        o.write(f"elan {elan}\n"); 
        if T and K and not sans: B=bits([(1,t) for t in K]); n=min(len(T),len(B)-1); o.write(f"trace {n}\n"+"\n".join(f"{x} {y} {B[i]}" for i,(x,y) in enumerate(T[:n]))+"\n")
        o.write(f"champs {len(C)}\n"+"\n".join(" ".join(f"{D.get((a,b),3000):.1f}" for a in range(W)) for D in C for b in range(H))+"\n")
def mouvements(B):
    """une valeur par image -> [(images, touches)] ; J et K (X et C) alternent a chaque nouvel appui"""
    o=[]; j,x,av="K","C",0
    for k in B:
        if k&KJ and not av&KJ: k|=PJ      # une touche qui commence est un appui, meme si la marque manque
        if k&KX and not av&KX: k|=PX
        av=k
        if k&PJ: j="K" if j=="J" else "J"
        if k&PX: x=("Z" if x!="Z" else "V") if k&KDM else ("C" if x=="X" else "X")
        t=[l for l,b in (("R",KR),("L",KL),("U",KU),("D",KD),("G",KG)) if k&b]+([j] if k&KJ else [])+([x] if k&KX else [])
        if o and o[-1][1]==t: o[-1][0]+=1
        else: o.append([1,t])
    return [(n,t) for n,t in o]
def preparer(carte,Z,Gd,Jl,k,traj,sans9,dashs,opt):
    p=Z[k]; s=p.get("salle") or k.split("_")[0]; Mo.COULEURS=set(p.get("ouvert",[])); Mo.DECALE=int(p.get("decale",0)); Mo.TENIR=p.get("tenir",0); Mo.VENT0=p.get("vent0"); Mo.INTERDIT=p.get("interdit",[]); Mo.FENETRE=p.get("fenetre"); Mo.POISSONS.update(p.get("poissons",{})); Mo.ATT[s]=int(p.get("attente",0)); Mo.APPORT={s:p["apport"]} if p.get("apport") else {}; Mo.EXACT={s:p["exact"]} if p.get("exact") else {}; Mo.LUNE0=p.get("lune"); Mo.TENIR=p.get("tenir",0);  Mo.APPUYE=p.get("appuye",0); Mo.VIDE=p.get("vide",[]); f,inc=monde(carte,s,p["suite"],p["depart"],dashs,sans9,int(p.get("froid",0)),f"{R}/simulateur/mondes/{traj}_{k}.txt",p.get("but"),int(p.get("evite",0))); g=f[:-4]+".guide"
    guide(f,None if p.get("sanstrace") else Gd.get(s),Jl.get(k,Jl.get(s,[])),g,sans=opt.get("sans") or bool(p.get("sanstrace")),elan=opt.get("elan",35 if sans9 else 10))
    if "fin" in p: open(g,"a").write(f"fin {p['fin']}\n")
    return f,g,inc-{"player","strawberry","checkpoint","lightbeam","wire","goldenBerry"}
def lancer(f,g,graine,sec,out): 
    if os.path.exists(out): os.remove(out)
    r=subprocess.run(["simulateur/chercher",f,g,str(graine),str(sec),out],capture_output=True,text=True).stdout.strip().split("\n"); return r
if __name__=="__main__":
    carte,ch,fz,fg,fj,traj,sec=sys.argv[1:8]; choix=sys.argv[8:]; lit=lambda f:json.load(open(f)) if os.path.exists(f) else {}
    Z,Gd,Jl=lit(fz),lit(fg),lit(fj); c9=ch.startswith("9"); opt={"sans":bool(os.environ.get("SANSTRACE"))}; G0=int(os.environ.get("GRAINE",1)); cons=os.environ.get("CONSOLE",f"console load {ch}")
    import bot; E=bot.Equipe(); H="console hearts 15\n" if c9 else ""
    def un(k):
        p=Z[k]; s=k.split("_")[0]; f,g,inc=preparer(carte,Z,Gd,Jl,k,traj,int(c9),2 if c9 else 1,opt)
        rate=0
        for e in range(4):
            if e==1 and rate: f,g,inc=preparer(carte,Z,Gd,Jl,k,traj,int(c9),2 if c9 else 1,{**opt,'sans':not opt['sans']})
            out=f"/tmp/{traj}_{k}.sol"; r=lancer(f,g,G0+e*7,sec,out)
            if not os.path.exists(out):
                msg=f"{k}: RATE | {r[-2][:200] if len(r)>1 else ''} {inc or ''}"
                if rate: return msg
                rate=1; continue
            m=mouvements([int(v) for v in open(out).read().split()]); deb,av=prelude(ch,p,cons); im=E.essayer(deb,av,m+[(20,m[-1][1])]); im=im if im[0]['salle']==s else E.essayer(deb,av,m+[(20,m[-1][1])]); j=next((i for i in range(len(im)) if im[i]["salle"]==p["suite"]),None); mort=next((i for i,z in enumerate(im) if z["mort"]),None)
            if p.get('but') and mort is None and abs(im[-1]['x']-p['but'][0]-p['but'][2]/2)<20 and abs(im[-1]['y']-p['but'][1]-p['but'][3]/2)<28: j=len(im)
            if j is not None and (mort is None or mort>j):
                json.dump(m,open(f"essais/ch{traj}{'F' if p.get('froid') else ''}_{s}_{p['suite']}_{p['depart'][0]}_{p['depart'][1]}.json","w")); json.dump({"solidite":r[-1]},open(f"essais/solidite_{traj}_{s}.json","w")); return f"{k} -> {p['suite']} : VALIDE dans le jeu | {r[-1]} {inc or ''}"
            q=im[mort if mort is not None else -1]; msg=f"{k}: gagne au simulateur, pas dans le jeu ({'mort' if mort is not None else 'fini'} image {mort}, x={q['x']:.0f} y={q['y']:.0f}) | {r[-1]} {inc or ''}"; json.dump(m,open(f"essais/faux_{traj}_{s}.json","w"))
        return msg
    with ThreadPoolExecutor(int(os.environ.get("BRAS",3))) as P:
        for r in P.map(un,choix): print(r,flush=True)
