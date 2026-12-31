import re
"""parcours.py <config.json> [de] : enchaine des petits trajets, un par point de reapparition : ">salle" pour changer de salle, "*id" pour une fraise (puis se poser au sol : elle est acquise).
config : {"nom","carte","chapitre","salle","depart":[x,y],"froid":0,"etapes":[...],"reglages":{"i ou etape":{...}}} -> essais/bis_<nom>_<i>.json et essais/parcours_<nom>.json"""
import os,sys,json,math,subprocess; R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
import cartes
F=json.load(open(sys.argv[1])); nom=F["nom"]; C=cartes.lire_carte(F["carte"]); ch=F["chapitre"]; f=f"essais/parcours_{nom}.json"; P=json.load(open(f)) if os.path.exists(f) else {}
if len(sys.argv)>2: P={k:v for k,v in P.items() if int(k)<int(sys.argv[2])}
salle,dep,froid=F["salle"],F["depart"],F.get("froid",0); sec=F.get("sec",15); rate=[]
apparitions=lambda s:[[o["x"],o["y"]] for o in C[s].objets if o["nom"]=="player"]
proche=lambda s,q:min(apparitions(s),key=lambda a:math.dist(a,q)) if apparitions(s) else [round(q[0]),round(q[1])]
TR=[json.load(open(f"essais/tas_{t}.json"))["im"] for t in F.get("traces",[]) if os.path.exists(f"essais/tas_{t}.json")]
def piste(salle,e,dep,esp):      # les points de passage de la communaute dans cette salle : la ou elle recharge son dash ou entre dans une bulle
    b=next(([o["x"],o["y"]] for o in C[salle].objets if o["nom"]=="strawberry" and e[0]=="*" and o.get("id")==int(e[1:])),None); mieux=None; large=13
    if e[0] in "@^": b=list(map(int,e.split("@")[1].split(","))); large=26
    for im in TR:
        i=0
        while i<len(im):
            j=i
            while j<len(im) and im[j][2]==salle: j+=1
            if j>i:
                fin_=j if not b else next((k for k in range(i,j) if abs(im[k][0]-b[0])<large and abs(im[k][1]-6-b[1])<large+2),None)
                if fin_ and (b or (j<len(im) and im[j][2]==e[1:])):
                    i0=min(range(i,fin_),key=lambda k:math.dist(im[k][:2],dep)) if fin_>i else i; d=math.dist(im[i0][:2],dep)
                    if mieux is None or d<mieux[0]: mieux=(d,im[i0:fin_])
            i=max(j,i+1)
    if not mieux: return None
    im=mieux[1]; E=[]; der=0
    for i in range(1,len(im)-20):
        x,y=round(im[i][0]),round(im[i][1])
        if im[i][3]=="StBoost" and im[i-1][3]!="StBoost" and i-der>=esp//2: E.append([x-15,y-20,30,30,{"bulle":1}]); der=i
        elif im[i][4]>im[i-1][4] and i-der>=esp: E.append([x-15,y-20,30,30,{"dashs":1}]); der=i
        elif i-der>={70:90,35:60,110:150}[esp] and im[i][3]=="StNormal": E.append([x-20,y-25,40,40,{"dashs":im[i][4] if esp!=35 else 0}]); der=i     # sinon, un point de passage de temps en temps
    return E
if not dep:      # au point de controle, sinon (debut de chapitre) l'apparition la plus proche du coin en bas a gauche, comme le jeu
    c=next((o for o in C[salle].objets if o["nom"]=="checkpoint"),None); z=C[salle]; dep=proche(salle,(c["x"],c["y"]) if c else (z.x,z.y+z.h))
def coller(a,salle):      # "colle" : pas de "recommencer la salle" entre les deux ; ou est-elle, posee, apres le trajet d'avant ?
    import bot,fcntl; from monde import prelude; v=open("/tmp/copie1.verrou","w"); fcntl.flock(v,fcntl.LOCK_EX); global Q1
    if "Q1" not in globals(): Q1=bot.Equipe()
    base={"salle":a.get("salle_base",a["salle"]),"depart":a.get("base",a["depart"]),"froid":a["froid"],"retry":1}; av=(a.get("avant") or [])+a["m"]+[[16,a["m"][-1][1]],[60,[]]]
    d,p0=prelude(ch,base); z=Q1.essayer(d,p0,[(n,t) for n,t in av])[-1]; print("   colle : elle repart de",z["salle"],round(z["x"]),round(z["y"]),z["mode"],"sol" if z["sol"] else "en l'air",flush=True)
    if z["salle"]!=salle or not z["sol"]: sys.exit("colle impossible")
    import phase; ph=phase.mesure(Q1.libres.queue[0],d,p0,[(n,t) for n,t in av],C[salle]); dec={"decale":ph[1]-57} if ph and ph[0]<1 else {}      # les poussieres n'en sont pas au meme point qu'apres un "recommencer"
    if ph: print("   poussieres : ecart",round(ph[0],3),"image",ph[1],flush=True)
    return [round(z["x"]),round(z["y"])],{**dec,"avant":av,"base":base["depart"],"salle_base":base["salle"]}
