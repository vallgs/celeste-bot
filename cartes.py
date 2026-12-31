"""Lit les cartes du jeu (fichiers .bin) : salles, murs, objets, passages."""
import os
import struct

MAPS = os.path.expanduser(
    "~/Library/Application Support/Steam/steamapps/common/Celeste/"
    "Celeste.app/Contents/Resources/Content/Maps")


# Des decors qui sont aussi des murs : (decalage x, decalage y, largeur, hauteur) autour de leur centre.
TOIT, BORD = [(-8, -4, 16, 8)], [(-8, -4, 8, 8)]
DECORS_SOLIDES = {
    **{"3-resort/roofcenter" + sorte: TOIT for sorte in ("", "_b", "_c", "_d")},
    **{"3-resort/roofedge" + sorte: BORD for sorte in ("", "_b", "_c", "_d")},
    "3-resort/bridgecolumntop": [(-8, -8, 16, 8), (-5, 0, 10, 8)],
    "3-resort/bridgecolumn": [(-5, -8, 10, 16)],
    "3-resort/brokenelevator": [(-16, -20, 32, 48)],
    "4-cliffside/bridge_a": [(-24, 0, 48, 8)],
}


class Lecteur:
    """Le format des cartes : une table de mots, puis des boites dans des boites."""

    def __init__(self, donnees):
        self.d, self.i = donnees, 0

    def lire(self, code):
        taille = struct.calcsize("<" + code)
        valeur = struct.unpack_from("<" + code, self.d, self.i)[0]
        self.i += taille
        return valeur

    def texte(self):
        longueur = decalage = 0
        while True:
            octet = self.lire("B")
            longueur |= (octet & 127) << decalage
            decalage += 7
            if octet < 128:
                break
        self.i += longueur
        return self.d[self.i - longueur:self.i].decode("utf-8")

    def valeur(self):
        genre = self.lire("B")
        if genre == 0:
            return bool(self.lire("B"))
        if genre in (1, 2, 3, 4):
            return self.lire({1: "B", 2: "h", 3: "i", 4: "f"}[genre])
        if genre == 5:
            return self.mots[self.lire("h")]
        if genre == 6:
            return self.texte()
        taille = self.lire("h")
        paires = self.d[self.i:self.i + taille]
        self.i += taille
        return "".join(chr(paires[k + 1]) * paires[k] for k in range(0, taille, 2))

    def boite(self):
        nom = self.mots[self.lire("h")]
        attributs = {}
        for _ in range(self.lire("B")):
            cle = self.mots[self.lire("h")]
            attributs[cle] = self.valeur()
        return {"nom": nom, **attributs,
                "enfants": [self.boite() for _ in range(self.lire("h"))]}


def lire_carte(nom):
    with open(os.path.join(MAPS, nom + ".bin"), "rb") as fichier:
        lecteur = Lecteur(fichier.read())
    lecteur.texte()
    lecteur.texte()
    lecteur.mots = [lecteur.texte() for _ in range(lecteur.lire("h"))]
    racine = lecteur.boite()
    salles = {}
    for groupe in racine["enfants"]:
        if groupe["nom"] != "levels":
            continue
        for niveau in groupe["enfants"]:
            salle = Salle(niveau)
            salles[salle.nom] = salle
    return salles


