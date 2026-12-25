"""Lit, sans jamais rien y ecrire, les succes Celeste deja obtenus sur le compte Steam de ce Mac.

    python3 succes.py
"""
import glob
import os
import struct
import time

STEAM = os.path.expanduser("~/Library/Application Support/Steam/appcache/stats/")
CELESTE = "504230"


def lire(octets, p=0):
    """Le format de Steam : des dictionnaires emboites, (type, nom, valeur) a la suite."""
    contenu = {}
    while True:
        genre, p = octets[p], p + 1
        if genre == 8:
            return contenu, p
        fin = octets.index(0, p)
        nom, p = octets[p:fin].decode("utf8", "replace"), fin + 1
        if genre == 0:
            contenu[nom], p = lire(octets, p)
        elif genre == 1:
            fin = octets.index(0, p)
            contenu[nom], p = octets[p:fin].decode("utf8", "replace"), fin + 1
        elif genre in (2, 3, 4, 6):
            contenu[nom], p = struct.unpack("<i", octets[p:p + 4])[0], p + 4
        elif genre in (7, 10):
            contenu[nom], p = struct.unpack("<q", octets[p:p + 8])[0], p + 8
        else:
            raise ValueError(f"type inconnu : {genre}")


def ouvrir(chemin):
    with open(chemin, "rb") as fichier:
        return next(iter(lire(fichier.read() + b"\x08")[0].values()))


def tous():
    """Nom du succes -> (titre francais, heure ou il a ete obtenu, ou None)."""
    regles = ouvrir(STEAM + f"UserGameStatsSchema_{CELESTE}.bin")
    joueur = ouvrir(max(glob.glob(STEAM + f"UserGameStats_*_{CELESTE}.bin"), key=os.path.getmtime))
    return {succes["name"]: (succes["display"]["name"].get("french"), joueur.get(groupe, {}).get("AchievementTimes", {}).get(bit))
            for groupe, regle in regles["stats"].items() for bit, succes in regle.get("bits", {}).items()}


def attendre(nom, secondes=20):
    """Vrai des que Steam a note ce succes."""
    limite = time.time() + secondes
    while time.time() < limite:
        if tous()[nom][1]:
            return True
        time.sleep(1)
    return False


if __name__ == "__main__":
    liste = tous()
    for nom, (titre, heure) in sorted(liste.items(), key=lambda s: s[1][1] or 9e9):
        print("X" if heure else ".", nom, titre, time.ctime(heure) if heure else "")
    print(sum(1 for _, heure in liste.values() if heure), "/", len(liste))