TK=[json.load(open(f"essais/tas_{t}.json")) for t in F.get("traces",[])] if F.get("tous",{}).get("guide") else []
def huit(k):      # une touche de la communaute, telle qu'un clavier peut la faire (le manche des plumes devient une des 8 directions)
    o=[]
    for x in k:
        if x[0].isdigit():
            v=round(float(x)/45)%8; o+=[["U"],["U","R"],["R"],["D","R"],["D"],["D","L"],["L"],["U","L"]][v]
        elif len(x)==1 and x!="F": o.append(x)
    return sorted(set(o))
def trace_guide(salle,e,dep):      # le trace de la communaute dans cette salle, du point de reapparition a la sortie : (positions, touches, meduse tenue)
    mieux=None
    for t in TK:
        im,K=t["im"],t["touches"]; i=0
        while i<len(im):
            j=i
            while j<len(im) and im[j][2]==salle: j+=1
            if j>i and j<len(im) and im[j][2]==e[1:]:
                i0=min(range(i,j),key=lambda k:math.dist(im[k][:2],dep)+(k-i)*.02); d=math.dist(im[i0][:2],dep)
                if mieux is None or d<mieux[0]: mieux=(d,im[i0:j],K[i0:j])
            i=max(j,i+1)
    if not mieux: return None
    _,im,K=mieux; tenue=False; M=[]
    for z,k in zip(im,K):
        if z[3]=="StPickup": tenue=True
        elif tenue and "G" not in k: tenue=False
        M.append(tenue)
    return im,[huit(k) for k in K],M
def piste_fw(tr,esp,exige):      # des points de passage le long du trace ; exige : autant de dashs que la communaute (1 au plus)
    im,_,M=tr; E=[]; der=0
    for i in range(1,len(im)-20):
        x,y=round(im[i][0]),round(im[i][1])
        if im[i][3]!="StNormal" or i-der<esp: continue
        gagne=im[i][4]>im[i-1][4]
        if gagne or i-der>=esp*1.4: E.append([x-20,y-25,40,40,{"dashs":min(1,im[i][4]) if exige else 0,"meduse":int(M[i])}]); der=i
    return E
