"""salleC.py <n> <carte> <chapitre> <salle> [sec] : cherche la salle d'un seul tenant, renforce, puis verifie dans le jeu"""
import sys,os,json,subprocess; R=os.path.expanduser("~/Developer/celeste-bot"); os.chdir(R); sys.path[:0]=["simulateur"]; from trouver import preparer,mouvements
n,c,h,k=sys.argv[1:5]; sec=sys.argv[5] if len(sys.argv)>5 else "30"; t=f"{n}C"; Z=json.load(open(f"essais/salles_{t}.json")); G=json.load(open(f"essais/guide_{t}.json"))
J=json.load(open(f"essais/jalons_{t}.json")) if os.path.exists(f"essais/jalons_{t}.json") else {}
preparer(c,Z,G,J,k,t,0,1,{"elan":20}); w=f"simulateur/mondes/{t}_{k}"; P=[]
for g in range(1,4): P.append(subprocess.Popen(["simulateur/chercher",w+".txt",w+".guide",str(g),sec,f"essais/x{t}_{k}_{g}.sol"],stdout=subprocess.PIPE,text=True))
L=[]
for g,p in enumerate(P,1):
    o=p.communicate()[0].splitlines()[-1]; print(k,g,o[:120],flush=True)
    if o.startswith("GAGNE"): L.append((float(o.split("solidite ")[1].split(",")[0]),g))
if not L: sys.exit()
s,g=max(L); f=f"essais/x{t}_{k}_{g}.sol"; json.dump(mouvements([int(v) for v in open(f).read().split()]),open(f"essais/x{t}_{k}.json","w")); os.replace(f,f"essais/x{t}_{k}.sol")
o=subprocess.run(["bash","essais/verifC.sh",n,c,h,k,f"essais/x{t}_{k}.json"],capture_output=True,text=True).stdout.splitlines(); print(k,"solidite",s,"|",o[-1][:150] if o else "?"); [print(l) for l in o[:3] if "identiques" not in o[-1]]
