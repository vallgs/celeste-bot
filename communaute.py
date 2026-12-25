"""Joue au clavier, dans le vrai jeu, un trajet tire des TAS de la communaute.

Merci a VampireFlower, UltraMarlin, EuniverseCat, ShootMe et aux autres auteurs :
https://github.com/VampireFlower/CelesteTAS   (sans licence : leurs fichiers restent hors du depot)

    python3 communaute.py 5b        Madeline doit etre au depart du chapitre
    python3 communaute.py 5b 8 2    8 essais de la 2e partie seulement (depart au point de passage)

Un trajet = quelques parties. Avant chacune Madeline est immobile : on en profite pour se recaler.
Si elle meurt en route, on reprend au dernier point de passage.
"""
import json
import os
import sys
import time

import numpy as np

import clavier
import partie
from clavier import Clavier, EssaiRate, Suivi, attendre_le_chrono, caler, dernier_repere, jouer_au_clavier, premiere_image, priorite, recaler
from ecran import Film, lire_chrono, mettre_devant
from salles import RENAITRE, accord, contours, reduire, taper, verifier_les_reglages

TRAJETS = os.path.join(clavier.DOSSIER, "copies", "tas-communaute", "trajets")
# Deux touches de plus : le "demi-dash" (dash accroupi), que ces trajets utilisent beaucoup.
clavier.TOUCHES.update({"Z": 3, "V": 11, "N": 48, "W": 45})      # F, B, et Tab (le journal), et la lettre N : un dash, rien d'autre


# Les dernieres touches, qui la font entrer dans le coeur final : jamais jouees sur les copies.
FINS = {"5b": [(135, ["R", "D"])]}


class SuiviDuTrajet(Suivi):
    """Comme pour un chapitre, mais le chrono attendu vient du trajet."""

    def __init__(self, prevu, zero, depuis=0):
        super().__init__("aucun", zero)
        # pendant qu'elle renait, les copies ne notent pas les images : on remplit le trou
        entier = list(prevu[:1])
        for n in prevu[1:]:
            entier += range(entier[-1] + 1, n) if n - entier[-1] > 5 else ()
            entier.append(n)
        self.prevu = np.array(entier) % 1000
        self.depuis = depuis        # avant cette image, la salle recommence : le chrono peut repartir de zero

    def lire(self, instant, numero):
        if (instant - self.zero) * 60 >= self.depuis:
            super().lire(instant, numero)


def se_caler(c, x, y):
    """La camera du vrai jeu n'est pas toujours tout a fait celle de la copie : on essaie plusieurs places."""
    for essai, (x, y) in enumerate([(x, y), (160, 168), (160, 160), (160, 152), (160, 144)]):
        try:
            return caler(c, x, y, seulement_accroupie=essai < 4)
        except EssaiRate as erreur:
            raison = erreur
            print(f"  {erreur}", flush=True)
    raise raison


def couper(mouvements, images):
    """Coupe une liste de mouvements en deux, apres tant d'images."""
    avant, apres = [], []
    for n, touches in mouvements:
        k = min(n, images)
        images -= k
        if k:
            avant.append([k, touches])
        if n - k:
            apres.append([n - k, touches])
    return avant, apres


