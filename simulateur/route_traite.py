"""route_traite.py <nom> <trace> "<console>" [coupe] [debut] : un long trajet de la communaute, d'une seule traite -> copies/tas-communaute/trajets/<nom>.json
(le trajet reste hors du depot, comme tous les fichiers de la communaute)"""
import os,sys,json; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur",R+"/copies/outils"]; os.chdir(R)
import bot; from partie_de import partie_de
nom,t,con=sys.argv[1:4]; D=json.load(open(f"essais/tas_{t}.json")); a=next(i for i,k in enumerate(D["touches"]) if k); T=D["touches"][a:]; ref=D["im"][a:]; c=int(sys.argv[4]) if len(sys.argv)>4 else len(T); T=T[:c]; m=[]
for k in T:
    if m and m[-1][1]==k: m[-1][0]+=1
    else: m.append([1,k])
r=partie_de(bot.Equipe().libres.get(),con,m,False,None,300); r["fraises"]=True; r["prevu"]=[z[:3] for z in ref[:c]]
json.dump({"parties":[r]},open(f"copies/tas-communaute/trajets/{nom}.json","w")); print(nom,len(T),"images, fin prevue",ref[len(T)-1][:3])
