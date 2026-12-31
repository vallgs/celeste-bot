"""feu.py <salle> <x> <y> [cold] : ou sont les boules de feu dans le jeu, et dans le simulateur, au fil des images"""
import os,sys; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
from bot import *; import cartes,math
s,x,y=sys.argv[1:4]; E=Equipe(); r=E.explorer(f"console hearts 15\nconsole load 9 {x} {y}",[(60,[])],s,[[([],[[(60,[])]])]],True,(),("FireBall",)); ims=list(r)[0][0][1]
S=cartes.lire_carte("9-Core")[s]; print(len(ims),"images",ims[0]["noyau"])
for o in S.objets:
    if o["nom"]!="fireBall": continue
    n=[(o["x"],o["y"])]+[(e["x"]+S.x,e["y"]+S.y) for e in o["enfants"]]; cum=[0]
    for a,b in zip(n,n[1:]): cum.append(cum[-1]+math.dist(a,b))
    def place(p):
        p=p%1*cum[-1]; k=next(k for k in range(1,len(n)) if p<=cum[k]); u=(p-cum[k-1])/(cum[k]-cum[k-1]); return n[k-1][0]+(n[k][0]-n[k-1][0])*u,n[k-1][1]+(n[k][1]-n[k-1][1])*u
    for t in (0,30,59):
        P=ims[t]["places"]; best=min(((sum(min(math.dist(place(i/o["amount"]+o["offset"]/o["amount"]+f/60*60/cum[-1]*o["speed"]),q) for q in P) for i in range(o["amount"])),f) for f in [k/2 for k in range(0,400)])); print(o["id"],"image",t,"boules vues",len(P),"meilleur retard (images)",best[1],"erreur",round(best[0]/o["amount"],2))