ranges=[]
for i,e in enumerate(F["etapes"]):
    if e=="-": continue      # etape retiree
    r={**F.get("tous",{}),**F.get("reglages",{}).get(e,{}),**F.get("reglages",{}).get(str(i),{})}; a=P.get(str(i)); colle={}
    if ranges:      # chapitre 3 : le bazar deja range (interrupteurs de couleur)
        r["ouvert"]=r.get("ouvert",[])+[c for c in ranges]; r["drapeaux"]=r.get("drapeaux",[])+["oshiro_clutter_door_open"]+["oshiro_clutter_cleared_%d"%("red","green","yellow").index(c) for c in ranges]
    if r.get("depart"): dep=r["depart"]      # une scene a change l'endroit ou elle reapparait
    if r.get("colle"): dep,colle=(a["depart"],{}) if a and a["etape"]==e and a.get("avant") else coller(P[str(i-1)],salle)
    if not(a and a["etape"]==e and a["salle"]==salle and a["depart"]==dep):
        p={"salle":salle,"depart":dep,"froid":froid,"suite":salle,"retry":1,"sanstrace":1,**r,**colle}; E=r.get("etapes",[])
        if e[0]=="*":
            o=next(o for o in C[salle].objets if o["nom"]=="strawberry" and o.get("id")==int(e[1:])); s=C[salle]; E=E+[[o["x"]-7,o["y"]-7,14,14]+([{"baie":1}] if r.get("pose") else [])]+((r["pose"] if isinstance(r["pose"][0],list) else [r["pose"]]) if r.get("pose") else []); p.update(but=[int(s.x),int(s.y),int(s.w),int(s.h)],sol=1,fraise=1,queue=70)
            if o.get("winged"): p["ailee"]=1
            if o.get("enfants") and not r.get("graines"): sys.exit(f"{salle} {e} : fraise a graines, elle n'apparait qu'une fois tous ses morceaux ramasses sans toucher le sol")
        elif e[0]=="@":      # se poser contre un drapeau du sommet : "recommencer la salle" ramene ensuite la
            fx,fy=map(int,e[1:].split(",")); b=[fx-12,fy-12,24,28]; E=E+[b+[{"sol":1}]]; p.update(but=b,sol=1)
        elif e[0]=="!":      # !couleur@x,y : monter sur l'interrupteur et l'enfoncer d'un dash vers le bas ; le bazar de cette couleur disparait en six secondes
            fx,fy=map(int,e.split("@")[1].split(",")); b=[fx+4,fy-14,24,14]; E=E+[b+[{"sol":1,"dashs":1,"puis":[[6,[]],[10,["J"]],[6,[]],[10,["D","X"]],[440,[]]]}]]; p["but"]=b; r["strict"]=1
        elif e[0]=="^":      # ^salle@x,y : toucher le boost de Badeline, qui la propulse dans la salle suivante
            sv,xy=e[1:].split("@"); fx,fy=map(int,xy.split(",")); p.update(but=[fx-9,fy-9,18,18],suite=sv,queue=300)
        else: p["suite"]=e[1:]
        k=str(i); json.dump({k:p},open(f"essais/salles_{nom}.json","w")); json.dump({},open(f"essais/guide_{nom}.json","w"))
        for v in ("bis","faux"):
            if os.path.exists(f"essais/{v}_{nom}_{k}.json"): os.remove(f"essais/{v}_{nom}_{k}.json")
        ok=False; secours=(-1,None)
        tr=trace_guide(salle,e,dep) if TK and e[0]==">" else None; VF=[(1,None,0,1),(1,110,1,1),(1,70,0,1),(0,None,0,1.5),(1,45,0,1),(0,70,0,1),(1,90,0,2)] if tr else []
        if tr and r.get("strict"): VF=[(1,None,0,1),(0,None,0,1)]*4      # etapes choisies a la main : on n'y ajoute rien
        for g in range(1,1+len(VF)) if tr else range(1,6):
            if tr:
                avec,esp,exige,fois=VF[g-1]; p.pop("sanstrace",None) if avec else p.update(sanstrace=1); json.dump({k:p},open(f"essais/salles_{nom}.json","w")); json.dump({salle:{"p":[[z[0],z[1]] for z in tr[0]],"t":tr[1]}},open(f"essais/guide_{nom}.json","w")); Q=E+(piste_fw(tr,esp,exige) if esp else [])
                if esp and not Q: continue
            elif r.get("strict"): Q=E      # un passage oblige (une cle) : pas question de suivre une piste qui l'evite
            elif g<3:
                if e[0]=="*" and p.get("dashs")!=0 and not p.get("ailee"): E[-1]=E[-1][:4]+([{"dashs":1}] if g==1 else [])     # garder un dash pour revenir de la fraise, sinon sans
                elif g==2: continue
                Q=E
            else:
                Q=piste(salle,e,dep,(70,35,110)[g-3])
                if Q is None: print("   ",salle,e,"pas de piste",flush=True); break
                if Q==[] and e[0]==">": continue
                if e[0] in "@": Q=Q+[E[-1]]
                if e[0]=="*": Q=Q+[E[-1][:4]+([{"dashs":1}] if g==3 and p.get("dashs")!=0 and not p.get("ailee") else [])]
            t=subprocess.run([".venv/bin/python","-u","simulateur/etapes.py",F["carte"],ch,f"essais/salles_{nom}.json",f"essais/guide_{nom}.json",nom,k,str(r.get("fin",-1)),json.dumps(Q),str(int(r.get("sec",sec)*(fois if tr else 1)))],capture_output=True,text=True,env={**os.environ,"GRAINE":str(g),"CONSOLE":f"console {F.get('console','load')} {ch}"}); L=(t.stdout.strip().split("\n") or [""]); ok=os.path.exists(f"essais/bis_{nom}_{k}.json")
            if ok and r.get("mini"):      # une solution trop fragile est gardee en secours, et on cherche encore
                bi=f"essais/bis_{nom}_{k}.json"; sd=re.search(r"([\d.]+),",json.load(open(bi))["dit"]); sd=float(sd[1]) if sd else 1
                if sd<r["mini"]:
                    if sd>secours[0]: secours=(sd,open(bi).read())
                    os.remove(bi); ok=False; print("   ",salle,e,"essai",g,"trop fragile :",sd,flush=True); continue
            if ok: break
            print("   ",salle,e,dep,"essai",g,L[-1][:150],(t.stderr.strip().split("\n") or [""])[-1][:150],flush=True)
        if not ok and secours[1]: open(f"essais/bis_{nom}_{k}.json","w").write(secours[1]); ok=True
        if not ok:
            rate.append((i,salle,e)); print("RATE",i,salle,e,dep,flush=True)
            if e[0]==">": print("arret : la suite depend de ce passage"); break
            continue
        D=json.load(open(f"essais/bis_{nom}_{k}.json")); P[str(i)]=a={"etape":e,"salle":salle,"depart":dep,"froid":froid,"m":D["m"],"arrivee":D.get("arrivee"),"dit":D["dit"],**({"attente":r["attente"]} if r.get("attente") else {}),**({"vite":1} if D.get("vite") else {}),**({"drapeaux":r["drapeaux"]} if r.get("drapeaux") else {}),**colle}; json.dump(P,open(f,"w")); print(i,salle,e,dep,D["dit"],flush=True)
    if e[0]=="!": ranges.append(e[1:].split("@")[0])
    if e[0]=="@": fx,fy=map(int,e[1:].split(",")); dep=proche(salle,(fx,fy+16))
    zr=[z for z in C[salle].zones if "espawn" in z["nom"]]
    if e[0]=="*" and zr and os.path.exists(f"essais/etapes_{nom}_{i}/0.txt"):      # certaines zones invisibles changent l'endroit ou elle reapparait
        from monde import bits; open(f"/tmp/zone_{nom}.txt","w").write(" ".join(map(str,bits([(n,t) for n,t in a["m"]])))); W=[l.split() for l in subprocess.run(["simulateur/rejouer",f"essais/etapes_{nom}_{i}/0.txt",f"/tmp/zone_{nom}.txt"],capture_output=True,text=True).stdout.splitlines()]
        dans=set()
        for w in W:
            x,y=float(w[0]),float(w[1])
            for j,z in enumerate(zr):
                ici=x-4<z["x"]+z["width"] and x+4>z["x"] and y-11<z["y"]+z["height"] and y>z["y"]
                if ici and j not in dans:
                    but=(C[salle].x+z["enfants"][0]["x"],C[salle].y+z["enfants"][0]["y"]) if z["enfants"] else (z["x"]+z["width"]/2,z["y"]+z["height"]/2)
                    if proche(salle,but)!=dep: dep=proche(salle,but); print("   zone traversee : elle repartira de",dep,flush=True)
                dans.add(j) if ici else dans.discard(j)
    if e[0]=="*" and any(o["nom"]=="summitcheckpoint" for o in C[salle].objets) and os.path.exists(f"essais/etapes_{nom}_{i}/0.txt"):      # en route vers la fraise elle a pu toucher un autre drapeau
        from monde import bits; open(f"/tmp/drap_{nom}.txt","w").write(" ".join(map(str,bits([(n,t) for n,t in a["m"]])))); W=[l.split() for l in subprocess.run(["simulateur/rejouer",f"essais/etapes_{nom}_{i}/0.txt",f"/tmp/drap_{nom}.txt"],capture_output=True,text=True).stdout.splitlines()]
        for z in W:
            x,y=float(z[0]),float(z[1])
            for o in C[salle].objets:
                if o["nom"]=="summitcheckpoint" and abs(x-o["x"])<20 and o["y"]-8<y<=o["y"]+24 and z[6]=="1" and proche(salle,(o["x"],o["y"]+16))!=dep: dep=proche(salle,(o["x"],o["y"]+16)); print("   drapeau touche en route : elle repartira de",dep,flush=True)
    if e[0]=="^": salle=e[1:].split("@")[0]; dep=None      # le depart suivant est donne dans les reglages
    if e[0]==">": salle=e[1:]; dep=proche(salle,a["arrivee"][:2]); froid=int(a["arrivee"][2]=="Cold") if ch=="9" else 0
print("fini",nom,len(P),"/",len(F["etapes"]),"rates",rate,flush=True)
