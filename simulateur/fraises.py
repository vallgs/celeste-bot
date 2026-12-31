"""fraises.py : les fraises rouges qui manquent encore dans la vraie partie, chapitre par chapitre"""
import re,sys,os; R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R]; os.chdir(R)
import cartes
A={1:"1-ForsakenCity",2:"2-OldSite",3:"3-CelestialResort",4:"4-GoldenRidge",5:"5-MirrorTemple",7:"7-Summit",9:"9-Core"}
def manquantes(f="partie/Saves/0.celeste"):
    s=open(f).read(); D={}
    for n,c in A.items():
        b=re.search(rf'<AreaStats ID="{n}".*?</AreaStats>',s,re.S).group(0).split("<AreaModeStats ")[1]; pris=set(re.findall(r'<EntityID Key="([^"]+)"',b)); C=cartes.lire_carte(c)
        D[n]=[(k,o.get("id"),bool(o.get("winged")),o["x"],o["y"]) for k in C for o in C[k].objets if o["nom"]=="strawberry" and f'{k}:{o.get("id")}' not in pris]
    return D
if __name__=="__main__":
    t=0
    for n,L in manquantes(sys.argv[1] if len(sys.argv)>1 else "partie/Saves/0.celeste").items(): t+=len(L); print(n,len(L)," ".join(f"{a}{'*' if w else ''}" for a,_,w,*_ in L))
    print("manquent",t)
