"""fabrique.py <carte> <chapitre> <salles.json> <guide.json> <jalons.json> <traj> <secondes> <salle[:fin] ...>
La solution finale d'une salle : plusieurs recherches, la plus tolerante est renforcee, puis verifiee dans le jeu apres un vrai "Recommencer". -> essais/final_<traj>_<salle>.json"""
import os,sys,json,subprocess,glob; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
from concurrent.futures import ThreadPoolExecutor
import bot; from trouver import mouvements,preparer; from monde import prelude,bits
carte,ch,fz,fg,fj,traj,sec=sys.argv[1:8]; lit=lambda f:json.load(open(f)) if os.path.exists(f) else {}
Z,Gd,Jl=lit(fz),lit(fg),lit(fj); c9=ch.startswith("9"); E=bot.Equipe(); G0=int(os.environ.get("GRAINE",1))
def chercher(*a): return subprocess.run(["simulateur/chercher",*map(str,a)],capture_output=True,text=True).stdout.strip().split("\n")[-1]
def un(a):
    k,fin=(a.split(":")+["-1"])[:2]; p={**Z[k],"retry":1}
    if fin!="-1": p["fin"]=int(fin)
    ZZ={**Z,k:p}; s=k.split("_")[0]; C=[]; nom=f"essais/final_{traj}_{s}.json"; dit=[]
    for g in range(int(os.environ.get("RECHERCHES",3))):
        f,gd,inc=preparer(carte,ZZ,Gd,Jl,k,traj,int(p.get("sans",c9)),int(p.get("dashs",2 if c9 else 1)),{"sans":g%3==2}); sol=f"/tmp/f_{traj}_{k}_{g}.sol"
        if os.path.exists(sol): os.remove(sol)
        r=chercher(f,gd,G0*10+g,sec,sol)
        if g==0 and (not p.get("evite") or os.environ.get("REPRENDRE")):      # une ancienne solution compte aussi
            for v in glob.glob(f"essais/ch{traj}{'F' if p.get('froid') else ''}_{s}_{p['suite']}_{p['depart'][0]}_*.json")+([nom] if os.path.exists(nom) and json.load(open(nom))["froid"]==p.get("froid",0) else []):
                m=json.load(open(v)); m=m["m"] if isinstance(m,dict) else m; vs=f"/tmp/f_{traj}_{k}_v{len(C)}.sol"; open(vs,"w").write(" ".join(map(str,bits([(n,t) for n,t in m]+[(8,m[-1][1])])))); x=chercher(f,"-",1,1,vs,fin)
                if "->" in x: C.append((float(x.split("-> ")[1].split(",")[0]),vs))
        if r.startswith("GAGNE"): C.append((float(r.split("solidite ")[1].split(",")[0]),sol))
        if C and max(C)[0]>.9: break
    for q,sol in sorted(C,reverse=True)[:2]:
        r=chercher(f,"-",7,os.environ.get("RENFORT",sec),sol,fin) if q<.95 else f"solidite {q}"; m=mouvements([int(v) for v in open(sol).read().split()]); deb,av=prelude(ch,p,os.environ.get("CONSOLE"))
        for e in range(2):
            im=E.essayer(deb,av,m+[(20,m[-1][1])])
            if im[0]["salle"]==s: break
        j=None if p.get("but") else next((i for i,z in enumerate(im) if z["salle"]==p["suite"]),None); mo=next((i for i,z in enumerate(im) if z["mort"]),None)
        if p.get("but") and mo is None and abs(im[-1]["x"]-p["but"][0]-p["but"][2]/2)<20: j=len(im)
        ok=j is not None and (mo is None or mo>j); dit.append(f"{r} {'VALIDE' if ok else f'pas valide (mort {mo}, x={im[mo or -1][chr(120)]:.0f} y={im[mo or -1][chr(121)]:.0f})'}")
        if ok: json.dump({"m":m,"fin":fin,"froid":p.get("froid",0),"dit":r,"suite":p["suite"],"depart":p["depart"],"but":p.get("but")},open(nom,"w")); return f"{k}: {dit[-1]} {inc or ''}"
        json.dump(m,open(f"essais/faux_{traj}_{k}.json","w"))
    return f"{k}: {dit or 'RATE'}"
if __name__=="__main__":
    with ThreadPoolExecutor(int(os.environ.get("BRAS",4))) as P:
        for r in P.map(un,sys.argv[8:]): print(r,flush=True)
