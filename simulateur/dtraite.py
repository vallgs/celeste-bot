"""dtraite.py <nC> <avant> : comme doree.py, mais sans aucune pause libre : on choisit l'attente avant chaque salle pour que les obstacles qui tournent soient au bon endroit."""
import os, sys, json; os.environ.setdefault("COPIES", "1"); R = os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0] = [R, R + "/simulateur", R + "/copies/outils"]; os.chdir(R)
import bot, fcntl; from monde import RECOMMENCER; from doree_pas import pas
nom = sys.argv[1]; P = json.load(open(f"copies/tas-communaute/trajets/{nom}.json"))["parties"]; v = open("/tmp/copie1.verrou", "w"); fcntl.flock(v, fcntl.LOCK_EX); q = bot.Equipe().libres.get(); con = P[0]["debut"]
R0 = [(300, [])] + [tuple(x) for x in RECOMMENCER]; av = []; dit = lambda z: (z["salle"], round(z["x"], 2), round(z["y"], 2), "mort" if z["mort"] else "")
def fin(m): return q.essayer(con, R0, av + m)
for i, p in enumerate(P):
    m = [(n, t) for n, t in p["mouvements"]]; j = next((k for k, (n, t) in enumerate(m[:8]) if "O" in t), None); m = m[j + 1:] if j is not None else m; x, y = map(float, p["debut"].split()[-2:]) if len(p["debut"].split()) > 4 else (None, None)
    if m[0][1] == []: m = m[1:]
    if i == 0: marche = [(60, []), (12, ["J"]), (60, [])]
    else:
        marche = [(70, [])]; fr = f"essais/sim_rac{nom}_r{i}.json"; buts = [(x, y)]; F = json.load(open(fr)) if os.path.exists(fr) else None
        if F: buts = [tuple(F["depart"]), (x, y)]
        for nb, (bx, by) in enumerate(buts):
            if nb: marche += [(20, [])] + [(n, t) for n, t in F["m"]] + [(40, [])]
            for tour in range(6):
                z = fin(marche)[-1]; d = bx - z["x"]
                if abs(d) < .35 or z["mort"]: break
                n = min(range(1, 200), key=lambda n: abs(pas(n) - abs(d))); marche += [(n, ["R" if d > 0 else "L"]), (14, [])]
            print("    au point", bx, by, ":", dit(z), flush=True)
        print("  marche", marche, dit(z), "but", x, y, flush=True)
        if z["mort"] or abs(z["y"] - y) > 1: print("  !! raccord a faire"); sys.exit(1)
    L = sum(n for n, _ in m); bons = []
    for w in range(1, 73) if i < int(os.environ.get('LONG', 99)) - 1 else range(1, 218, 2):
        im = fin(marche + [(w, [])] + m)[-L:]
        if not any(z["mort"] for z in im) and (i == len(P) - 1 or im[-1]["salle"] == P[i + 1]["salle"]): bons.append(w)
    print(f"{nom} {i + 1}/{len(P)} {p['salle']} : attentes bonnes", bons, flush=True)
    if not bons: sys.exit(1)
    G = max(bons, key=lambda w: (min(next(d for d in range(1, 99) if w + d not in bons), next(d for d in range(1, 99) if w - d not in bons)), -w)); av += marche + [(G, [])] + m; print("  choisie", G, flush=True)
json.dump([list(x) for x in av], open(f"essais/dtraite_{nom}.json", "w")); print("OK", sum(n for n, _ in av), "images")