def jouer_partie(pid, c, part, fin=(), decalage=0, rate_ici=0, compte=None):
    # le dernier calage sert encore quelques minutes, tant que l'horloge du jeu n'a pas trop glisse
    c.repere = None if rate_ici % 2 else dernier_repere(pid)
    depart = recaler(c) if c.repere else None
    if depart is None or abs(c.glisse) > 2.5:
        depart = se_caler(c, *part["ecran"])
    mouvements = [list(m) for m in part["mouvements"]] + [list(f) for f in fin]
    # X dashe, mais sert aussi a parler et a fermer un menu : on ne l'utilise que pour fermer une pause.
    avant = []
    for m in mouvements:
        m[1] = ["X" if t == "C" and "N" in avant else "W" if t == "X" else t for t in m[1]]
        avant = m[1]
    if part.get("glisse"):      # apres un changement de salle : tout le reste une image plus tot ou plus tard, selon l'essai
        numero, valeurs = part["glisse"]
        mouvements[numero][0] += valeurs[rate_ici % len(valeurs)]
        print(f"  la suite de l'appui {numero} glisse de {valeurs[rate_ici % len(valeurs)]} image(s)", flush=True)
    if part.get("attentes"):    # apres "recommencer la salle", le vrai jeu met quelques images de plus ou de moins
        ajout = part["attentes"][rate_ici % len(part["attentes"])]
        mouvements[len(RENAITRE)][0] += ajout
        print(f"  attente changee de {ajout} images", flush=True)
    # (certains piquants ne regardent Madeline qu'une image sur trois : d'un essai a l'autre on part une image plus tard)
    if compte and part.get("cycle", 1) > 1:
        t0, n0 = compter_les_images(pid, compte)
        zero = premiere_image(depart, delai=90)
        rang = n0 + (zero - t0) * 60
        if rang > 998:      # (mesure : au-dela de 1000 images, le compte lu a l'ecran a une image de retard de plus)
            decalage -= 1
        zero += ((decalage - round(rang)) % part["cycle"]) * clavier.IMAGE
        print(f"  premiere image au rang {rang:.2f}, je pars au reste {decalage}", flush=True)
    else:
        zero = premiere_image(depart, delai=90 + decalage)
    recommence = part["mouvements"][:len(RENAITRE)] == RENAITRE
    recalages = part.get("recalages", [])       # [[fin du "recommencer", premier appui ensuite], ...]
    depuis = recalages[0][1] if recalages else 165 if recommence else 0
    suivi, photos = SuiviDuTrajet(part["chrono"], zero, depuis), []
    debut, lus = zero, []       # tous les chronos lus : (rang prevu, ecart avec la copie)
    c.arret = None
    # LOUPE=440,530 : filme ces images-la a pleine vitesse, pour comprendre un rate
    loupe = [int(v) for v in os.environ.get("LOUPE", "").split(",") if v]
    loupe_photos, derniere = [], [0.0]

    def garder(photo):
        instant, numero = time.perf_counter(), lire_chrono(photo)
        suivi.lire(instant, numero)
        rang = int((instant - debut) * 60)
        if recalages and numero is not None and 0 <= rang < len(suivi.prevu):
            fin = (instant - debut) * 60 - rang         # la fraction d'image deja ecoulee
            lus.append((rang, (numero - int(suivi.prevu[rang]) - fin + 500) % 1000 - 500))
        c.arret = suivi.perdue
        image = (time.perf_counter() - zero) * 60
        if loupe and loupe[0] <= image <= loupe[1]:
            loupe_photos.append((image, photo[::2, ::2, 2::-1].copy()))
        if not photos or time.perf_counter() - derniere[0] > 0.095:
            derniere[0] = time.perf_counter()
            photos.append(photo[::3, ::3, 2::-1].copy())
        return photo[:1, :1]

    try:
        with Film(pid, par_seconde=60 if loupe else 30 if recalages else 10, garder=garder):
            retards, fait = [], 0
            for fin_du_retry, appui in recalages:
                # Recharger la salle fait perdre quelques images au vrai jeu, jamais le meme nombre : on joue jusque-la,
                # on relit le chrono, et on decale toute la suite d'autant.
                bout, mouvements = couper(mouvements, fin_du_retry - fait)
                retards += jouer_au_clavier(bout, c, depart, zero=zero + fait * clavier.IMAGE)[1]
                c.preparer()
                while time.perf_counter() < zero + (appui - 14) * clavier.IMAGE:
                    time.sleep(0.004)
                avant = [e for n, e in lus if 5 <= n < recalages[0][0] - 45]
                apres = [e for n, e in lus if n > fin_du_retry + 66][-24:]
                if len(avant) < 5 or len(apres) < 5:
                    raise EssaiRate(f"chrono illisible pour se recaler ({len(avant)} et {len(apres)} lectures)")
                ecart = float(np.mean(apres) - np.mean(avant))
                perdues = round(ecart)
                print(f"  recalage : {ecart:+.2f} image(s) d'ecart apres le rechargement ({len(avant)} et {len(apres)} lectures)", flush=True)
                zero = debut - perdues * clavier.IMAGE
                suivi.zero, suivi.depuis, suivi.base, suivi.ecarts, fait = zero, appui, None, [], fin_du_retry
            retards += jouer_au_clavier(mouvements, c, depart, zero=zero + fait * clavier.IMAGE)[1]
            # apres la derniere touche, le trajet peut continuer sans rien toucher (Badeline la lance dans la salle suivante)
            reste = 0
            for n, touches in reversed(part["mouvements"]):
                if touches or fin:
                    break
                reste += n
            time.sleep(reste * clavier.IMAGE)
        print(f"  {len(retards)} touches, pire retard {max(retards) * 1000:.1f} ms", flush=True)
    finally:
        c.arret = None
        print(f"  chrono du jeu - chrono prevu : {suivi.changements[-8:]}", flush=True)
        np.save(os.path.join(clavier.DOSSIER, "partie", "lectures.npy"), np.array(suivi.lectures))
        if loupe_photos:
            np.savez(os.path.join(clavier.DOSSIER, "partie", "loupe.npz"), images=np.array([i for i, _ in loupe_photos]),
                     photos=np.stack([p for _, p in loupe_photos]))
        if photos:
            np.save(os.path.join(clavier.DOSSIER, "partie", "temoin.npy"), np.stack(photos[-600:]))


