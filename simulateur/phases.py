"""phases.py <chapitre> <carte> <salles.json> <salles...> : mesure le flottement des boules rebondissantes au chargement"""
import os,sys,json,math; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+'/simulateur']; os.chdir(R)
from monde import *
import bot,cartes
ch,carte,fz=sys.argv[1:4]; Z=json.load(open(fz)); E=bot.Equipe(); F="essais/phases_boules.json"; D=json.load(open(F)) if os.path.exists(F) else {}; C=cartes.lire_carte(carte)
for k in sys.argv[4:]:
    s=k.split('_')[0]; fr='F' if Z[k].get('froid') else ''; x,y=Z[k]["depart"]; r=None; os.environ["SUIVRE"]="Bumper"; ims=E.essayer(*prelude(ch,{**Z[k],'retry':1},os.environ.get("CONSOLE")),[(70,[])])
    for o in [o for o in C[s].objets if o["nom"]=="bigSpinner" and not o["enfants"]]:
        P=[min(z["places"],key=lambda p:math.dist(p,(o["x"],o["y"]))) for z in ims[:60]]
        e,ph=min((sum(abs(p[0]-o["x"]-3*math.sin(a+i*.0460767))+abs(p[1]-o["y"]-2*math.sin((a+i*.0460767)/2)) for i,p in enumerate(P))/60,a) for a in [k*.005 for k in range(2514)]); D[f"{s}|{o['x']}|{o['y']}"]=ph; print(s,o["x"],o["y"],round(ph,3),"erreur",round(e,3))
json.dump(D,open(F,"w"))
