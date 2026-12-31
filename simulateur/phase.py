"""phase.py : ou en sont les poussieres qui font l'aller-retour, a la fin d'un trajet joue dans la copie. phase(q,debut,avant,mouvements,salle de la carte) -> decalage a donner au simulateur, ou None"""
import math,re
MO=(.9,.4,.3); PA=(.3,.2,.6); D0=0.0166667
def place(o,n,v,T):
    na,np_=math.ceil(MO[v]/D0-.001),math.ceil(PA[v]/D0-.001); P=na+np_; z=T%(2*P); u=min(1,z*D0/MO[v]) if z<P else 1-min(1,(z-P)*D0/MO[v]); E=.5-.5*math.cos(math.pi*u); return o[0]+(n[0]-o[0])*E,o[1]+(n[1]-o[1])*E
def mesure(q,debut,avant,m,s):
    import os
    L=[o for o in s.objets if o["nom"]=="trackSpinner"]
    if not L: return None
    os.environ["SUIVRE"]="DustTrackSpinner TrackSpinner BladeTrackSpinner StarTrackSpinner"
    try: q.essayer(debut,avant,m)
    finally: os.environ["SUIVRE"]=""
    T=[l for l in open(q.mesures).read().split("\n") if l.strip()][-30:]; V=[[tuple(map(float,p)) for p in re.findall(r"TrackSpinner: (-?[\d.]+), (-?[\d.]+)",l)] for l in T]
    S=[((o["x"],o["y"]),next((s.x+e["x"],s.y+e["y"]) for e in o["enfants"] if e["nom"]=="node"),{"Slow":0,"Normal":1,"Fast":2}[o.get("speed") or "Normal"]) for o in L]; mieux=None
    for t in range(0,2*36*5):
        err=0
        for j,vus in enumerate(V):
            for (a,b,v) in S:
                x,y=place(a,b,v,t-(len(V)-1-j)); err+=min([math.hypot(x-p,y-r) for p,r in vus] or [50])
        if mieux is None or err<mieux[0]-1e-6: mieux=(err,t)
    return mieux[0]/len(V)/len(S),mieux[1]
if __name__=="__main__":
    import os,sys,json,fcntl; os.environ["COPIES"]="1"; sys.path[:0]=[".","simulateur"]; import bot,cartes; from monde import prelude
    P=json.load(open("essais/parcours_fr3z.json")); a=P["11"]; v=open("/tmp/copie1.verrou","w"); fcntl.flock(v,fcntl.LOCK_EX); q=bot.Equipe().libres.get(); s=cartes.lire_carte("3-CelestialResort")["00-b"]
    d,p0=prelude("3",{"salle":"00-b","depart":[2088,-136],"retry":1}); print("apres recommencer",mesure(q,d,[],p0,s)); print("encore",mesure(q,d,[],p0+[(17,[])],s))
    av=a["m"]+[[16,a["m"][-1][1]],[60,[]]]; d,p0=prelude("3",{"salle":a["salle"],"depart":a["depart"],"retry":1}); print("colle",mesure(q,d,p0,[(n,t) for n,t in av],s))
