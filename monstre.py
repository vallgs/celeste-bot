"""Le passage du chapitre 5 ou l'on joue le monstre lui-meme, dans un labyrinthe.

Ses regles sont simples : il vole, il accelere, et il dashe (en cassant les blocs fissures).
On les recopie ici, on cherche un trajet dans cette copie, et on ecrit les touches a jouer.
Usage : python3 monstre.py      (ecrit solutions/monstre.json)
"""
import heapq
import json
import math
import os
import time

import cartes

DOSSIER = os.path.dirname(os.path.abspath(__file__))
SOLUTION = os.path.join(DOSSIER, "solutions", "monstre.json")
DIRECTIONS = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
# Les vitesses du jeu, en pixels par seconde.
ACCELERE, MAXI, FREINE, DASH, RALENTIT = 600, 120, 400, 400, 800
PETIT = 1e-5        # le jeu compte avec peu de decimales : en dessous, c'est zero


class Labyrinthe:
    def __init__(self):
        s = self.salle = cartes.lire_carte("5-MirrorTemple")["void"]
        boite = lambda o: (int(o["x"] - s.x), int(o["y"] - s.y), int(o.get("width", 8)), int(o.get("height", 8)))
        self.fissures = [boite(o) for o in s.objets if o["nom"] == "templeCrackedBlock"]
        self.barrieres = [boite(o) for o in s.objets if o["nom"] == "seekerBarrier"]
        self.depart = next(boite(o)[:2] for o in s.objets if o["nom"] == "playerSeeker")
        self.madeline = next(boite(o)[:2] for o in s.objets if o["nom"] == "player")
        self.connus = {}
        self.temps = self._champ()

    def mur(self, x, y):
        """Un mur touche-t-il le monstre (un carre de 10 pixels) place en x, y ?"""
        if (x, y) not in self.connus:
            self.connus[(x, y)] = any((c, r) in self.salle.mur for c in range((x - 5) // 8, (x + 4) // 8 + 1)
                                      for r in range((y - 5) // 8, (y + 4) // 8 + 1)) or self._dans(x, y, self.barrieres)
        return self.connus[(x, y)]

    @staticmethod
    def _dans(x, y, boites):
        return any(x - 5 < a + l and x + 5 > a and y - 5 < b + h and y + 5 > b for a, b, l, h in boites)

    def obstacle(self, x, y, casses):
        if self.mur(x, y):
            return "mur"
        return next((n for n, boite in enumerate(self.fissures) if n not in casses and self._dans(x, y, [boite])), None)

    def _champ(self):
        """case de 4 pixels -> temps environ jusqu'a Madeline (un bloc a casser fait perdre du temps)."""
        temps, file = {}, [(0, self.madeline[0], self.madeline[1] - 4)]
        while file:
            t, x, y = heapq.heappop(file)
            if (x, y) in temps:
                continue
            temps[(x, y)] = t
            for dx, dy in DIRECTIONS:
                p = x + 4 * dx, y + 4 * dy
                if p in temps or not (0 <= p[0] <= self.salle.w and 0 <= p[1] <= self.salle.h) or self.mur(*p):
                    continue
                cout = math.hypot(dx, dy) * (6 if self._dans(*p, self.fissures) else 1)
                if any(self.mur(p[0] + i, p[1] + j) for i, j in ((8, 0), (-8, 0), (0, 8), (0, -8))):
                    cout *= 1.5         # rester un peu loin des murs
                heapq.heappush(file, (t + cout, *p))
        return temps

    def reste(self, etat):
        x, y = round(etat[0] / 4) * 4, round(etat[1] / 4) * 4
        return min(self.temps.get((x + 4 * i, y + 4 * j), 1e9) + abs(i) + abs(j) for i in (-1, 0, 1) for j in (-1, 0, 1))

    def loin(self, etat):
        return math.hypot(self.madeline[0] - etat[0], self.madeline[1] - 5 - etat[1])

    def image(self, etat, sens, dashe):
        """Ce que fait le jeu en une image. Renvoie (nouvel etat, choc ?)."""
        x, y, rx, ry, vx, vy, dash, casses, gel = etat      # rx, ry : la partie du pixel deja parcourue
        if gel:                                             # le jeu se fige quand un bloc casse
            return (x, y, rx, ry, vx, vy, dash, casses, gel - 1), False
        # Pres de Madeline, le temps ralentit.
        loin = math.hypot(self.madeline[0] - x - rx, self.madeline[1] - y - ry)
        dt = (0.5 + 0.5 * min(max((loin - 60) / 160, 0), 1)) / 60
        norme = math.hypot(*sens) or 1
        sx, sy = sens[0] / norme, sens[1] / norme
        if dash > PETIT:
            vitesse = math.hypot(vx, vy)
            garde = max(vitesse - RALENTIT * dt, 0) / vitesse if vitesse else 0
            vx, vy, dash = vx * garde, vy * garde, dash - dt
        else:
            vx, vy = vx + sx * ACCELERE * dt, vy + sy * ACCELERE * dt
            vitesse = math.hypot(vx, vy)
            if vitesse > MAXI:
                garde = max(vitesse - 700 * dt, MAXI) / vitesse
                vx, vy = vx * garde, vy * garde
            if sy == 0:
                vy = math.copysign(max(abs(vy) - FREINE * dt, 0), vy)
            if sx == 0:
                vx = math.copysign(max(abs(vx) - FREINE * dt, 0), vx)
            if dashe:
                dash, vx, vy = 0.3, sx * DASH, sy * DASH
        choc = False
        for axe in (0, 1):
            avance = (rx + vx * dt) if axe == 0 else (ry + vy * dt)
            pixels = round(avance)
            if axe == 0:
                rx = avance - pixels
            else:
                ry = avance - pixels
            for _ in range(abs(pixels)):
                p = (x + (1 if pixels > 0 else -1), y) if axe == 0 else (x, y + (1 if pixels > 0 else -1))
                devant = self.obstacle(*p, casses)
                if devant is None:
                    x, y = p
                    continue
                choc, rebond = True, -0.8 if dash > PETIT else 0
                if axe == 0:
                    rx, vx = 0, vx * rebond
                else:
                    ry, vy = 0, vy * rebond
                if rebond and devant != "mur":
                    casses, gel = casses | {devant}, 9
                break
        return (x, y, rx, ry, vx, vy, dash, casses, gel), choc

    def chercher(self, secondes=60):
        """Developpe toujours la situation la plus prometteuse. Renvoie [(images, sens, dash ?), ...]."""
        depart = (*self.depart, 0, 0, 0, 0, 0, frozenset(), 0)
        file, vus, numero, limite = [(self.reste(depart), 0, 0, depart, ())], {}, 0, time.time() + secondes
        while file and time.time() < limite:
            _, _, passe, etat, chemin = heapq.heappop(file)
            if self.loin(etat) < 48:        # a cette distance, le jeu fait le dernier bond tout seul
                return chemin
            for sens in DIRECTIONS:
                for dashe in (False, True) if etat[6] <= PETIT else (False,):
                    suite, n, chocs = etat, 0, 0
                    while n < (18 if dashe else 6) and self.loin(suite) >= 48:
                        suite, choc = self.image(suite, sens, dashe and n == 0)
                        n, chocs = n + 1, chocs + choc
                        if dashe and suite[6] <= PETIT:
                            break
                    cle = suite[0] // 6, suite[1] // 6, round(suite[4] / 60), round(suite[5] / 60), suite[6] > 0, len(suite[7])
                    total = passe + n + 6 * chocs
                    if vus.get(cle, 1e9) <= total or self.reste(suite) > 1e8:
                        continue
                    vus[cle], numero = total, numero + 1
                    heapq.heappush(file, (total + 1.6 * self.reste(suite), numero, total, suite, chemin + ((n, sens, dashe),)))
        return None


def en_touches(chemin):
    """Les mouvements au format du bot : [(images, [touches]), ...]"""
    mouvements, dashs = [], 0
    for n, (dx, dy), dashe in chemin:
        touches = [["L"], [], ["R"]][dx + 1] + [["U"], [], ["D"]][dy + 1]
        morceaux = [(n, touches)]
        if dashe:       # deux dashs de suite : on change de touche, pour que le jeu voie deux appuis
            morceaux, dashs = [(min(n, 8), touches + ["XC"[dashs % 2]]), (n - 8, touches)], dashs + 1
        for combien, t in morceaux:
            if combien > 0 and mouvements and mouvements[-1][1] == t:
                mouvements[-1] = (mouvements[-1][0] + combien, t)
            elif combien > 0:
                mouvements.append((combien, t))
    return mouvements


if __name__ == "__main__":
    trajet = Labyrinthe().chercher()
    if trajet is None:
        raise SystemExit("Pas de trajet trouve")
    with open(SOLUTION, "w") as fichier:
        json.dump(en_touches(trajet), fichier)
    print("trajet du monstre :", sum(n for n, _, _ in trajet), "images")
