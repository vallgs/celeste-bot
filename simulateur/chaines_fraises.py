"""chaines_fraises.py : ecrit les configs de parcours.py pour les fraises qui manquent, et verifie que les salles se touchent"""
import json,sys,os; R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R,R+"/simulateur"]; os.chdir(R)
import cartes; from fraises import manquantes,A; M=manquantes()
S={     # nom : (chapitre, salle de depart, apparition ou None = point de controle, trajet, traces de la communaute)
"1a":(1,"9b",None,"9c *","1Sa"),
"2a":(2,"3",None,"4 5 6 7 8 9 9b *5 9 *22 10 *27 2 11 12b 12c *7 12b 12d *44","2Sa"),
"2b":(2,"end_3",None,"end_4 end_3b end_3cb end_3c *13","2Sa"),
"2d":(2,"3",None,"3x 0 1 d0 d1 *67","2Sa"),
"3a":(3,"s0",None,"s1 s2 *6 *18 s3 0x-a 00-a *5 02-a 02-b 01-b 00-b *42 0x-b s3 *2","3SHa"),
"3b":(3,"02-a",None,"03-a 04-b *14 03-a 05-a 06-a *7 07-a 07-b 06-b *14 06-c 05-c *2 06-c *3 07-b *4","3SHa"),
"3c":(3,"08-a",[4360,0],"08-x *4 08-a 09-b 11-b 12-b 13-b *31 13-a 13-x *13","3SHa 3Sb"),
"3e":(3,"11-c",[5608,-456],"12-c *1 12-d 11-d *52","3SHb"),
"3f":(3,"09-d",None,"08-d 06-d *238 04-d 04-c 02-c 03-b *1 *25 02-c 04-c *40","3Sd"),
"3g":(3,"roof00",None,"roof01 roof02 roof03 *97 roof04 roof05 roof06b roof06 *276 *308","3Se"),
"4a":(4,"a-00",None,"a-01 a-01x *11 a-02 a-03 a-04 a-05 a-06 a-07 a-08 a-10 *13 a-08 a-09 *12","4SHa"),
"4b":(4,"b-00",[4416,-1016],"b-02 b-sec b-secb *9","4SHa"),
"4c":(4,"c-00",[5576,-2144],"*17 c-01 *26 c-00 c-02 c-04 c-05 *21 c-06 *35 c-06b *43 c-06 c-09 c-07 c-08 *28 c-10 *55","4SHb"),
"4d":(4,"d-00",[9360,-4360],"d-00b *11 d-00 d-01 *7 d-02 d-03 d-04 *88 d-05 d-06 d-07 *70 d-08 d-09 *18","4SHc 4SHb"),
"5a":(5,"a-00b",None,"a-00x *7 a-00b a-00d a-00c a-00 a-01 a-08 a-14 *12","5Sa"),
"5b":(5,"b-00",[2288,32],"b-18 *2 b-00 b-01 b-01c *85 b-01 b-20 *183 b-01 b-20 *72 b-21 *99","5Sb"),
"5c":(5,"b-01",None,"b-01b b-02 b-11 b-13 b-17 *14 *10 b-13 b-11 b-12 *3 b-11 b-02 b-10 *4 b-02 b-03 *24 b-02 b-05 *23","5Sb"),
"5u":(5,"c-00",[-832,1688],"c-01 c-01b c-01c c-08b c-08 *112","5Sc"),
"7c":(7,"c-00",None,"c-01 c-02 c-03 c-04 c-06 c-07 c-07b *291 c-07 c-08 *331 c-09 *354","7Sc"),
"9a":(9,"a-00",None,"a-01 a-02 a-03 b-00 b-06 *174","8Sb"),
"9c":(9,"c-00",None,"c-00b *211 c-00 c-01 c-02 *248 c-03 c-03b *276","8Sb 8Sd"),
"9d":(9,"d-00",None,"d-01 d-02 d-03 d-04 d-05 d-06 *130","8Sd"),
}
def touche(a,b): return a.x<=b.x+b.w and b.x<=a.x+a.w and a.y<=b.y+b.h and b.y<=a.y+a.h
if __name__=="__main__":
    for nom,(n,s,d,e,tr) in S.items():
        C=cartes.lire_carte(A[n]); E=[]; cur=s; ids={}
        for r,i,w,x,y in M[n]: ids.setdefault(r,[]).append(i)
        for x in e.split():
            if x[0]=="*":
                k=x[1:] or str(ids[cur][0])
                if int(k) not in ids.get(cur,[]): print("!!",nom,cur,"fraise",k,"pas dans",ids.get(cur))
                E.append(f"*{k}")
            else:
                if not touche(C[cur],C[x]): print("!!",nom,cur,"ne touche pas",x)
                E.append(">"+x); cur=x
        nom="fr"+nom; json.dump({"nom":nom,"carte":A[n],"chapitre":str(n),"salle":s,"depart":d,"etapes":E,"traces":tr.split(),**({"froid":1} if nom=="fr9c" else {}),**({"tous":{"dashs":2}} if n==7 else {})},open(f"essais/parcours_{nom}.cfg","w")); print(nom,len(E),E)
