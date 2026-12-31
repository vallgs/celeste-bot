"""regarde.py <chapitre> <x> <y> <de> <a> <images:touches ...> : ce que fait le jeu, image par image (console et prefixe dans CONSOLE, HAUT)"""
import os,sys; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R]; os.chdir(R)
import bot
ch,x,y,a,b=sys.argv[1:6]; m=[(int(q.split(":")[0]),list(q.split(":")[1])) for q in sys.argv[6:]]; T=[t for q,t in m for _ in range(q)]
im=bot.Equipe().essayer(("console hearts 15\n" if ch.startswith("9") else "")+os.environ.get("CONSOLE",f"console load {ch}")+f" {x} {y}",[],[(60,[])]+m)[60:]
for j in range(int(a),min(int(b),len(im))): z=im[j]; print(j,"".join(T[j]) if j<len(T) else "",round(z["x"],2),round(z["y"],2),round(z["vx"],1),round(z["vy"],1),z["mode"][2:],z["dashs"],int(z["sol"]),"MORT" if z["mort"] else "",end=" | " if j%2 else "\n")
