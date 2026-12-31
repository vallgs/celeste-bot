"""compare.py <carte> <chapitre> <salle> <suite> <x> <y> <n essais> [graine] : memes touches dans le vrai jeu et dans le simulateur ; dit ou ils se separent"""
import os,sys,random,subprocess,json; os.environ.setdefault("COPIES","1,2,3"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
from bot import *; from monde import *
def simuler(f,m):
    p=f"/tmp/sim_{os.getpid()}_{random.random()}.txt"; open(p,"w").write(" ".join(map(str,bits(m)))); o=subprocess.run(["simulateur/rejouer",f,p],capture_output=True,text=True).stdout.splitlines(); os.remove(p); return [l.split() for l in o]
def hasard(n):
    m=[]; H=[["R"],["L"],["U"],["D"],["R","U"],["L","U"],["R","D"],["L","D"],[]]; b="J"; x="X"
    for _ in range(n):
        d=random.choice(H); h=random.random(); 
        if h<.3: b="K" if b=="J" else "J"; m.append((random.choice((2,5,9,14)),d+[b]))
        elif h<.5: x="C" if x=="X" else "X"; m.append((random.choice((6,10,15)),d+[x])); 
        elif h<.65: m.append((random.choice((5,12,25)),[k for k in d if k in "RLUD"]+["G"]))
        else: m.append((random.choice((3,8,15)),d))
    return m
FROID={}
def comparer(E,H,console,x,y,f,m,voir=0):
    deb,av=prelude(console.split()[-1],{"depart":(x,y),"froid":FROID.get((x,y))},console); vrai=E.essayer(deb,av,m); S=simuler(f,m)
    for i,(a,b) in enumerate(zip(vrai,S)):
        if a['salle']!=vrai[0]['salle']: return (None if b[8]=='1' or b[9]=='1' or S[i-1][8]=='1' else i),vrai,S
        if b[8]=='1' and i+1<len(vrai) and vrai[i+1]['salle']!=vrai[0]['salle']: return None,vrai,S
        if a["mort"] and b[8]=="1": return None,vrai,S
        ok=abs(a["x"]-float(b[0]))<.06 and abs(a["y"]-float(b[1]))<.06 and abs(a["vx"]-float(b[2]))<.6 and abs(a["vy"]-float(b[3]))<.6 and bool(a["mort"])==(b[8]=="1")
        if not ok: return i,vrai,S
        if a["mort"] or b[9]=="1": return None,vrai,S
    return None,vrai,S
if __name__=="__main__":
    carte,ch,fj,n=sys.argv[1:5]; graine=int(sys.argv[5]); choix=sys.argv[6:]; Z=json.load(open(fj)); E=Equipe(); H="console hearts 15\n" if ch=="9" else ""; random.seed(graine); J=[]
    for k in choix:
        p=Z[k]; x,y=p["depart"]; FROID[(x,y)]=p.get('froid'); f,inc=monde(carte,k.split('_')[0],p["suite"],(x,y),2 if ch=="9" else 1,int(ch=="9"),int(p.get("froid",0)))
        if inc-{"player"}: print(k,"objets ignores",inc-{"player"})
        J+=[(k,x,y,f,hasard(14)) for _ in range(int(n))]
    bon={}
    for (k,x,y,f,m),(i,v,S) in zip(J,E.bras.map(lambda j:comparer(E,H,f"console load {ch}",j[1],j[2],j[3],j[4]),J)):
        b=bon.setdefault(k,[0,0,0]); b[1]+=1; b[2]+=len(S) if i is None else i
        if i is None: b[0]+=1; continue
        T=[t for q,t in m for _ in range(q)]; print(f"-- {k} ecart a l'image {i}, touches {[''.join(t) for t in T[max(0,i-3):i+1]]}")
        for j in range(max(0,i-1),min(i+2,len(v),len(S))): print("  jeu",round(v[j]["x"],2),round(v[j]["y"],2),round(v[j]["vx"],1),round(v[j]["vy"],1),v[j]["mode"],v[j]["dashs"],v[j]["sol"],v[j]["mort"],v[j]["noyau"],"| sim",*S[j])
    print({k:f"{b[0]}/{b[1]}, {b[2]} images" for k,b in bon.items()})
