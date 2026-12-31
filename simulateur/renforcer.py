"""renforcer.py <carte> <chapitre> <salles.json> <traj> <secondes> <salle[_f]:fin ...> : rend les solutions plus tolerantes (4 a la fois), puis les reverifie dans le jeu. fin = mode a l'arrivee (0 chaud, 1 froid, -1 peu importe)"""
import os,sys,json,glob,subprocess; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
from concurrent.futures import ThreadPoolExecutor
from monde import *; from trouver import mouvements
carte,ch,fz,traj,sec=sys.argv[1:6]; Z=json.load(open(fz)); c9=ch.startswith("9"); import bot; E=bot.Equipe()
def un(a):
    k,fin=(a.split(":")+["-1"])[:2]; p=Z[k]; s=k.split("_")[0]; F="F" if p.get("froid") else ""; nom=f"essais/ch{traj}{F}_{s}_{p['suite']}_{p['depart'][0]}_{p['depart'][1]}.json"; f,_=monde(carte,s,p["suite"],p["depart"],int(p.get("dashs",2 if c9 else 1)),int(c9),int(p.get("froid",0)),f"/tmp/r_{k}.txt",p.get("but")); mieux=None
    m0=[(n,t) for n,t in json.load(open(nom))]; msg=""
    for g in range(3):
        sol=f"/tmp/r_{k}_{g}.sol"; open(sol,"w").write(" ".join(map(str,bits(m0+[(12,m0[-1][1])])))); r=subprocess.run(["simulateur/chercher",f,"-",str(g+1),sec,sol,fin],capture_output=True,text=True).stdout.strip(); msg=r
        if "->" not in r: return f"{k}: {r}"
        m=mouvements([int(v) for v in open(sol).read().split()]); deb,av=prelude(ch,p,os.environ.get("CONSOLE")); im=E.essayer(deb,av,m+[(20,m[-1][1])]); im=im if im[0]["salle"]==s else E.essayer(deb,av,m+[(20,m[-1][1])])
        j=next((i for i,z in enumerate(im) if z["salle"]==p["suite"]),None); mo=next((i for i,z in enumerate(im) if z["mort"]),None)
        if p.get("but") and mo is None and abs(im[-1]["x"]-p["but"][0]-p["but"][2]/2)<20: j=len(im)
        if j is not None and (mo is None or mo>j): json.dump(m,open(nom,"w")); return f"{k}: {r}, VALIDE dans le jeu"
    return f"{k}: {msg}, mais pas valide dans le jeu (mort {mo})"
if __name__=="__main__":
    with ThreadPoolExecutor(int(os.environ.get("BRAS",4))) as P:
        for r in P.map(un,sys.argv[6:]): print(r,flush=True)
