"""trace.py <TAS> <console> <carte> <nom> : joue un TAS de la communaute dans la copie -> essais/tas_<nom>.json, essais/salles_<nom>.json, essais/guide_<nom>.json
(les fichiers de la communaute et ce qui en sort restent hors du depot)"""
import os,sys,json,math,fcntl; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur","/private/tmp/claude-501/s/871518604423/scratchpad/bot",R+"/copies/outils/nuit25"]; os.chdir(R)
import cartes,commun; from bot import *
t,con,carte,nom=sys.argv[1:5]; v=open('/tmp/copie1.verrou','w'); fcntl.flock(v,fcntl.LOCK_EX); C=cartes.lire_carte(carte)
L0=commun.lire(t); L=L0; L=L[1] if isinstance(L,tuple) else L; brut=lambda k:[x.capitalize() if len(x)>1 and x.isalpha() else x for x in k]; m=[(l[0],brut(l[1])) for l in L]

# les plumes de la communaute se jouent au stick (F,angle) : on passe aussi les lignes AnalogMode, juste avant le bon mouvement
if isinstance(L0,tuple):
    for i,l in L0[3]:
        if l.lower().startswith("analogmode") and i<len(m): m[i]=(m[i][0],["@"+l]+m[i][1])
import bot as _b; _l=_b.ligne
_b.ligne=lambda n,t: ("".join(x[1:]+"\n" for x in t if x.startswith("@")))+_l(n,[x for x in t if not x.startswith("@")])
for i,l in (L0[3] if isinstance(L0,tuple) else []):     # « sauvegarder, quitter, revenir » : la commande ajoute EXTRA images de menu
    if l.startswith("SaveAndQuitReenter") and i<len(m) and not os.environ.get("DE"): m[i]=(m[i][0],["@"+l]+m[i][1])
m=m[int(os.environ.get('DE',0)):int(os.environ.get('COUPE',len(m)))]     # un morceau seulement
if os.environ.get("DRAPEAUX"):     # on part d'une salle du milieu : on pose les drapeaux de la partie (copie de test seulement), puis on recharge la salle
    from monde import RECOMMENCER
    m=[(60,[])]+[(5,["@console level_flag "+x]) for x in os.environ["DRAPEAUX"].split(",")]+[tuple(x) for x in RECOMMENCER]+[(int(os.environ.get("APRES",90)),[])]+m
if os.environ.get('AVANT'): m=[(int(os.environ['AVANT']),[])]+m     # « play,Etiquette,N » : N images d'attente avant l'etiquette
d=int(os.environ.get('DECAL',0)); m[0]=(m[0][0]+d,m[0][1])
_j=_b.Jeu.jouer_lignes; _b.Jeu.jouer_lignes=lambda q,l,t,secondes=8,signal=None:_j(q,l,t+int(os.environ.get('EXTRA',0)),max(secondes,int(os.environ.get("ATTENTE",15))),signal)
im=Equipe().jeux[0].essayer("console hearts 24\n"+con,[],m); mort=[i for i,z in enumerate(im) if z["mort"]][:2]; T=[k for n,k in m for _ in range(n)]
if os.environ.get("SUIVRE"): json.dump(im,open(f"/tmp/trace_{nom}.json","w"))
json.dump({"im":[(round(z["x"],1),round(z["y"],1),z["salle"],z["mode"],z["dashs"],z["temps"],z["noyau"]) for z in im],"touches":T[:len(im)]},open(f"essais/tas_{nom}.json","w"))
Z={};G={};O=[]; s=None
for i,z in enumerate(im):
    if z["salle"]!=s:
        s=z["salle"]; O.append((s,i))
for (s,i),(suite,j) in zip(O,O[1:]+[(None,len(im))]):
    if s in Z or s not in C: continue
    D=[(o["x"],o["y"]) for o in C[s].objets if o["nom"]=="player"]; x,y=im[min(i+3,len(im)-1)]["x"],im[min(i+3,len(im)-1)]["y"]; d=min(D,key=lambda q:math.dist(q,(x,y))) if D else (x,y)
    Z[s]={"depart":[int(d[0]),int(d[1])],"suite":suite or s,"entree":[round(x),round(y)],"departs":D,"images":j-i}; G[s]={"p":[(round(z["x"],1),round(z["y"],1)) for z in im[i:j]],"t":T[i:j]}
    if not suite:
        c=[(o["x"],o["y"]) for o in C[s].objets if o["nom"] in("blackGem","heartGem")]
        if c: Z[s]["but"]=[c[-1][0]-6,c[-1][1]-6,12,12]
json.dump(Z,open(f"essais/salles_{nom}.json","w")); json.dump(G,open(f"essais/guide_{nom}.json","w"))
print(nom,"images",sum(n for n,_ in m),len(im),"mort",mort,"|",[(k,v["images"],v["depart"],len(v["departs"]),v.get("but")) for k,v in Z.items()])
