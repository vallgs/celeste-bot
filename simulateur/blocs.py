import os,sys,json; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
import bot
s,f,a,b=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]); p=json.load(open("essais/salles_8A.json"))[s]; m=[(n,t) for n,t in json.load(open(f))]
r=bot.Equipe().explorer(f"console hearts 15\nconsole load 9 {p['depart'][0]} {p['depart'][1]}",[(60,[])],s,[[([],[bot.couper(m,b+5)])]],True,(),("BounceBlock",)); ims=list(r)[0][0][1]
for i in range(a,b): z=ims[i]; print(i,round(z["x"],2),round(z["y"],2),round(z["vx"]),round(z["vy"]),z["sol"],z["places"])