class Salle:
    def __init__(self, niveau):
        self.nom = niveau["name"].removeprefix("lvl_")
        self.x, self.y = niveau["x"], niveau["y"]
        self.w, self.h = niveau["width"], niveau["height"]
        self.larg, self.long = -(-self.w // 8), -(-self.h // 8)
        parties = {e["nom"]: e for e in niveau["enfants"]}
        lignes = str(parties.get("solids", {}).get("innerText", "")).replace("\r", "").split("\n")
        self.mur = {(c, r) for r, texte in enumerate(lignes) for c, t in enumerate(texte)
                    if t != "0" and c < self.larg and r < self.long}
        self.decors = [boite for plan in ("fgdecals", "bgdecals")
                       for decor in parties.get(plan, {}).get("enfants", []) for boite in self._decor(decor)]
        self.mur_net = set(self.mur)      # sans les decors solides, pour le simulateur qui les place au pixel pres
        for x, y, w, h in self.decors:      # une case est un mur si son centre est dans le decor
            self.mur |= {(c, r) for c in range(self.larg) for r in range(self.long)
                         if x <= c * 8 + 4 < x + w and y <= r * 8 + 4 < y + h}
        for x, y, w, h in self.decors:      # et la fente qui reste a cote est trop etroite pour elle
            for c in range(max(0, int(x // 8)), min(self.larg, int((x + w + 7) // 8))):
                for bord, suivante in ((y + h, 1), (y - 1, -1)):
                    r = int(bord // 8)
                    if bord % 8 not in (0, 7) and (c, r + suivante) in self.mur:
                        self.mur.add((c, r))
        # Les objets sont places par rapport a la salle : on remet tout dans le meme repere.
        self.objets = [self._placer(o) for o in parties.get("entities", {}).get("enfants", [])]
        # Des murs invisibles, parfois juste derriere une ouverture : on ne sort alors pas par la.
        self.bouchons = [(o["x"], o["y"], o["x"] + o["width"], o["y"] + o["height"])
                         for o in self.objets if o["nom"] in ("invisibleBarrier", "exitBlock")]
        # Sous certaines salles il y en a une autre, mais y tomber tue quand meme.
        self.fond_mortel = bool(niveau.get("disableDownTransition"))
        # Une salle ou Madeline ne peut jamais reapparaitre n'est qu'un decor : le jeu n'y laisse pas entrer.
        self.factice = not any(o["nom"] == "player" for o in self.objets)
        self.vent = niveau.get("windPattern") or "None"
        self.regard = (48 * float(niveau.get("cameraOffsetX") or 0), 32 * float(niveau.get("cameraOffsetY") or 0))  # la camera regarde plus loin devant
        # Dans "l'espace" on flotte, et qui tombe tout en bas revient par le haut.
        self.espace = bool(niveau.get("space"))
        self.zones = [self._placer(z) for z in parties.get("triggers", {}).get("enfants", [])]

    def _decor(self, decor):
        nom = decor["texture"].replace("\\", "/").removesuffix(".png").lower()
        boites = DECORS_SOLIDES.get(nom, [])
        if boites is BORD and decor["scaleX"] < 0:      # un bord de toit retourne
            boites = [(0, -4, 8, 8)]
        return [(decor["x"] + x, decor["y"] + y, w, h) for x, y, w, h in boites]

    def _placer(self, objet):
        return {**objet, "x": objet["x"] + self.x, "y": objet["y"] + self.y}

    def libre(self, c, r):
        return 0 <= c < self.larg and 0 <= r < self.long and (c, r) not in self.mur

    def contient(self, x, y):
        return self.x <= x < self.x + self.w and self.y <= y < self.y + self.h

    def passages(self, autre):
        """Les cases du bord d'ou l'on peut passer dans l'autre salle."""
        trouve = []
        if autre.factice:
            return trouve
        for c in range(self.larg):
            for r, dr in ((0, -1), (self.long - 1, 1)):
                if dr < 0 or not self.fond_mortel:
                    self._tester(autre, c, r, 0, dr, trouve)
        for r in range(self.long):
            for c, dc in ((0, -1), (self.larg - 1, 1)):
                self._tester(autre, c, r, dc, 0, trouve)
        return trouve

    def portes(self, autre):
        """Les passages vers l'autre salle, regroupes par ouverture (cases collees)."""
        restantes, groupes = set(self.passages(autre)), []
        while restantes:
            groupe, file = set(), [restantes.pop()]
            while file:
                c, r = file.pop()
                groupe.add((c, r))
                for voisine in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
                    if voisine in restantes:
                        restantes.remove(voisine)
                        file.append(voisine)
            groupes.append(tuple(sorted(groupe)))
        return sorted(groupes)

    def fuites(self, autre):
        """Les ouvertures qui se referment derriere Madeline : on ne compte pas dessus, mais on les mure."""
        bouchons, self.bouchons = self.bouchons, []
        toutes = set(self.passages(autre))
        self.bouchons = bouchons
        return toutes - set(self.passages(autre))

    def en_face(self, porte, autre):
        """Les cases de l'autre salle ou l'on arrive en passant par cette porte."""
        cases = set()
        for c, r in porte:
            for dc, dr in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                if 0 <= c + dc < self.larg and 0 <= r + dr < self.long:
                    continue
                for decalage in (0, 8):
                    x = self.x + (c + dc) * 8 + 4 + dc * decalage
                    y = self.y + (r + dr) * 8 + 4 + dr * decalage
                    if autre.contient(x, y):
                        case = (int((x - autre.x) // 8), int((y - autre.y) // 8))
                        if autre.libre(*case):
                            cases.add(case)
                        break
        return cases

    def barrieres(self, porte):
        """Des rectangles juste derriere une porte : de quoi la boucher."""
        murs = []
        for c, r in porte:
            for dc, dr, bord in ((-1, 0, c == 0), (1, 0, c == self.larg - 1),
                                 (0, -1, r == 0), (0, 1, r == self.long - 1)):
                if bord:
                    x = {-1: self.x - 8, 0: self.x + c * 8, 1: self.x + self.w}[dc]
                    y = {-1: self.y - 8, 0: self.y + r * 8, 1: self.y + self.h}[dr]
                    murs.append((x, y, 8, 8))
        return murs

    def _tester(self, autre, c, r, dc, dr, trouve):
        x, y = self.x + (c + dc) * 8 + 4, self.y + (r + dr) * 8 + 4
        # les salles font souvent 184 de haut pour 180 affiches : on tolere un petit vide
        if (c, r) in self.mur or any(g < x < d and h < y < b for g, h, d, b in self.bouchons):
            return
        for decalage in (0, 8):
            px, py = x + dc * decalage, y + dr * decalage
            if autre.contient(px, py):
                if autre.libre((px - autre.x) // 8, (py - autre.y) // 8):
                    trouve.append((c, r))
                return


def voisines(salles):
    return {a: {b: p for b in salles if b != a and (p := salles[a].passages(salles[b]))}
            for a in salles}


if __name__ == "__main__":
    import sys
    salles = lire_carte(sys.argv[1])
    for nom, liens in voisines(salles).items():
        s = salles[nom]
        print(nom, (s.x, s.y, s.w, s.h), {b: len(p) for b, p in liens.items()})
