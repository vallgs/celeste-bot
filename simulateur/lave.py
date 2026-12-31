import os,sys; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
from bot import *
s,x,y,g=sys.argv[1:5]; E=Equipe()
for m in ([(200,[])],[(30,[]),(8,["J"]),(100,[])]):
    r=E.explorer(f"console hearts 15\nconsole load 9 {x} {y}",[(60,[])],s,[[([],[m])]],True,(),(g,)); ims=list(r)[0][0][1]
    print([(i,z["places"][:1],round(z["y"]),z.get("tue")) for i,z in enumerate(ims) if i%10==0 or i in(1,2,31,32,33)])
