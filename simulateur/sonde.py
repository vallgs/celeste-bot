"""sonde.py <ch> <salles.json> <salle> <solution.json> <de> <a> <expression lua sur e (l'objet le plus proche)> <Type> : lit une valeur interne du jeu a certaines images"""
import os,sys,json; os.environ.setdefault("COPIES","1"); R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
ch,fz,k,fs,d,a,ex,ty=sys.argv[1:9]; import bot; from bot import *; from monde import *; Z=json.load(open(fz)); p=Z[k]; m=json.load(open(fs)); m=[(n,t) for n,t in (m["m"] if isinstance(m,dict) else m)]
q=bot.Equipe().libres.get(); deb,av=prelude(ch,p,os.environ.get("CONSOLE")); S=os.path.abspath("essais/sonde.txt")
for i in range(int(d),int(a)+1):
    if os.path.exists(S): os.remove(S)
    L=list(av)+list(couper(m,i+1)); cam=f"EvalLua local n=require('#TAS.EverestInterop.Lua.LuaHelpers') local p=n.GetEntity('Player') local l=n.GetEntities('{ty}') local e=nil local b=1e18 for i=0,l.Count-1 do local o=l[i] local dd=(o.X-p.X)*(o.X-p.X)+(o.Y-p.Y)*(o.Y-p.Y) if dd<b then b=dd e=o end end local f=io.open([[{S}]],'w') f:write(tostring({ex})) f:close()"
    q.photo_de=None; q.jouer_lignes(["Set Invincible false",deb]+en_lignes(L)+[cam,"ExportGameInfo "+q.mesures,"1"],images_de(deb)+duree(L)+1)
    print(i,open(S).read() if os.path.exists(S) else "rien")
