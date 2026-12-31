import os,sys,json,math; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
import bot,cartes
s="c-01"; m=[(n,t) for n,t in json.load(open("essais/ch9s_c-01_c-02_3680_-2040.json"))]; E=bot.Equipe(); r=E.explorer("console hearts 15\nconsole load 9 3680 -2040",[(60,[])],s,[[([],[m])]],True,(),("FireBall",)); ims=list(r)[0][0][1]
S=cartes.lire_carte("9-Core")[s]; O=[o for o in S.objets if o["nom"]=="fireBall"]
def rail(o):
    n=[(o["x"],o["y"])]+[(e["x"]+S.x,e["y"]+S.y) for e in o["enfants"]]; cum=[0]
    for a,b in zip(n,n[1:]): cum.append(cum[-1]+math.dist(a,b))
    return n,cum
def place(o,p):
    n,cum=rail(o); p=p%1*cum[-1]; k=next(k for k in range(1,len(n)) if p<=cum[k]); u=(p-cum[k-1])/(cum[k]-cum[k-1]); return n[k-1][0]+(n[k][0]-n[k-1][0])*u,n[k-1][1]+(n[k][1]-n[k-1][1])*u
for o in O: print(o["x"],o["y"],o["amount"],o["speed"],o["offset"],rail(o)[0])
o=O[0]; L=rail(o)[1][-1]; prec=None
for t in range(100,150):
    P=ims[t]["places"]; f=min(((sum(min(math.dist(place(o,i/o["amount"]+o["offset"]/o["amount"]+f/L*o["speed"]),q) for q in P) for i in range(o["amount"])),f) for f in [k/10 for k in range(1300,1800)])); print((t,ims[t]["noyau"],ims[t]["temps"],f[1],round(f[0],1)),end=" ")
