"""feu2.py <salle> <x> <y> <solution.json> <a> <b> : l'horloge des boules, jeu contre simulateur"""
import os,sys,json,math,subprocess; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
import bot,cartes; from monde import *
s,x,y,f,a,b=sys.argv[1:7]; a,b=int(a),int(b); m=[(n,t) for n,t in json.load(open(f))]; p=json.load(open("essais/salles_8A.json"))[s]
ims=list(bot.Equipe().explorer(f"console hearts 15\nconsole load 9 {x} {y}",[(60,[])],s,[[([],[bot.couper(m,b+2)])]],True,(),("FireBall",)))[0][0][1]
w,_=monde("9-Core",s,p["suite"],p["depart"],2,1,int(p.get("froid",0)),"/tmp/feu2.txt",p.get("but")); open("/tmp/feu2_t.txt","w").write(" ".join(map(str,bits(m)))); S=[l.split() for l in subprocess.run(["simulateur/r3",w,"/tmp/feu2_t.txt"],capture_output=True,text=True).stdout.splitlines()]
S0=cartes.lire_carte("9-Core")[s]; o=[o for o in S0.objets if o["nom"]=="fireBall"][0]; n=[(o["x"],o["y"])]+[(e["x"]+S0.x,e["y"]+S0.y) for e in o["enfants"]]; cum=[0]
for u,v in zip(n,n[1:]): cum.append(cum[-1]+math.dist(u,v))
def pl(q):
    q=q%1*cum[-1]; k=next(k for k in range(1,len(n)) if q<=cum[k]); u=(q-cum[k-1])/(cum[k]-cum[k-1]); return n[k-1][0]+(n[k][0]-n[k-1][0])*u,n[k-1][1]+(n[k][1]-n[k-1][1])*u
av=None
for i in range(a,min(b,len(ims))):
    P=ims[i]["places"]; v=float(S[i][13]); e,g=min((min(math.dist(pl(g/cum[-1]*o["speed"]+o["offset"]/o["amount"]),q) for q in P),g) for g in [v+k/20 for k in range(-160,161)])
    d=round(g-v,2)
    if d!=av: print(i,ims[i]["noyau"],"horloge sim",v,"jeu",round(g,2),"ecart",d,"err",round(e,2),"cold sim",S[i][7]); av=d
