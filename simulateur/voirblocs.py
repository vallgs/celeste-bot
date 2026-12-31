"""voirblocs.py <carte> <ch> <salles.json> <salle> <solution.json> <de> <a> [Type] : positions des objets d'un type dans le jeu, image par image, a cote du simulateur"""
import os,sys,json,subprocess; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
carte,ch,fz,k,fs,d,a=sys.argv[1:8]; os.environ["SUIVRE"]=sys.argv[8] if len(sys.argv)>8 else "BounceBlock"
import bot; from monde import *; Z=json.load(open(fz)); p=Z[k]; m=json.load(open(fs)); m=[(n,t) for n,t in (m["m"] if isinstance(m,dict) else m)]
f,_=monde(carte,k.split("_")[0],p["suite"],p["depart"],2,1,int(p.get("froid",0)),"/tmp/vb.txt",p.get("but"),int(p.get("evite",0))); open("/tmp/vb_t.txt","w").write(" ".join(map(str,bits(m))))
L=subprocess.run(["simulateur/rejouer",f,"/tmp/vb_t.txt"],capture_output=True,text=True).stdout.splitlines(); im=bot.Equipe().essayer(*prelude(ch,p,os.environ.get("CONSOLE")),m)
for i in range(int(d),int(a)+1):
    z=im[i]; print(i,round(z["x"],2),round(z["y"],2),z["mode"][2:],"|",[tuple(round(v,2) if isinstance(v,float) else v for v in (o if isinstance(o,(list,tuple)) else [o])) for o in (z.get("places") or [])][:6],"| sim",(L[i] if i<len(L) else "-")[:150])
