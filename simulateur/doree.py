"""doree.py <1C...8C> [VOIR] : enchaine les parties d'une face C sans jamais recommencer la salle, avec la fraise doree prise au depart.
Entre deux salles, elle se pose puis marche jusqu'au point de reapparition : la partie suivante repart alors exactement comme d'habitude."""
import os, sys, json; os.environ.setdefault("COPIES", "1"); R = os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0] = [R, R + "/simulateur", R + "/copies/outils"]; os.chdir(R)
import bot, fcntl; from partie_de import partie_de
nom = sys.argv[1]; P = json.load(open(f"copies/tas-communaute/trajets/{nom}.json"))["parties"]; v = open("/tmp/copie1.verrou", "w"); fcntl.flock(v, fcntl.LOCK_EX); q = bot.Equipe().libres.get()
con = P[0]["debut"]; sol = [(100, [])]; saut = [(12, ["J"]), (90, [])]; prets = []; av = []
def fin(m): return q.essayer(con, [(400, [])], av + m)
def pas(n):      # la distance d'une petite marche de n images : 1000 px/s2 pour partir comme pour s'arreter, 90 px/s au plus
    x = v = 0
    for i in range(n + 14): v = min(90, v + 1000 / 60) if i < n else max(0, v - 1000 / 60); x += v / 60
    return x
def dit(z): return (z["salle"], round(z["x"], 2), round(z["y"], 2), "mort" if z["mort"] else "")
for i, p in enumerate(P):
    m = [(n, t) for n, t in p["mouvements"]]; x, y = map(float, p["debut"].split()[-2:]) if len(p["debut"].split()) > 4 else (None, None)
    if i == 0: marche = saut
    else:
        z = fin(sol)[-1]; print("  arrivee", dit(z), "but", (x, y), flush=True)
        if z["mort"] or abs(z["y"] - y) > 60: print("  !! pas au bon endroit : il faut un raccord"); sys.exit(1)
        marche = list(sol)
        for tour in range(6):
            z = fin(marche)[-1]; d = x - z["x"]
            if abs(d) < .35 or z["mort"]: break
            n = min(range(1, 200), key=lambda n: abs(pas(n) - abs(d)))
            marche += [(n, ["R" if d > 0 else "L"]), (14, [])]
        print("  marche", marche[1:], dit(z), flush=True)
        if abs(z["y"] - y) > 1: print("  !! mauvaise hauteur"); sys.exit(1)
    im = fin(marche + m); mort = next((k for k, z in enumerate(im) if z["mort"]), None); print(f"{nom} {i + 1}/{len(P)} {p['salle']} : fin", dit(im[-1]), "mort", mort, "sur", len(im), flush=True)
    if mort is not None: sys.exit(1)
    prets.append(marche + m); av += marche + m
im = fin([]); im = im[len(im) - sum(n for n, _ in av):]; d = 0; S = []       # le chrono de chaque partie, pour le lecteur
for p, m in zip(P, prets):
    L = sum(n for n, _ in m); e = 100 if p is not P[0] else 0; m = [(n, sorted(t)) for n, t in (m[1:] if e else m)]
    S.append({**p, "mouvements": m, "chrono": [z["temps"] for z in im[d + e:d + L]], "recalages": None, "cycle": 1, "attentes": None, "doree": 1, "point": 0}); S[-1].pop("carte", None); S[-1].pop("recalages"); d += L
json.dump({"parties": S}, open(f"copies/tas-communaute/trajets/d{nom}.json", "w")); import shutil; shutil.copy(f"copies/tas-communaute/trajets/{nom}.photos.npz", f"copies/tas-communaute/trajets/d{nom}.photos.npz")
json.dump(prets, open(f"essais/doree_{nom}.json", "w")); print(nom, "OK d'une traite,", sum(n for n, _ in av), "images")
