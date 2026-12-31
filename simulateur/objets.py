"""objets.py <chapitre> <salle> <x> <y> <Entite> <pas> <images:touches ...> : position (et etat) d'un type d'objet au fil du temps"""
import os,sys; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R]; os.chdir(R)
import bot
ch,s,x,y,ent,pas=sys.argv[1:7]; m=[(int(q.split(":")[0]),list(q.split(":")[1])) for q in sys.argv[7:]]
r=bot.Equipe().explorer(("console hearts 15\n" if ch.startswith("9") else "")+f"console load {ch} {x} {y}",[(60,[])],s,[[([],[m])]],True,(),(ent,)); ims=list(r)[0][0][1]; prec=None
for i,z in enumerate(ims):
    P=[tuple(round(v,1) for v in p[:2]) for p in z["places"]]
    if P!=prec and i%int(pas)==0 or i==0: print(i,round(z["x"],1),round(z["y"],1),P); prec=P
