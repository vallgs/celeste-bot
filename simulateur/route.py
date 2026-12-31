"""route.py <config.json> [parties...] : la route d'une face pour communaute.py, une partie par point de reapparition. Sans argument : tout ; sinon refait seulement ces parties.
config : {"traj","carte","chapitre","console","salles","ordre":[...], "points":{debut de nom: checkpoint}, "mains":{partie: {"depart":[x,y],"m":[...]}} (parties ecrites a la main)}"""
import os,sys,json; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur",R+"/copies/outils"]; os.chdir(R)
import bot,cartes; from monde import prelude,RECOMMENCER; from partie_de import partie_de
F=json.load(open(sys.argv[1])); t=F["traj"]; Z=json.load(open(F["salles"])); C=cartes.lire_carte(F["carte"]); q=bot.Equipe().libres.get(); T=f"copies/tas-communaute/trajets/{t}.json"
def point(s): return next((v for k,v in sorted(F.get("points",{}).items(),key=lambda x:-len(x[0])) if s.startswith(k)),0)
def faire(s):
    base=s.split("_")[0]; M=F.get("mains",{}).get(s)
    if M: return partie_de(q,f"{F['prefixe']}{F['console']} {M['depart'][0]} {M['depart'][1]}",M["m"],False,point(s))
    f=f"essais/bis_{t}_{s}.json"; D=json.load(open(f if os.path.exists(f) else f"essais/final_{t}_{base}.json"))
    rythme=any(o["nom"] in("fireBall","bigSpinner","trackSpinner","rotateSpinner","sandwichLava","darkChaser") for o in C[base].objets); p={"froid":D["froid"],"depart":D["depart"],"retry":0}
    premiere=rythme and s==F["ordre"][0]     # la, "recommencer la salle" remet aussi le chrono a zero
    deb,_=prelude(F["chapitre"],p,F["console"]); deb=F.get("prefixe","")+F["console"] if premiere else deb; m=[(n,k) for n,k in D["m"]]; r=partie_de(q,deb,([(60,[])]+RECOMMENCER+[(124,[])] if rythme else [])+m+([] if D.get("but") and D["suite"]!=base else [(16,m[-1][1])]),False,point(s),F.get("rythmes",{}).get(s,{}).get("copie",600))
    if s in F.get("rythmes",{}): r["rythme"]=F["rythmes"][s]
    if rythme: r["recalages"]=[[102,226]]
    if premiere:      # pendant l'ecran noir la copie ne note rien : on remplit le trou avec des zeros, sinon tout est decale
        r["repart"]=True; c=r["chrono"]; i=next(i for i in range(1,len(c)) if c[i]<c[i-1]); c[i:i]=[0]*(sum(n for n,_ in r["mouvements"])-len(c))
    return r
if __name__=="__main__":
    O=F["ordre"]; P={p.get("cle",p["salle"]):p for p in json.load(open(T))["parties"]} if os.path.exists(T) else {}
    for s in sys.argv[2:] or O:
        try: P[s]=faire(s); P[s]["cle"]=s
        except FileNotFoundError as e: print("manque",s,e.filename)
    json.dump({"parties":[P[s] for s in O if s in P]},open(T,"w")); print([s for s in O if s not in P] or "route complete",len(P))