def compter_les_images(pid, vers=None):
    """Combien d'images le chrono du chapitre comptait-il a un instant donne ? Renvoie (instant, images).

    L'ecran ne donne ce nombre qu'a 1000 pres : au tout debut il est petit, ensuite on repart du compte precedent."""
    with Film(pid, garder=lambda photo: photo[:80, :160].copy()) as film:
        time.sleep(0.6)
    lus = [(t, n) for t, n in ((t, lire_chrono(photo)) for t, photo in film.photos) if n is not None]
    if not lus:
        raise EssaiRate("Je ne lis pas le chrono.")
    t0, n0 = vers or (lus[0][0], lus[0][1])
    ecarts = [n - n0 - (t - t0) * 60 for t, n in lus]
    return t0, n0 + float(np.median([(e + 500) % 1000 - 500 for e in ecarts]))


def chrono_arrete(pid):
    """Le chrono du chapitre s'arrete quand il est fini (le coeur final est pris)."""
    time.sleep(2)
    with Film(pid, garder=lambda photo: photo[:80, :160].copy()) as film:
        time.sleep(1)
    lus = [n for n in (lire_chrono(photo) for _, photo in film.photos) if n is not None]
    return len(lus) < 10 or (lus[-1] - lus[0]) % 1000 < 5


def reconnaitre(pid, photos):
    """Le numero de la partie dont l'ecran montre le depart (None si ce n'est aucune) : mourir ne se voit pas au chrono."""
    with Film(pid) as film:
        time.sleep(0.4)
    vue = contours(reduire(film.photos[-1][1]))
    notes = [accord(vue, contours(photo.astype(np.float32))) for photo in photos]
    k = int(np.argmax(notes))
    print(f"  ecran : partie {k + 1} (ressemblance {notes[k]:.2f})", flush=True)
    return k if notes[k] > float(os.environ.get("SEUIL", 0.7)) else None


def par_la_carte(pid, point):
    """Retour a la carte, puis on choisit le point de passage : tout a gauche, puis k fois a droite."""
    taper(Clavier(pid), ("S", 0.8), ("U", 0.5), ("O", 1), ("O", 8), ("O", 2.5),
          *[("L", 0.4)] * 7, *[("R", 0.5)] * point, ("O", 8))


