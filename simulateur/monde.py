"""monde.py : ecrit une salle dans le format du simulateur. monde(carte, salle, suite, depart, dashs, sans_recharge, froid) -> chemin du fichier"""
import os,sys,json; R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[] if R in sys.path else [R]
import cartes
T={n:i for i,n in enumerate("SPIKE_U SPIKE_D SPIKE_L SPIKE_R SPINNER REFILL BOUNCE TOGGLE FIRE BUMPER ICE BARRIER BOOSTER SPRING_U SPRING_L SPRING_R JT SOLID REFILL2 KILL ICEWALL LAVE SANDWICH DASHBLOC PLUME CASS BUT BOUTON ZIP ECHANGE REVE ETOILE CHUTE POUSSIERE BULLE MOTEUR GRILLE VENT OSHIRO KEVIN EAU CHAMP ELAN PIQ NEIGE POISSON MEDUSE FILET OISEAU ECLAIR LUNE RIVALE BOITE".split())}
LUNES=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"lunes.json"))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)),"lunes.json")) else {}      # ou en est le balancement de chaque groupe de blocs de lune (mesure dans la copie)
def groupes_lune(s):      # les blocs de lune qui se touchent bougent ensemble
    B=[o for o in s.objets if o["nom"]=="floatySpaceBlock"]; g={}; n=0
    def t(a,b,mx,my): x,y,w,h=a["x"]-mx,a["y"]-my,a["width"]+2*mx,a["height"]+2*my; return x<b["x"]+b["width"] and x+w>b["x"] and y<b["y"]+b["height"] and y+h>b["y"]
    for i in range(len(B)):
        if i in g: continue
        g[i]=n; P=[i]
        while P:
            a=P.pop()
            for j in range(len(B)):
                if j not in g and B[j].get("tiletype")==B[a].get("tiletype") and (t(B[a],B[j],1,0) or t(B[a],B[j],0,1)): g[j]=n; P.append(j)
        n+=1
    J={}
    for o in s.objets:
        if o["nom"]=="jumpThru":
            k=next((i for i,b in enumerate(B) if t({**o,"height":5},b,1,0)),None)
            if k is not None: J[(o["x"],o["y"])]=g[k]
    return {(b["x"],b["y"]):g[i] for i,b in enumerate(B)},J,n
NOMS={"spikesUp":"SPIKE_U","spikesDown":"SPIKE_D","spikesLeft":"SPIKE_L","spikesRight":"SPIKE_R","spinner":"SPINNER","refill":"REFILL","bounceBlock":"BOUNCE","starJumpBlock":"SOLID","coreModeToggle":"TOGGLE","fireBall":"FIRE","bigSpinner":"BUMPER","iceBlock":"ICE","fireBarrier":"BARRIER","wallBooster":"BOOSTER","spring":"SPRING_U","wallSpringLeft":"SPRING_L","wallSpringRight":"SPRING_R","jumpThru":"JT","invisibleBarrier":"SOLID","exitBlock":"SOLID","risingLava":"LAVE","sandwichLava":"SANDWICH","dashBlock":"DASHBLOC","infiniteStar":"PLUME","cassetteBlock":"CASS","water":"EAU"}
EVITE_DOREE=not os.environ.get("AVEC_DOREE") and sys.argv[0].endswith("etapes.py"); DECALE=0; PHASE_P=60      # images ecoulees avant le depart de l'essai, pour ce qui bouge tout seul
PHASES={}   # la phase du flottement des boules, mesuree dans le jeu au chargement de la salle
_pf=f"{R}/essais/phases_boules.json"
if os.path.exists(_pf):
    import json; PHASES={(k.split('|')[0],int(k.split('|')[1]),int(k.split('|')[2])):v for k,v in json.load(open(_pf)).items()}
