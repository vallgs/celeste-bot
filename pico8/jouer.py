"""jouer.py : joue tout le mini-jeu cache, au clavier, dans le vrai jeu. Depart : "Huge Mess", au chapitre 3.

    .venv/bin/python pico8/jouer.py            va a la borne, l'ouvre et joue
    .venv/bin/python pico8/jouer.py ouvrir     s'arrete a l'ecran-titre du mini-jeu
    .venv/bin/python pico8/jouer.py titre      l'ecran-titre du mini-jeu est deja affiche

Le mini-jeu avance d'une image toutes les deux images de Celeste et ne depend pas du hasard : une fois cale sur
l'horloge du jeu, on envoie toute la partition d'un coup, depuis l'ecran-titre.
"""
import json
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, ".."))
import numpy as np

import clavier
import partie
import salles
import succes
from clavier import IMAGE, Clavier, EssaiRate, FenetrePerdue, jouer_au_clavier, premiere_image, recaler
from ecran import Film, mettre_devant
from salles import taper

GLISSE = 2.75e-5                    # de combien l'horloge du jeu retarde, par seconde
BORNE = "Pico8OnMainMenu>true"      # la premiere fois, un message annonce que le mini-jeu est debloque


def partition():
    """Depuis l'ecran-titre : une demi-seconde d'attente, puis tout ce qui suit."""
    with open(os.path.join(ICI, "..", "solutions", "pico8.json")) as fichier:
        mouvements = [[n, list(t)] for n, t in json.load(fichier)["mouvements"]]
    while not mouvements[0][1]:
        mouvements = mouvements[1:]
    return [[30, []]] + mouvements


def deja_ouverte():
    with open(os.path.join(partie.DOSSIER, "Saves", "settings.celeste")) as fichier:
        return BORNE in fichier.read()


def photo(pid, nom):
    """Garde ce que montre l'ecran, pour comprendre apres coup."""
    from PIL import Image
    with Film(pid, par_seconde=30) as film:
        time.sleep(0.2)
    Image.fromarray(film.photos[-1][1][:, :, 2::-1]).save(os.path.join(ICI, "..", "essais", f"pico_{nom}.png"))


def aller_a_la_borne(pid):
    """Depuis le point de passage "Huge Mess" du chapitre 3 : joue le trajet, et renvoie le clavier deja cale."""
    claviers = []
    salles.Clavier = lambda pid: claviers.append(Clavier(pid)) or claviers[-1]
    if not salles.jouer(pid, "3-pico"):
        raise EssaiRate("Madeline n'est pas arrivee a la borne.")
    time.sleep(1.5)
    return claviers[-1]


def ouvrir_la_borne(pid, c):
    """Se caler, puis entrer dans le mini-jeu. Renvoie le calage : l'horloge ne change pas de l'autre cote."""
    depart = recaler(c)
    message = not deja_ouverte()
    taper(c, ("X", 5))
    photo(pid, "message")
    if message:
        taper(c, ("O", 1))
    time.sleep(6)           # le faux ordinateur demarre
    photo(pid, "titre")
    return depart


def horloge(pid):
    """(instant, retard) : ou tombent les images du jeu, en fraction d'image. Marche partout, meme sans chrono."""
    with Film(pid, garder=lambda vue: vue[:2, :2].copy()) as film:
        time.sleep(1.5)
    instants = np.array([t for t, _ in film.photos])
    return float(instants.mean()), float(np.angle(np.exp(2j * np.pi * instants / IMAGE).mean()) / (2 * np.pi))


def recaler_sans_chrono(pid, repere):
    """Le jeu glisse de deux millisemes par minute. Renvoie (depart corrige, duree exacte d'une image)."""
    avant, retard_avant, depart = repere
    maintenant, retard = horloge(pid)
    prevu = GLISSE * (maintenant - avant)       # les images se ressemblent toutes : on cherche autour de ce qui est prevu
    glisse = prevu + (((retard - retard_avant) - prevu / IMAGE + 0.5) % 1 - 0.5) * IMAGE
    par_seconde = GLISSE if maintenant - avant < 40 else glisse / (maintenant - avant)
    print(f"l'horloge a glisse de {glisse * 1000:+.1f} ms en {maintenant - avant:.0f} s", flush=True)
    return depart + glisse, IMAGE * (1 + par_seconde)


def recommencer(pid, c):
    """Menu pause, "Reset PICO-8" : retour a l'ecran-titre."""
    taper(c, ("S", 1), ("D", 0.4), ("O", 7))


def jouer(pid, c, depart, duree=IMAGE):
    """Joue toute la partition et garde une petite photo toutes les deux secondes. Vrai si Steam a note le succes."""
    c.preparer()
    photos, debut = [], time.perf_counter()

    def garder(vue):
        photos.append((time.perf_counter() - debut, vue[28::4, ::4, :3].copy()))
        return vue[:1, :1]

    try:
        with Film(pid, par_seconde=2, garder=garder):
            zero, retards = jouer_au_clavier(partition(), c, depart, zero=premiere_image(depart), duree=duree)
            print(f"{len(retards)} touches envoyees, pire retard {max(retards) * 1000:.1f} ms", flush=True)
    finally:
        np.savez_compressed(os.path.join(ICI, "..", "essais", "pico_film.npz"), instants=np.array([t for t, _ in photos]),
                            photos=np.array([p for _, p in photos]))
    photo(pid, "fin")
    return succes.attendre("PICO8", 15)


if __name__ == "__main__":
    vrai = partie.pid_du_jeu()
    if vrai is None or not mettre_devant(vrai):
        sys.exit("Ouvre d'abord le jeu avec partie.py, et va au point de passage \"Huge Mess\" du chapitre 3.")
    garde, calage = clavier.priorite(), os.path.join(ICI, "..", "essais", "pico_calage.json")
    try:
        if "titre" in sys.argv:
            c = Clavier(vrai)
            with open(calage) as fichier:
                repere = json.load(fichier)
        else:
            c = aller_a_la_borne(vrai)
            depart = ouvrir_la_borne(vrai, c)
            repere = [*horloge(vrai), float(depart)]
            with open(calage, "w") as fichier:
                json.dump(repere, fichier)
        for essai in range(1, 1 + (0 if "ouvrir" in sys.argv else 6)):
            print(f"essai {essai}", flush=True)
            if jouer(vrai, c, *recaler_sans_chrono(vrai, repere)):
                print("MINI-JEU GAGNE", flush=True)
                break
            print("  pas encore gagne", flush=True)
            recommencer(vrai, c)
    except (EssaiRate, FenetrePerdue) as raison:
        sys.exit(str(raison))
