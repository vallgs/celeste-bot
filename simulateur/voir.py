"""voir.py <traj> <carte> <chapitre> <salles.json> <salle> <solution.json> : la meme solution dans le jeu et dans le simulateur, premier ecart"""
import os,sys,json,subprocess; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
from monde import *; import bot
traj,carte,ch,fz,k,f=sys.argv[1:7]; Z=json.load(open(fz)); p=Z[k]; s=p.get('salle') or k.split('_')[0]; import monde as Mo; Mo.COULEURS=set(p.get('ouvert',[])); c9=ch.startswith("9"); w,_=monde(carte,s,p["suite"],p["depart"],int(p.get("dashs",2 if c9 else 1)),int(p.get("sans",c9)),int(p.get("froid",0)),None,p.get("but"),int(p.get("evite",0))); m=(lambda d:[(n,t) for n,t in (d["m"] if isinstance(d,dict) else d)])(json.load(open(f))) if f.endswith('.json') else __import__('trouver').mouvements([int(v) for v in open(f).read().split()])
im=bot.Equipe().essayer(*prelude(ch,p,os.environ.get("CONSOLE")),m)
open("/tmp/voir.txt","w").write(" ".join(map(str,bits(m)))); S=[l.split() for l in subprocess.run(["simulateur/rejouer",w,"/tmp/voir.txt"],capture_output=True,text=True).stdout.splitlines()]; T=[t for q,t in m for _ in range(q)]; n=0
for i,(a,b) in enumerate(zip(im,S)):
    if abs(a["x"]-float(b[0]))>.06 or abs(a["y"]-float(b[1]))>.06 or a["mort"]!=(b[8]=="1") or abs(a["vy"]-float(b[3]))>1:
        for j in range(max(0,i-4),min(len(S),len(im),i+4)): z=im[j]; print(j,"".join(T[j]),"jeu",z["x"],z["y"],round(z["vx"]),round(z["vy"]),z["mode"],z["dashs"],z["noyau"],"MORT" if z["mort"] else "","| sim",*S[j])
        break
else: print("identiques sur",min(len(im),len(S)))
ec=[i for i,(a,b) in enumerate(zip(im,S)) if a["dashs"]!=int(b[5])]
d=next((i for i in ec if all(j in ec for j in range(i,i+5))),None)
if d is not None:
    for j in range(max(0,d-2),d+2): z=im[j]; print("DASHS",j,"".join(T[j]),"jeu",round(z["x"],2),round(z["y"],2),round(z["vx"]),round(z["vy"]),z["mode"],z["dashs"],"| sim",*S[j][:9])
