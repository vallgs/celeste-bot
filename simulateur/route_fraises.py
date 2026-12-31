"""route_fraises.py <nom> [point] : transforme essais/parcours_<nom>.json en trajet pour communaute.py.
Une fraise = une partie : elle la prend, se pose, attend qu'elle soit acquise ; "recommencer la salle" la ramene ensuite au depart de la partie suivante."""
import os,sys,json; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur",R+"/copies/outils"]; os.chdir(R)
import bot,cartes; from monde import prelude,RECOMMENCER,PASSER,SCENES,scene,CHARGE,BLOCS; PAUSE_BLOCS={1:80,1.25:80,.8:140,.7:240}; from partie_de import partie_de
nom=sys.argv[1]; point=int(sys.argv[2]) if len(sys.argv)>2 else 0; F=json.load(open(f"essais/parcours_{nom}.cfg")); P=json.load(open(f"essais/parcours_{nom}.json")); C=cartes.lire_carte(F["carte"]); q=bot.Equipe().libres.get()
vues=set(); MOBILES=("fireBall","bigSpinner","trackSpinner","rotateSpinner","sandwichLava","darkChaser","movingPlatform","eyebomb"); sortie=[]
import fcntl; verrou=open('/tmp/copie1.verrou','w'); fcntl.flock(verrou,fcntl.LOCK_EX)     # une seule chose a la fois sur la copie
P={k:v for k,v in P.items() if int(k)<=max([int(k) for k,v in P.items() if v["etape"][0]=="*"] or [10**6])}; P={k:v for k,v in P.items() if k not in os.environ.get("SAUTE","").split(",")}     # rien a jouer apres la derniere fraise
for k in sorted(P,key=int):
    a=P[k]; drap=a.get("drapeaux") or F.get("reglages",{}).get(k,{}).get("drapeaux")
    if a.get("avant"): sortie.pop(); a={**a,"m":a["avant"]+a["m"],"depart":a["base"],"salle":a["salle_base"]}      # colle a la partie d'avant : une seule partie pour les deux
    rythme=any(o["nom"] in MOBILES for o in C[a["salle"]].objets) or bool(a["froid"]) or "OnOff" in C[a["salle"]].vent or F["carte"]=="LostLevels"      # Farewell : blocs flottants, blocs de reve... tout depend du temps ecoule depuis la reapparition
    deb,_=prelude(F["chapitre"],{"froid":a["froid"],"depart":a["depart"],"retry":0,"drapeaux":drap},F.get("console")); m=[(n,t) for n,t in a["m"]]; fraise=a["etape"][0]=="*"
    sc=scene(F["chapitre"],a["salle"],a["depart"]) if (a["salle"],tuple(a["depart"])) not in vues else None; vues.add((a["salle"],tuple(a["depart"])))      # une scene dans cette salle : on marche jusqu'a elle, puis on la passe
    morceaux=[[]]
    for x in sc or []:
        if x[0]=="passer": morceaux.append([])
        else: morceaux[-1].append((x[0],sorted(x[1])))
    for j,l in enumerate(morceaux if sc and any(x[0]!="passer" and x[1] for x in sc) else []):
        w=partie_de(q,"console load "+F["chapitre"]+" %s %s"%tuple(CHARGE.get((F["chapitre"],a["salle"]),a["depart"])),l,False,point); w.update(cle=f"s{j}",etape="scene",**({"apres_scene":1} if j else {}))
        if j: d2,av=prelude(F["chapitre"],{"salle":a["salle"],"froid":0,"depart":a["depart"],"retry":0},F.get("console")); w["chrono"]=[z["temps"] for z in q.essayer(d2,sum([[tuple(y) for y in m]+PASSER+RECOMMENCER+[(124,[])] for m in morceaux[:j]],[]),l)][-sum(n for n,_ in l):]
        sortie.append(w)
    if sc: deb="console load "+F["chapitre"]+" %s %s"%tuple(a["depart"])
    w0=PAUSE_BLOCS.get(BLOCS[a["salle"]][1],80) if F["carte"]=="LostLevels" and a["salle"] in BLOCS else 60      # blocs musicaux : la meme place dans le rythme que pendant la recherche
    r=partie_de(q,deb,([(w0,[])]+RECOMMENCER+[(124,[])] if rythme else [])+m+([(45,m[-1][1] if m[-1][1]==["D"] else [])] if fraise and not a.get("vite") else [] if fraise else [(16,m[-1][1])]+[(n,t) for n,t in F.get("reglages",{}).get(k,{}).get("apres",[])]),False,point)
    if sc or drap or F["chapitre"]=="2":      # le chrono et la fin se lisent apres la scene (ou une fois les grilles ouvertes, les reves reveilles)
        d2,av=prelude(F["chapitre"],{"salle":a["salle"],"froid":a["froid"],"depart":a["depart"],"retry":0,"drapeaux":drap},F.get("console")); im=q.essayer(d2,av,[(300,[])]+[tuple(x) for x in r["mouvements"]]); im=im[300:]; r["chrono"]=[z["temps"] for z in im]
        print("   en vrai :",im[-1]["salle"],round(im[-1]["x"]),round(im[-1]["y"]),"MORT" if any(z["mort"] for z in im) else "vivante")
    if not fraise and not rythme:      # apres un changement de salle on attend trois secondes : elle ne doit pas retomber dans la salle d'avant
        d3,a3=prelude(F["chapitre"],{"salle":a["salle"],"froid":a["froid"],"depart":a["depart"],"retry":0,"drapeaux":drap},F.get("console")); base=[tuple(x) for x in r["mouvements"]]; but=a["salle"] if a["etape"][0] in "@!" else a["etape"][1:].split("@")[0]
        def tient(q3): w=q.essayer(d3,a3,base+q3+[(200,[])]); return len(w)>150 and w[-1]["salle"]==but and not any(z["mort"] for z in w[-190:])
        if not tient([]):
            for q3 in [[(n,t)] for n in (12,20,30,45) for t in (["L"],["R"],["J","L"],["J","R"],["G","L"],["G","R"])]+[[(n,[]),(14,sorted(["U","X"]+v)),(30,h)] for n in (6,14) for v in ([],["L"],["R"]) for h in (["L"],["R"],["G","L"],["G","R"])]:
                if tient(q3) and tient([(q3[0][0]+3,q3[0][1])]+q3[1:]) and tient([(max(1,q3[0][0]-3),q3[0][1])]+q3[1:]):
                    w=q.essayer(d3,a3,base+q3); m2=base+[(n,sorted(t)) for n,t in q3]; L=sum(n for n,_ in m2); r["mouvements"]=m2; r["chrono"]=[z["temps"] for z in w[-L:]]; print("   elle retombait : je finis avec",q3); break
            else: w=tient.__globals__["q"].essayer(d3,a3,base+[(200,[])]); print("   ATTENTION : elle ne reste pas dans",but,len(w),[(z["salle"],round(z["x"]),round(z["y"])) for z in w[-200::40]],"mort" if any(z["mort"] for z in w[-190:]) else "")
    N=sum(n for n,_ in r["mouvements"]); c=r["chrono"]
    if len(c)<N:      # la copie n'ecrit rien pendant le rechargement : on comble le trou
        i=next((i for i in range(1,len(c)) if c[i]<c[i-1]),None)
        if i and not rythme: d2,av=prelude(F["chapitre"],{"salle":None,"froid":a["froid"],"depart":a["depart"],"retry":0},F.get("console")); c[:]=[z["temps"] for z in q.essayer(d2,av,[tuple(x) for x in r["mouvements"]])][:N]      # premiere salle : le chrono du trajet lui-meme, sans le rechargement
        elif i: c[i:i]=[0]*(N-len(c)); r["repart"]=True      # premiere salle du chapitre : le chrono repart de zero
        else: i=max(range(1,len(c)),key=lambda i:c[i]-c[i-1]); c[i:i]=[c[i-1]+1+k for k in range(N-len(c))]
    r.update(cle=k,etape=a["etape"]); r.update({"vite":1} if a.get("vite") else {}); r.update({"scene":1} if sc and len(sortie)==0 else {"apres_scene":1} if sc else {}); r.update({"recalages":[[w0+42,w0+166]]} if rythme else {}); sortie.append(r)
if F["carte"]=="LostLevels": sortie[-1]["troncon"]=1      # Farewell se joue morceau par morceau
json.dump({"parties":sortie},open(f"copies/tas-communaute/trajets/{nom}.json","w")); print(nom,len(sortie),"parties,",sum(r["etape"][0]=="*" for r in sortie),"fraises")
if point: import subprocess; fcntl.flock(verrou,fcntl.LOCK_UN); print(subprocess.run([".venv/bin/python","essais/premiere_partie.py",nom],capture_output=True,text=True).stdout.strip())
