"""route_amorce.py <nom> <trace> <debut> "<console>" "<approche>" [fin] : une approche maison depuis la reapparition, puis la suite du trajet de la communaute."""
import os,sys,json; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur",R+"/copies/outils"]; os.chdir(R)
import bot; from partie_de import partie_de
nom,t,deb,con,ap=sys.argv[1:6]; deb=int(deb); D=json.load(open(f"essais/tas_{t}.json")); a=int(os.environ.get("DECALE",next(i for i,k in enumerate(D["touches"]) if k))); T=D["touches"][a:]; fin=int(sys.argv[6]) if len(sys.argv)>6 else len(T)
m=[]
for n,k in [(n,list(k)) for n,k in eval(ap) if n]+[(1,k) for k in T[deb:fin]]:
    if m and m[-1][1]==k: m[-1][0]+=n
    else: m.append([n,k])
r=partie_de(bot.Equipe().libres.get(),con,m,False,None,300); r["fraises"]=True
json.dump({"parties":[r]},open(f"copies/tas-communaute/trajets/{nom}.json","w")); print(nom,sum(n for n,_ in m),"images",{k:(v if len(str(v))<90 else "...") for k,v in r.items()})