_c={}
VENTS={"Left":(-400,0),"Right":(400,0),"LeftStrong":(-800,0),"RightStrong":(800,0),"RightCrazy":(1200,0),"Down":(300,1),"Up":(-400,1),"Space":(-600,1)}     # (force, 0 de cote / 1 de haut en bas)
COULEURS=set()     # ce qui est deja range ou ouvert dans la partie : red, green, yellow, cle
ANODINS={"darkChaser","hanginglamp","fakeWall","floatingDebris","foregroundDebris","resortLantern","cobweb","soundSource","door","coverupWall","trapdoor","clothesline","flutterbird","bird","npc","cliffside_flag","towerviewer","gondola","torch","waterfall","lightbeam","wire","SummitBackgroundManager","summitcheckpoint","summitcloud","summitGemManager","clutterCabinet","blockField"}
HA=lambda h:180 if int(h)==184 else int(h)     # le jeu ramene lui-meme les salles de 184 a 180
import json as _j
POISSONS=_j.load(open(R+"/simulateur/poissons.json")) if os.path.exists(R+"/simulateur/poissons.json") else {}
POISSONS0=dict(POISSONS)      # la phase a la reapparition : c'est elle qui fixe les arrondis
BLOCS={"i-00":(4,1,0,59),"i-00b":(4,1,0,59),"i-01":(3,1,0,59),"i-02":(2,1,0,59),"i-03":(3,.8,0,99),"i-04":(2,1.25,1,27),"i-05":(3,.7,2,14),"j-00":(2,1,0,59)}      # couleurs, vitesse de la musique, couleur allumee au depart, image du premier changement : mesures dans la copie apres "recommencer la salle"
APPORT={}; EXACT={}; LUNE0=None; TENIR=0; APPUYE=0; VIDE=[]; INTERDIT=[]; FENETRE=None; VENT0=None      # APPUYE : les boutons de la salle sont deja presses, la grille est ouverte
ATT={}      # images d'attente de plus avant de partir (en vrai, on choisit l'instant du rythme)
def monde(carte,nom,suite,depart,dashs=1,sans=0,froid=0,sortie=None,but=None,evite=0):
    C=_c.setdefault(carte,None) or _c.update({carte:cartes.lire_carte(carte)}) or _c[carte]; s,b=C[nom],C[suite]; M=6; inconnus=set(); BAZAR=[]
    x0,y0,W,H=int(s.x)-8*M,int(s.y)-8*M,int(s.w)//8+2*M,-(-int(s.h)//8)+2*M; g=[["."]*W for _ in range(H)]
    for o in C.values():
        dx,dy=(int(o.x)-x0)//8,(int(o.y)-y0)//8
        if dx>W or dy>H or dx+o.larg<0 or dy+o.long<0: continue
        for c,r in (o.mur_net if o is s else o.mur):
            if 0<=c+dx<W and 0<=r+dy<H: g[r+dy][c+dx]="#"
            for n in range(1,5):     # hors des salles, le bord des murs se prolonge de 4 cases
                for i,j in [v for v in ((c,r-n) if r==0 else None,(c,r+n) if r==o.long-1 else None,(c-n,r) if c==0 else None,(c+n,r) if c==o.larg-1 else None) if v]:
                    X,Y=int(o.x)//8+i,int(o.y)//8+j
                    if 0<=i+dx<W and 0<=j+dy<H and not any(int(q.x)//8<=X<int(q.x)//8+q.larg and int(q.y)//8<=Y<int(q.y)//8+q.long for q in C.values()): g[j+dy][i+dx]="#"
    for vx,vy,vw,vh in VIDE:      # des murs que le simulateur invente hors de la salle : on les efface
        for c in range(W):
            for r in range(H):
                if vx<=x0+8*c<vx+vw and vy<=y0+8*r<vy+vh: g[r][c]="."
    L=[f"salle {int(s.x)} {int(s.y)} {int(s.w)} {HA(s.h)}",f"cible {int(b.x)} {int(b.y)} {int(b.w)} {HA(b.h)}",f"depart {EXACT.get(nom,depart)[0]} {EXACT.get(nom,depart)[1]}",f"regles {dashs} {sans} {froid}",f"grille {x0} {y0} {W} {H}",*("".join(l) for l in g)]
    L+=[f"voisine {int(o.x)} {int(o.y)} {int(o.w)} {HA(o.h)}" for n,o in C.items() if n not in (nom,suite) and o.x<s.x+s.w+24 and o.x+o.w>s.x-24 and o.y<s.y+s.h+24 and o.y+o.h>s.y-24][:31]
    L_c=[]
    boites=sorted({(int(x+s.x),int(y+s.y),w,h) for x,y,w,h in s.decors}); fini=False
    while not fini:      # les morceaux de toit cote a cote ne font qu'un bloc
        fini=True
        for i,(x,y,w,h) in enumerate(boites):
            j=next((j for j,(X,Y,W2,H2) in enumerate(boites) if j!=i and Y==y and H2==h and x<=X<=x+w),None)
            if j is not None: X,Y,W2,H2=boites[j]; boites=[b for n,b in enumerate(boites) if n not in(i,j)]+[(x,y,max(x+w,X+W2)-x,h)]; fini=False; break
    for x,y,w,h in boites: L.append(f"objet {T['SOLID']} {x} {y} {w} {h} 0 0 0 0")
    for o in sorted(s.objets,key=lambda o:(o["nom"]=="flingBird",o["x"] if o["nom"]=="flingBird" else 0)):
        t=NOMS.get(o["nom"]); X,Y,w,h=o["x"],o["y"],o.get("width") or 0,o.get("height") or 8; q=[(e["x"]+s.x,e["y"]+s.y) for e in o["enfants"]]
        def tuable(x,y,w,h,descente=0): L.append(" ".join(map(str,["objet",T["KILL"],x-1,y-1,w+2,h+4,descente,0,0,0])))
        ob=lambda t,x,y,w,h,a=0,b=0,c=0,n=(): L.append(" ".join(map(str,["objet",T[t],x,y,w,h,a,b,c,len(n),*(v for p in n for v in p)])))
        if o["nom"]=="movingPlatform": ob("JT",X,Y,w,5,0,1,60+DECALE,q[:1]); continue
        if o["nom"]=="cloud": pt=carte[1:3] in ("H-","X-") or o.get("small"); ob("JT",X-14 if pt else X-16,Y,26 if pt else 32,5,0,4 if o.get("fragile") else 2); continue
        if o["nom"]=="zipMover": ob("ZIP",X,Y,w,h,n=q[:1]); continue
        if o["nom"]=="swapBlock": ob("ECHANGE",X,Y,w,h,n=q[:1]); continue
        if o["nom"]=="starJumpBlock" and o.get("sinks"): ob("ETOILE",X,Y,w,h); continue
        if o["nom"]=="lightning":      # les eclairs de Farewell : un rectangle qui tue (ceux qui bougent ne sont pas suivis)
            if o["enfants"]: ob("ECLAIR",X,Y,w,h,o.get("moveTime") or 1,0,0,q[:1]); continue
            L.append(" ".join(map(str,["objet",T["KILL"],X+1,Y+1,w-2,h-2,0,0,1,0]))); continue
        if o["nom"]=="lightningBlock": ob("BOITE",X,Y,32,32,round((60+DECALE)*3.14159265/60,6)); continue
        if o["nom"]=="floatySpaceBlock" and carte=="LostLevels":
            if "LU" not in locals() or LU is None: LU=groupes_lune(s)
            ob("LUNE",X,Y,w,h,LU[0][(X,Y)],0,round(LUNES.get(f"{nom}|{LU[0][(X,Y)]}",0) if LUNE0 is None else LUNE0,4)); continue
        if o["nom"]=="jumpThru" and any(z["nom"]=="floatySpaceBlock" for z in s.objets):
            if "LU" not in locals() or LU is None: LU=groupes_lune(s)
            if (X,Y) in LU[1]: ob("JT",X,Y,w,5,0,-1-LU[1][(X,Y)]); continue
        if o["nom"]=="exitBlock" and X<depart[0]+4 and X+w>depart[0]-4 and Y<depart[1]+1 and Y+h>depart[1]-12: continue      # elle reapparait dedans : le mur ne devient solide qu'une fois sortie
        if o["nom"]=="templeCrackedBlock": ob("SOLID",X,Y,w,h); continue      # seul le chasseur de la salle peut les casser
        if o["nom"]=="crumbleWallOnRumble" and any("umble" in z["nom"] and not z.get("manualTrigger") for z in s.zones):
            Zr=[z for z in s.zones if "umble" in z["nom"] and not z.get("manualTrigger")]; cc=0
            for i_,z in enumerate(Zr[:8]):
                b2=sorted(e["x"]+s.x for e in z["enfants"][:2])
                if len(b2)==2 and b2[0]<=o["x"]<=b2[1] and not cc: cc=100+32*i_+[q for q in s.objets if q["nom"]=="crumbleWallOnRumble" and b2[0]<=q["x"]<=b2[1]].index(o)
            if not any(l.startswith("secousse") for l in L): L+=["secousse %d %d %d %d"%(z["x"],z["y"],z["width"],z["height"]) for z in Zr[:8]]
            ob("SOLID",X,Y,w,h,0,-9 if cc else 0,cc); continue
        if o["nom"]=="crumbleWallOnRumble" and nom=="j-00" and X>=49600: L.append(" ".join(map(str,["objet",T["KILL"],X+1,Y+1,w-2,h-2,0,0,1,0]))); continue      # ces murs-la s'effondrent quand la boite electrique casse
        if o["nom"] in("floatySpaceBlock","crumbleWallOnRumble"): ob("SOLID",X,Y,w,h); continue
        if o["nom"]=="eyebomb": k=f"{X},{Y}"; ob("POISSON",X,Y,12,10,POISSONS.get(k,0)-POISSONS0.get(k,0),0,POISSONS.get(k,0)); continue      # poisson-ballon : sa phase est mesuree dans la copie
        if o["nom"]=="darkChaser" and carte=="2-OldSite" and nom in RIVALES: ob("RIVALE",X,Y,0,0); continue      # le double malefique : il refait son chemin 92 images plus tard (24 de plus pour chaque suivant)
        if o["nom"]=="killbox": L.append(" ".join(map(str,["objet",T["KILL"],X,Y,w,32,0,1,0,0]))); continue
        if o["nom"]=="sinkingPlatform": ob("JT",X,Y,w,5,0,3); continue
        if o["nom"]=="trackSpinner": ob("POUSSIERE",X,Y,0,0,{"Slow":0,"Normal":1,"Fast":2}[o.get("speed") or "Normal"],0,PHASE_P+DECALE+({"Slow":27,"Normal":12,"Fast":9}[o.get("speed") or "Normal"] if o.get("startCenter") else 0),q[:1]); continue      # certaines partent du milieu
        if o["nom"]=="rotateSpinner": ob("POUSSIERE",X,Y,0,0,4 if o.get("clockwise") else 3,0,PHASE_P+DECALE-54,q[:1]); continue
        if o["nom"]=="friendlyGhost": ob("OSHIRO",int(s.x),int(s.y),int(s.w),int(s.h),int(carte.startswith("3-"))); continue      # Oshiro est la des le depart : il attend qu'elle bouge
        if o["nom"]=="badelineBoost": ob("ELAN",X,Y,0,0,int(bool(o.get("canSkip"))),int(o.get("lockCamera") is False),0,[(s.x+z["x"],s.y+z["y"]) for z in o.get("enfants",[])]); continue      # Badeline la lance, puis va au noeud suivant
        if o["nom"]=="seekerBarrier" and any(q["nom"]=="glider" for q in s.objets): ob("FILET",X,Y,o["width"],o["height"]); continue      # detruit les meduses
        if o["nom"]=="goldenBerry" and EVITE_DOREE: ob("KILL",X-7,Y-12,14,20); continue      # attraper la doree relancerait le chapitre au moindre rate
        if o["nom"]=="flingBird": ob("OISEAU",X,Y,0,0,int(bool(o.get("waiting"))),0,0,[(X,Y)]+q); continue
        if o["nom"]=="glider": ob("MEDUSE",X,Y,0,0,1 if o.get("bubble") else 0); continue
        if o["nom"]=="blockField": ob("CHAMP",X,Y,o["width"],o["height"]); continue      # posee la-dedans, une fraise ne se valide pas
        if o["nom"]=="booster": ob("BULLE",X,Y,0,0,int(bool(o.get("red")))); continue
        if o["nom"] in("dashSwitchV","dashSwitchH","templeGate") and "grille" in COULEURS: continue      # l'interrupteur a deja servi : la grille reste ouverte
        if o["nom"] in("dashSwitchV","dashSwitchH"):     # l'interrupteur et la grille la plus proche
            g=min((z for z in s.objets if z["nom"]=="templeGate"),key=lambda z:(z["x"]-X)**2+(z["y"]-Y)**2); k=sum("CRUMBLE" in l for l in L_c); L_c+=["CRUMBLE"]*2
            H_=o["nom"][-1]=="H"; ob("SOLID",X,Y,8 if H_ else 16,16 if H_ else 8,0,(-6 if o.get("leftSide") else -5) if H_ else -2 if o.get("ceiling") else -4,k); ob("SOLID",g["x"],g["y"],8,g["height"],0,-3,k+1); continue
        if o["nom"]=="templeGate" and o.get("type")=="NearestSwitch" and not any(z["nom"].startswith("dashSwitch") for z in s.objets): ob("SOLID",X,Y,8,o["height"]); continue      # aucun interrupteur dans la salle : elle reste fermee
        if o["nom"]=="templeGate" and o.get("type")=="NearestSwitch": continue
        if o["nom"]=="moveBlock": ob("MOTEUR",X,Y,w,h,["Left","Right","Up","Down"].index(o.get("direction") or "Right"),int(bool(o.get("fast")))); continue
        if o["nom"].startswith("triggerSpikes"): ob("PIQ",X,Y,o.get("width") or 0,o.get("height") or 0,{"Up":0,"Down":1,"Left":2,"Right":3}[o["nom"][13:]]); continue      # elles ne blessent que si elle revient la ou elle a deja touche
        if o["nom"]=="fallingBlock": ob("CHUTE",X,Y,w,h,int(o.get("climbFall",True))); continue
        if o["nom"]=="dreamBlock": ob("REVE",X,Y,w,h,60 if carte=="LostLevels" else 0,n=q[:1] if carte=="LostLevels" else ()); continue      # (ceux de Farewell font l aller-retour)
        if o["nom"]=="crumbleBlock": L.append(" ".join(map(str,["objet",T["SOLID"],X,Y,w,8,0,-1,sum("CRUMBLE" in l for l in L_c),0]))); L_c.append("CRUMBLE"); continue
        if o["nom"]=="crushBlock": ob("KEVIN",X,Y,w,h,{"Horizontal":1,"Vertical":2}.get(o.get("axes"),0),int(bool(o.get("chillout")))); continue
        if APPUYE and o["nom"] in("touchSwitch","switchGate"): continue
        if o["nom"]=="touchSwitch": L.append(" ".join(map(str,["objet",T["BOUTON"],X,Y,0,0,0,0,0,0]))); continue
        if o["nom"] in("redBlocks","greenBlocks","yellowBlocks"):      # le desordre du chapitre 3 : solide tant que sa couleur n'est pas rangee
            if o["nom"][:-6] not in COULEURS: BAZAR.append((X,Y,w,h))
            continue
        if o["nom"]=="clutterDoor":      # porte d'Oshiro : elle se ferme quand sa couleur est rangee
            if o["type"].lower() in COULEURS: ob("SOLID",X,Y,32,32)
            continue
        if o["nom"]=="dashBlock" and nom=="00-d" and carte.startswith("3-C"): continue      # Oshiro casse le plafond de la suite pendant la scene
        if o["nom"]=="colorSwitch": ob("SOLID",X,Y,32,16); continue
        if o["nom"]=="lockBlock":
            if "cle" not in COULEURS: ob("SOLID",X,Y,32,32)
            continue
        if o["nom"] in ANODINS: continue
        if o["nom"]=="switchGate": ob("GRILLE",X,Y,w,h,n=q[:1]); continue
        if t is None: inconnus.add(o["nom"]); continue
        a=b_=c=0; n=[]; w,h=o.get("width") or 0,o.get("height") or 0
        if t=="REFILL": a=int(bool(o.get("oneUse")))      # cristal a usage unique (Farewell)
        if t=="REFILL" and o.get("twoDash"): t="REFILL2"
        if t=="TOGGLE": a,b_=int(bool(o.get("onlyFire"))),int(bool(o.get("onlyIce")))
        if t=="LAVE": a=int(bool(o.get("intro")))
        if t=="BUMPER": b_=PHASES.get((nom,o["x"],o["y"]),0); w=int(evite); a=int(carte[0]!="9")
        if t=="CASS" and evite==1:
            L.append(" ".join(map(str,["objet",T["KILL"],o["x"]-1,o["y"]-1,w+2,h+2,0,0,0,0]))); continue
        if t=="CASS": a=o.get("index") or 0
        if t=="SPINNER": a=int(bool(o.get("attachToSolid")))
        if t=="PLUME": a,b_=int(bool(o.get("singleUse"))),int(bool(o.get("shielded")))
        if t=="BOOSTER": a,b_=int(bool(o.get("left"))),int(bool(o.get("notCoreMode")))      # notCoreMode : toujours de la glace
        if t=="FIRE":
            n=[(o["x"],o["y"])]+[(e["x"]+s.x,e["y"]+s.y) for e in o["enfants"]]; a,b_,c=o["amount"],o["offset"],o["speed"]; w=int(bool(o.get("notCoreMode")))
        if t=="BUMPER" and o["enfants"]: inconnus.add("bigSpinner mobile")
        L.append(" ".join(map(str,["objet",T[t],o["x"],o["y"],w,h,a,b_,c,len(n),*(v for p in n for v in p)])))
    for o in s.zones:
        if o["nom"]=="windTrigger": v=VENTS.get(o["pattern"],(0,2)); L.append(" ".join(map(str,["objet",T["VENT"],o["x"],o["y"],o["width"],o["height"],v[0],v[1],0,0])))
        if o["nom"]=="windAttackTrigger": L.append(" ".join(map(str,["objet",T["NEIGE"],o["x"],o["y"],o["width"],o["height"],0,0,0,0])))
        if o["nom"]=="oshiroTrigger" and o.get("state"): L.append(" ".join(map(str,["objet",T["OSHIRO"],o["x"],o["y"],o["width"],o["height"],0,0,0,0])))
    if but: L.append(" ".join(map(str,["objet",T["BUT"],*but,int(tuple(but[2:])==(12,12)),0,0,0]))); L[1]="cible "+" ".join(map(str,but))
    if s.regard!=(0,0): L.append("regard %g %g"%s.regard)
    if "OnOff" in s.vent: L.append("vent %d 0"%(-800 if s.vent.startswith("Left") else 800)); L.append("rythme %d"%(121 if s.vent.endswith("Fast") else 181))
    if FENETRE:      # tres longue salle : on ne garde que les objets du troncon en cours (memoire et vitesse)
        fx,fy,fw,fh=FENETRE; L=[l for l in L if not l.startswith("objet ") or l.startswith(f"objet {T['ELAN']} ") or (lambda v:v[0]<fx+fw and v[0]+v[2]>fx and v[1]<fy+fh and v[1]+v[3]>fy)([float(z) for z in l.split()[2:6]])]
        N_={}; pre=f"objet {T['LUNE']} "      # les groupes de blocs de lune sont renumerotes
        for i,l in enumerate(L):
            if l.startswith(pre): v=l.split(); v[6]=str(N_.setdefault(v[6],len(N_))); L[i]=" ".join(v)
        for i,l in enumerate(L):      # et les planches accrochees dessus suivent leur nouveau numero
            v=l.split()
            if v and v[0]=="objet" and v[1]==str(T["JT"]) and float(v[7])<0: g=N_.get(str(int(-float(v[7])-1))); v[7]=str(-g-1 if g is not None else 0); L[i]=" ".join(v)
    for x in INTERDIT: L.append(" ".join(map(str,["objet",T["KILL"],*x,0,0,0,0])))      # un detour dont on ne veut pas (cachette, mauvaise sortie)
    if VENT0 is not None: L.append("vent %g %g"%(tuple(VENT0) if isinstance(VENT0,(list,tuple)) else (VENT0,0)))      # le vent mesure au point de depart (elle reapparait dans une zone de vent)
    elif VENTS.get(s.vent): L.append("vent "+" ".join(map(str,VENTS[s.vent])))
    if carte=="LostLevels" and nom in BLOCS: L.append("blocs %d %g %d %d"%BLOCS[nom]+f" {ATT.get(nom,0)}")
    if TENIR: L.append('tenir 1')
    for x_,y_ in APPORT.get(nom,[]): L.append(" ".join(map(str,["objet",T["MEDUSE"],x_,y_,0,0,0,0,0,0])))      # une meduse apportee de la salle d'avant
    if ATT.get(nom) and not (carte=="LostLevels" and nom in BLOCS): L.append(f"patience {ATT[nom]}")
    if nom.startswith("space"): L.append("espace"+("\nenroule -4474" if carte=="9H-Core" else ""))
    if BAZAR:      # des centaines de petits blocs fixes, alignes sur la grille : on les y dessine directement
        i=next(i for i,l in enumerate(L) if l.startswith("grille ")); g=list(map(int,L[i].split()[1:])); 
        if "\n" in L[i]: raise SystemExit("grille en une seule ligne")
        T_=[list(l) for l in L[i+1:i+1+g[3]]]
        for X,Y,w,h in BAZAR:
            for a in range(w//8):
                for b in range(h//8):
                    x,y=(X-g[0])//8+a,(Y-g[1])//8+b
                    if 0<=y<g[3] and 0<=x<g[2]: T_[y][x]="#"
        L[i+1:i+1+g[3]]=["".join(l) for l in T_]
    f=sortie or f"{R}/simulateur/mondes/{carte}_{nom}.txt"; os.makedirs(os.path.dirname(f),exist_ok=True); open(f,"w").write("\n".join(L)+"\n"); return f,inconnus
RECOMMENCER=[(4,["S"]),(20,[]),(4,["D"]),(10,[]),(4,["O"])]
PASSER=[(4,["S"]),(20,[]),(4,["D"]),(10,[]),(4,["O"]),(200,[])]     # pause, puis "passer la scene"
SCENES={("5","b-00"):[(60,["R"]),(60,[])],("5","c-01"):[(60,["R"]),(60,[])],("3","roof00"):[(60,[])],("10","j-16"):[(60,[])]}
CHARGE={("10","intro-02-launch"):(2016,-544),("3","roof00"):(1872,-704)}     # apres la scene, le jeu deplace lui-meme le point de reapparition     # une scene se declenche : on y va, on la passe, puis on recommence la salle
if os.path.exists(R+"/simulateur/scenes.json"):      # les scenes ou il faut un vrai trajet pour y aller
    import json; SCENES.update({tuple(k.split("|")):[tuple(x) for x in v] for k,v in json.load(open(R+"/simulateur/scenes.json")).items()})
def scene(ch,salle,depart):      # la scene depend parfois du point de depart dans la salle
    return SCENES.get((ch,salle,"%d,%d"%tuple(depart)) if depart else None) or SCENES.get((ch,salle))
RIVALES=("4","5","6","7","8","9","10")      # chapitre 2 : les salles ou le double la poursuit
def prelude(ch,p,console=None):
    """comment placer Madeline dans une copie, 60 images apres sa reapparition ; en mode glace, il faut recommencer la salle une fois. -> (debut, avant)"""
    c9=ch.startswith("9"); d=("console hearts 15\n" if c9 else "")+(console or f"console load {ch}")+" %s %s"%tuple(CHARGE.get((ch,p.get("salle")),p["depart"]))
    if p.get("drapeaux"): d+="\n30\nEvalLua local n=require('#TAS.EverestInterop.Lua.LuaHelpers') local s=n.GetLevel().Session "+" ".join(f"s:SetFlag('{x}',true)" for x in p["drapeaux"])     # ce qui est deja ouvert dans la partie
    if ch=="2": d+="\n30\nEvalLua local s=require('#TAS.EverestInterop.Lua.LuaHelpers').GetLevel().Session local i=s.Inventory i.DreamDash=true s.Inventory=i"+(" s.LevelFlags:Add('3') s:SetFlag('evil_maddy_intro',true)" if p.get("salle") in RIVALES else ""); p={**p,"retry":1}     # les blocs de reve dorment jusqu'au miroir
    if ch=="10" and p.get("salle")=="intro-02-launch": d+="\n30\nEvalLua local s=require('#TAS.EverestInterop.Lua.LuaHelpers').GetLevel().Session local i=s.Inventory i.Dashes=2 s.Inventory=i"; p={**p,"retry":1}      # pendant l'intro de Farewell elle a deux elans
    if p.get("drapeaux"): p={**p,"retry":1}
    sc=scene(ch,p.get("salle"),p.get("depart"))
    if sc:
        av=[]
        for x in sc: av+=PASSER+RECOMMENCER+[(124,[])] if x[0]=="passer" else [x]      # plusieurs scenes de suite : on les passe une par une
        return d+"\n60",av+PASSER+RECOMMENCER+[(124+p.get('attente',0),[])]
    if p.get("froid"): return d+"\n20\nconsole core 2 true\n20",RECOMMENCER+[(124+p.get('attente',0),[])]
    if "resort_theo" in (p.get("drapeaux") or []): return d+"\n40",RECOMMENCER+[(124,[])]+RECOMMENCER+[(124+p.get('attente',0),[])]      # au chargement la scene de Theo part toute seule : le premier passage la saute, le second recommence vraiment
    return (d+"\n40",RECOMMENCER+[(124+p.get('attente',0),[])]) if p.get("retry") else (d,[(60,[])])
KR,KL,KU,KD,KJ,KX,KG,PJ,PX,KDM=[1<<i for i in range(10)]
def bits(m):
    """mouvements [(images, touches)] -> une valeur par image"""
    o=[]; av=set()
    for n,t in m:
        t=set(t)
        for i in range(n):
            neufs=t-av; av=t; k=0
            for l,b in (("R",KR),("L",KL),("U",KU),("D",KD),("G",KG)): k|=b*(l in t)
            if t&set("JK"): k|=KJ
            if t&set("XCZV"): k|=KX
            if neufs&set("JK"): k|=PJ
            if neufs&set("XCZV"): k|=PX|(KDM if neufs&set("ZV") else 0)
            o.append(k)
    return o
