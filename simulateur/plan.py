"""plan.py <carte> <tas.json> <traj> <salles...> : dessine une salle, le chemin du guide (lettres = feu, chiffres = glace) et l'endroit ou la recherche s'est arretee (@)"""
import sys,os,json,subprocess; R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R]; os.chdir(R)
import cartes; carte,ft,traj=sys.argv[1:4]; C=cartes.lire_carte(carte); D=json.load(open(ft))["im"]
K={"spikesUp":"^","spikesDown":"v","spikesLeft":"<","spikesRight":">","spinner":"*","refill":"R","bounceBlock":"B","coreModeToggle":"T","fireBall":"f","bigSpinner":"O","iceBlock":"I","fireBarrier":"F","wallBooster":"W","player":"P","jumpThru":"=","touchSwitch":"S","switchGate":"G","crumbleBlock":"c","dreamBlock":"D","zipMover":"Z","movingPlatform":"_","cloud":"_","swapBlock":"Z","crushBlock":"K","spring":"s","badelineBoost":"!","cassetteBlock":"C","blackGem":"!","starJumpBlock":"#"}
for s in sys.argv[4:]:
    S=C[s]; W,H=int(S.w)//8,int(S.h)//8; g=[["."]*W for _ in range(H)]
    for c,r in S.mur:
        if 0<=c<W and 0<=r<H: g[r][c]="#"
    for o in S.objets:
        k=K.get(o["nom"])
        if not k: continue
        for i in range(max(1,(o.get("width") or 8)//8)):
            for j in range(max(1,(o.get("height") or 8)//8)):
                c,r=(int(o["x"]-S.x)//8+i,int(o["y"]-S.y)//8+j)
                if 0<=c<W and 0<=r<H: g[r][c]=k
    for i,z in enumerate([z for z in D if z[2]==s]):
        c,r=int(z[0]-S.x)//8,int(z[1]-5-S.y)//8
        if 0<=c<W and 0<=r<H and g[r][c] in".=": g[r][c]=chr(97+(i//12)%26) if z[6]=="Hot" else str((i//12)%10)
    for n in range(4):
        pr=f"/tmp/f_{traj}_{s}_{n}.sol.pres"
        if os.path.exists(pr):
            L=subprocess.run(["simulateur/rejouer",f"simulateur/mondes/{traj}_{s}.txt",pr],capture_output=True,text=True).stdout.splitlines(); x,y=map(float,L[-1].split()[:2]); c,r=int(x-S.x)//8,int(y-5-S.y)//8; print(s,n,"arret",round(x),round(y),L[-1].split()[4:8],len(L))
            if 0<=c<W and 0<=r<H: g[r][c]="@"
    print("##",s,S.x,S.y); print("\n".join("".join(l) for l in g))
