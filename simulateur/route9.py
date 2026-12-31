"""route9.py [salles...] : la route du coeur du chapitre 8 (trajet "9s") pour communaute.py, une partie par salle. Sans argument : tout ; sinon refait seulement ces salles."""
import os,sys,json,glob; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur",R+"/copies/outils"]; os.chdir(R)
import bot,cartes; from monde import prelude,RECOMMENCER; from partie_de import partie_de
Z=json.load(open("essais/salles_8A.json")); C=cartes.lire_carte("9-Core"); q=bot.Equipe().libres.get(); T="copies/tas-communaute/trajets/9s.json"
O=["00","01","02","a-00","a-01","a-02","a-03","b-00","b-07b","b-07","c-00","c-01","c-02","c-03","c-04","d-00"]+[f"d-{i:02d}" for i in range(1,11)]+["d-10b","d-10c","d-11","space"]
for s in ("c-00","d-08"): O.insert(O.index(s)+1,s+"_b")      # le jeu peut la faire renaitre a un deuxieme point de ces salles
POINT=lambda s:0 if s[0]=="0" else 1 if s[0] in "ab" else 2 if s[0]=="c" else 3
FIN_CASSETTE=[tuple(x) for x in json.load(open("essais/fin_cassette.json"))] if os.path.exists("essais/fin_cassette.json") else []
SCENES=json.load(open("essais/scenes_9.json"))
def faire(s):
    if s=="space": return partie_de(q,"console hearts 14\nconsole load 9 13944 -7328",[(2379,["R"]),(15,["R","X"]),(120,["R"])],False,3)
    if s in SCENES:     # une scene a passer (la vieille dame), puis "recommencer la salle" et la salle elle-meme
        m=[(n,t) for n,t in SCENES[s]]; k=max(i for i,(n,t) in enumerate(m) if t==["O"]); fin=sum(n for n,_ in m[:k+1])
        r=partie_de(q,"console hearts 14\nconsole load 9 %d %d"%tuple(Z[s]["depart"]),m,False,0); r["recalages"]=[[fin,fin+m[k+1][0]]]; return r
    bis=s.endswith("_b"); s=s[:-2] if bis else s; F=f"essais/{'bis' if bis else 'final'}_9s_{s}.json"; D=json.load(open(F)) if os.path.exists(F) else {"m":json.load(open(max(glob.glob(f"essais/ch9s_{s}_{Z[s]['suite']}_*.json"),key=os.path.getmtime))),"froid":0,"depart":Z[s]["depart"]}
    feu=any(o["nom"] in("fireBall","cassetteBlock") for o in C[s].objets); p={"froid":D["froid"],"depart":D["depart"],"retry":0}
    deb,_=prelude("9",p); m=[(n,t) for n,t in D["m"]]; fin=FIN_CASSETTE if s=="d-11" else [(16,m[-1][1])]
    r=partie_de(q,deb,([(60,[])]+RECOMMENCER+[(124,[])] if feu else [])+m+fin,False,POINT(s))
    if feu: r["recalages"]=[[102,226]]
    return r
if __name__=="__main__":
    choix=sys.argv[1:]; P={p.get("cle",p["salle"]):p for p in json.load(open(T))["parties"]} if os.path.exists(T) else {}
    for s in choix or O: P[s]=faire(s); P[s]["cle"]=s
    json.dump({"parties":[P[s] for s in O if s in P]},open(T,"w")); print([s for s in O if s not in P] or "route complete",len(P))