def jouer(pid, trajet, essais=8, fin=(), depuis=1):
    """Joue toutes les parties. Une partie ratee se rejoue depuis son point de passage, par la carte."""
    with open(os.path.join(TRAJETS, trajet + ".json")) as fichier:
        parties = json.load(fichier)["parties"]
    # une partie par salle : apres un rate, on reprend la salle ou elle renait, sans repasser par la carte
    par_salles = all("carte" in p or "point" in p for p in parties)
    vues = os.path.join(TRAJETS, trajet + ".photos.npz")
    vues = np.load(vues)["photos"] if os.path.exists(vues) else None
    k, rates, neuve = depuis - 1, 0, True       # neuve : le chapitre vient d'etre ouvert a cette partie
    while rates < essais:
        part, derniere = parties[k], k == len(parties) - 1
        print(f"partie {k + 1} sur {len(parties)} (salle {part['salle']}), {rates} rate(s)", flush=True)
        perdue = False
        try:
            c = Clavier(pid)
            if not neuve:       # elle arrive en courant ou en bondissant : on la laisse finir, puis "recommencer la salle"
                time.sleep(3)
                taper(c, ("S", 0.5), ("D", 0.3), ("O", 3))
            attendre_le_chrono(pid)
            compte = compter_les_images(pid) if neuve else None
            time.sleep(4)
            if vues is not None:
                ici = reconnaitre(pid, vues)
                if ici is None:
                    neuve = perdue = False
                    if par_salles:
                        perdue = True
                    raise EssaiRate("elle est morte dans une autre salle")
                if ici != k and par_salles:
                    k = ici
                    part, derniere = parties[k], k == len(parties) - 1
                if ici != k and rates < essais - 1:
                    neuve = False       # pour repasser par la carte, et choisir la bonne partie
                    raise EssaiRate(f"elle est au depart de la partie {ici + 1}")
                if ici != k:
                    print(f"  elle est en fait au depart de la partie {ici + 1}", flush=True)
                    k = ici
                    part, derniere = parties[k], k == len(parties) - 1
            jouer_partie(pid, c, part, fin if derniere else (), part.get("reste", rates % part.get("cycle", 1)), rates, compte)
            if not derniere:
                time.sleep(1)
                print(f"partie {k + 1} reussie", flush=True)
                k, neuve = k + 1, False
                if part.get("carte"):       # la partie suivante ne commence pas la ou celle-ci finit
                    par_la_carte(pid, parties[k].get("point", k))
                    neuve = True
                continue
            if chrono_arrete(pid):
                print("trajet joue jusqu'au bout", flush=True)
                return True
            raison = "au bout du trajet, le chrono tourne encore"
        except EssaiRate as erreur:
            raison = erreur
        rates += 1
        print(f"  rate : {raison}", flush=True)
        lectures = os.path.join(clavier.DOSSIER, "partie", "lectures.npy")
        if os.path.exists(lectures):
            os.replace(lectures, os.path.join(clavier.DOSSIER, "partie", f"lectures_{rates % 10}.npy"))
        temoin = os.path.join(clavier.DOSSIER, "partie", "temoin.npy")
        if os.path.exists(temoin):
            os.replace(temoin, os.path.join(clavier.DOSSIER, "partie", f"temoin_{rates % 10}.npy"))
        time.sleep(4)
        if par_salles and not perdue:
            neuve = False
        elif par_salles:
            k = next(j for j, p in enumerate(parties) if p.get("point", j) == parties[k].get("point", k))
            par_la_carte(pid, parties[k].get("point", k))
            neuve = True
        elif neuve:       # "recommencer le chapitre" ramene au point de passage choisi sur la carte
            taper(Clavier(pid), ("S", 0.8), ("U", 0.3), ("U", 0.3), ("O", 0.8), ("U", 0.3), ("O", 6))
        else:
            par_la_carte(pid, parties[k].get("point", k))
            neuve = True
    return False


if __name__ == "__main__":
    jeu = partie.pid_du_jeu()
    if jeu is None or not mettre_devant(jeu):
        sys.exit("Ouvre d'abord le jeu avec partie.py, et va au depart du chapitre.")
    verifier_les_reglages()
    garde = priorite()
    sys.exit(0 if jouer(jeu, sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 8,
                        fin=FINS.get(sys.argv[1], ()),
                        depuis=int(sys.argv[3]) if len(sys.argv) > 3 else 1) else 1)
