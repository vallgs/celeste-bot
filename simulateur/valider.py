"""valider.py <traj> <carte> <chapitre> <salle> <solution.json> [solidite] : joue la solution dans le jeu (copie) ; si elle passe -> essais/bis_<traj>_<salle>.json"""
import os,sys,json,fcntl; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
import bot; from monde import prelude
def valider(traj,carte,ch,k,m,sol="?",fin=-1,E=None):
    p=json.load(open(f"essais/salles_{traj}.json"))[k]; q=dict(p,retry=1); deb,av=prelude(ch,q,os.environ.get("CONSOLE") or f"console rmx2 {ch}"); im=(E or bot.Equipe()).essayer(deb,av,m+[(20,m[-1][1])]); mo=next((i for i,z in enumerate(im) if z["mort"]),None)
    if p.get("but") and not p.get("queue"): ok=mo is None and abs(im[-1]["x"]-p["but"][0]-p["but"][2]/2)<20
    else: j=next((i for i,z in enumerate(im) if z["salle"]==p["suite"]),None); ok=j is not None and (mo is None or mo>j)
    json.dump({"m":m,"fin":int(fin),"froid":p.get("froid",0),"dit":f"solidite {sol}, {sum(a for a,_ in m)} images","suite":p["suite"],"depart":p["depart"],"but":p.get("but")},open(f"essais/{'bis' if ok else 'faux'}_{traj}_{k}.json","w"))
    print(traj,k,"VALIDE" if ok else f"PAS valide (mort {mo}, x={im[mo or -1]['x']:.0f} y={im[mo or -1]['y']:.0f})",sol,flush=True); return ok
if __name__=="__main__":
    v=open('/tmp/copie1.verrou','w'); fcntl.flock(v,fcntl.LOCK_EX); D=json.load(open(sys.argv[5])); D,s=(D["m"],D.get("dit","?")) if isinstance(D,dict) else (D,"?"); valider(*sys.argv[1:5],[(a,b) for a,b in D],sys.argv[6] if len(sys.argv)>6 else s)
