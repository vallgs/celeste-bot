import os,sys; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
from bot import *; from monde import *; import subprocess,json
s,g=sys.argv[1:3]; Z=json.load(open("essais/salles_8A.json")); x,y=Z[s]["depart"]; E=Equipe(); m=[(10,[]),(60,["R","J"]),(60,["R"])]
r=E.explorer(f"console hearts 15\nconsole load 9 {x} {y}",[(60,[])],s,[[([],[m])]],True,(),(g,)); ims=list(r)[0][0][1]
print([(i,z["places"][0][1],round(z["x"]),round(z["y"]),z.get("tue")) for i,z in enumerate(ims) if i%8==0 or 8<i<14])
