"""Joue une solution avec de vraies touches de clavier, dans un Celeste sans le mod TAS.

1. Au depart, Madeline s'accroupit quelques fois. Sur chaque image de l'ecran on voit a la fois
   le chrono du jeu et si elle est accroupie : on sait donc a quelle image chaque touche arrive.
2. Les touches de la solution sont ensuite envoyees chacune au milieu de son image.

Les touches sont adressees a Celeste seulement, et tout s'arrete si sa fenetre passe derriere.
"""
import ctypes
import json
import os
import random
import re
import subprocess
import sys
import threading
import time

import Foundation
import numpy as np
import Quartz

import frappe

from ecran import Film, TAILLE, fenetre_devant, lire_chrono, mettre_devant

DOSSIER = os.path.dirname(os.path.abspath(__file__))
IMAGE = 1 / 60
REPERE = os.path.join(DOSSIER, "essais", "repere.json")
# Numero des touches sur un clavier de Mac. La solution se sert de deux touches de saut (J, K)
# et de deux touches de dash (X, C) : dans le jeu ce sont C, K et X, S. Attraper (G) est sur V.
# Pour passer les scenes : pause (S) est sur Entree, et valider (O) sur C, comme le saut.
TOUCHES = {"L": 123, "R": 124, "D": 125, "U": 126, "J": 8, "K": 40, "X": 7, "C": 1, "G": 9,
           "S": 36, "O": 8}


class FenetrePerdue(Exception):
    pass


class EssaiRate(Exception):
    """Cet essai ne peut plus reussir : il faut recommencer le chapitre."""


def priorite():
    """Demande a macOS de ne pas ralentir ce programme, meme s'il est en arriere-plan."""
    sys.setswitchinterval(0.0005)       # le film ne doit pas retenir l'envoi des touches
    ctypes.CDLL("/usr/lib/libSystem.dylib").pthread_set_qos_class_self_np(0x21, 0)
    # 0xFF00000000 : "chaque retard compte" (NSActivityLatencyCritical)
    return Foundation.NSProcessInfo.processInfo().beginActivityWithOptions_reason_(
        0xFF00000000 | 0x00FFFFFF, "jouer a l'image pres")


def attendre(instant):
    """Dort presque jusqu'au bout, puis attend activement : bien plus precis que sleep seul."""
    reste = instant - time.perf_counter()
    if reste > 0.03:
        time.sleep(reste - 0.03)
    while time.perf_counter() < instant:
        pass


class Clavier:
    def __init__(self, pid):
        self.pid, self.tenues, self.perdu, self.arret = pid, set(), False, None
        self.frappeur = None        # le petit programme qui enverra les touches (frappe.py)
        self.repere = None          # le dernier calage reussi : (depart, phase du chrono)
        self.glisse = 0             # de combien de millisecondes l horloge du jeu avait glisse au dernier recalage
        for nom in TOUCHES:         # un essai coupe net a pu laisser une touche enfoncee dans le jeu
            self.touche(nom, False)
        self.surveille = threading.Thread(target=self._surveiller, daemon=True)
        self.surveille.start()

    def _surveiller(self):
        while not self.perdu:
            self.perdu = fenetre_devant() != self.pid
            time.sleep(0.25)

    def touche(self, nom, enfoncee):
        if self.perdu and enfoncee:
            raise FenetrePerdue("Celeste n'est plus au premier plan : j'arrete.")
        if self.arret and enfoncee:
            raise EssaiRate(self.arret)
        Quartz.CGEventPostToPid(self.pid, frappe.frappe(TOUCHES[nom], enfoncee))
        (self.tenues.add if enfoncee else self.tenues.discard)(nom)

    def preparer(self):
        """Lance frappe.py d'avance : il doit etre pret quand la partie commence."""
        if self.frappeur is not None and self.frappeur.poll() is None:
            return
        self.frappeur = subprocess.Popen([sys.executable, os.path.join(DOSSIER, "frappe.py"), str(self.pid)],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.frappeur.stdout.readline()

    def tout_lacher(self):
        for nom in list(self.tenues):
            self.touche(nom, False)


def evenements(mouvements):
    """[(image, touche, enfoncee ?), ...] : seulement les moments ou une touche change."""
    liste, image, tenues = [], 0, set()
    for duree, touches in mouvements + [[0, []]]:
        voulues = set(touches)
        liste += [(image, t, False) for t in sorted(tenues - voulues)]
        liste += [(image, t, True) for t in sorted(voulues - tenues)]
        tenues, image = voulues, image + duree
    return liste


def cote_du_visage(photo, x, y):
    """Dans l'eau : de combien son visage (blanc) est a droite de ses cheveux (roses), en points d'ecran."""
    carre = photo[max(0, 28 + y * 3 - 110):28 + y * 3 + 70, max(0, x * 3 - 110):x * 3 + 110, :3].astype(np.float32)
    bleu, vert, rouge = carre[..., 0], carre[..., 1], carre[..., 2]
    cheveux = (rouge > vert + 15) & (rouge > 150)
    if not cheveux.any():
        return np.nan
    colonnes = np.arange(carre.shape[1])
    milieu = (cheveux * colonnes).sum() / cheveux.sum()
    ligne = int(np.median(np.where(cheveux.any(1))[0]))
    autour = np.zeros(cheveux.shape, bool)
    autour[max(0, ligne - 20):ligne + 25, max(0, int(milieu) - 30):int(milieu) + 30] = True
    visage = (carre.min(2) > 225) & autour
    return (visage * colonnes).sum() / visage.sum() - milieu if visage.any() else np.nan


def caler(clavier, x, y, appuis=24, nage=False, seulement_accroupie=False):
    """Trouve `depart` : l'image n du jeu lit les touches arrivees avant depart + n * IMAGE.

    x, y : ou se trouve Madeline dans la salle, pour savoir ou regarder.
    nage : dans l'eau elle ne peut pas s'accroupir, alors elle se retourne (a gauche, puis de nouveau a droite).
    """
    clavier.preparer()
    envois = []
    with Film(clavier.pid, garder=lambda photo: photo[:, :max(176, x * 3 + (110 if nage else 30))]) as film:
        if film.taille != TAILLE:
            raise EssaiRate(f"La fenetre fait {film.taille} au lieu de {TAILLE}.")
        instant = time.perf_counter() + 0.4
        if nage:
            clavier.touche("R", True)
            time.sleep(0.06)
            clavier.touche("R", False)
        for n in range(appuis):
            instant += 0.13 + random.random() * 0.05    # a des moments varies de l'image
            touche = "LR"[n % 2] if nage else "D"
            attendre(instant)
            envois.append(time.perf_counter())
            clavier.touche(touche, True)
            attendre(instant + 0.07)
            clavier.touche(touche, False)
        time.sleep(0.3)
    # Le numero de chaque image filmee. Le chrono avance regulierement : une lecture fausse se voit.
    lus = [(t, lire_chrono(photo), photo) for t, photo in film.photos]
    lus = [(t, n, photo) for t, n, photo in lus if n is not None]
    if len(lus) < 100:
        raise EssaiRate(f"Chrono illisible ({len(lus)} images lues sur {len(film.photos)}).")
    centre = phase_du_chrono([(t, n) for t, n, _ in lus])
    images = []
    for t, n, photo in lus:
        prevu = t * 60 + centre
        numero = n + 1000 * round((prevu - n) / 1000)
        if abs(numero - prevu) < 4:
            images.append((t, numero, photo))
    def changements(ecarts, saut):
        """Pour chaque appui, entre quelles images du jeu on voit Madeline bouger."""
        vus = []
        for numero, envoi in enumerate(envois):
            sens = -1 if nage and numero % 2 == 0 else 1
            for (t0, n0, _), (t1, n1, _), avant, apres in zip(images, images[1:], ecarts, ecarts[1:]):
                if envoi + 0.005 < t1 < envoi + 0.1 and (apres - avant) * sens > saut:
                    vus.append((envoi, n0, n1))
                    break
        return vus

    vus = []
    if nage:
        vus = changements(np.array([cote_du_visage(photo, x, y) for _, _, photo in images]), 4)
    else:
        # Accroupie ou debout ? On regarde sa tete quand elle est debout, ou tout son corps si le decor a la couleur
        # de ses cheveux. S'accroupir change l'image d'un coup ; se relever prend plusieurs images.
        sol = 28 + y * 3
        # (quand il y a du vent, ses cheveux bougent sans arret : on regarde aussi de petits carres du cote du visage)
        petits = [(sol + h, sol + h + 9, x * 3 + g, x * 3 + g + 9) for h in range(-52, -20, 6) for g in range(-12, 19, 6)]
        for haut, bas, gauche, droite in ((sol - 40, sol - 28, x * 3 - 9, x * 3 + 7), (sol - 52, sol + 2, x * 3 - 27, x * 3 + 27), *petits):
            if len(vus) > appuis * 0.8:
                break
            zones = np.stack([p[max(0, haut):bas, max(0, gauche):droite, :3].astype(np.float32) for _, _, p in images])
            debout = np.median([zone for zone, (t, _, _) in zip(zones, images) if t < envois[0]], 0)
            ecarts = np.abs(zones - debout).mean((1, 2, 3))
            vus = max(vus, changements(ecarts, np.percentile(ecarts, 95) / 4), key=len)
    if len(vus) < appuis / 2:
        if not nage and not seulement_accroupie and len(vus) < 3:
            print("  elle ne s'accroupit pas : je me cale en la faisant se retourner", flush=True)
            dans_le_menu(clavier.pid, ("D", 0.3), ("O", 3))      # "Retry" : elle avait nage vers le bas
            return caler(clavier, x, y, appuis, nage=True)
        raise EssaiRate(f"Je ne vois que {len(vus)} mouvements sur {appuis}.")
    # Chaque appui dit : "je suis arrive apres l'image n0 et avant l'image n1".
    estime = np.median([envoi - n1 * IMAGE for envoi, _, n1 in vus])
    essais = estime + np.arange(-0.035, 0.035, 0.00025)
    accords = np.array([sum(n0 * IMAGE + d < envoi <= n1 * IMAGE + d for envoi, n0, n1 in vus) for d in essais])
    bons = essais[accords == accords.max()]
    print(f"calage : {accords.max()} appuis d'accord sur {len(vus)} vus, "
          f"a {(bons[-1] - bons[0]) * 500 + 0.1:.1f} ms pres", flush=True)
    clavier.accords = int(accords.max())
    clavier.repere = float(bons.mean()), centre
    if accords.max() >= 18 and bons[-1] - bons[0] < 0.006:       # un calage sur : on garde l'ecart entre l'image lue et l'image qui ecoute les touches
        with open(REPERE + "l", "a") as fichier:
            fichier.write(json.dumps([clavier.pid, (float(bons.mean()) * 60 + centre) % 1, time.time()]) + "\n")
    with open(REPERE, "w") as fichier:          # il servira encore tant que le jeu reste ouvert
        json.dump([clavier.pid, *clavier.repere, time.time()], fichier)
    return float(bons.mean())


def dernier_repere(pid):
    """Le dernier calage fait depuis que ce jeu est ouvert, ou None."""
    if os.path.exists(REPERE):
        with open(REPERE) as fichier:
            programme, depart, centre, quand = json.load(fichier)
        if programme == pid and time.time() - quand < 180:       # au-dela, mieux vaut se recaler pour de bon
            return depart, centre
    return None


def phase_du_chrono(lus):
    """lus = [(instant, image lue), ...]. L'image du jeu a l'instant 0, a une fraction d'image pres (modulo 1000)."""
    bases = np.array([(n - t * 60) % 1000 for t, n in lus])
    centre = bases[np.argmin([np.abs((bases - b + 500) % 1000 - 500).sum() for b in bases])]
    return centre + float(np.median((bases - centre + 500) % 1000 - 500))


def recaler(clavier):
    """Reprend le dernier calage : le chrono dit de combien le jeu a glisse depuis. Rien a faire faire a
    Madeline, donc utilisable la ou elle ne peut pas rester sans bouger."""
    depart, centre = clavier.repere
    clavier.preparer()
    with Film(clavier.pid, garder=lambda photo: photo[:80, :176].copy()) as film:
        time.sleep(0.8)
    lus = [(t, lire_chrono(photo)) for t, photo in film.photos]
    lus = [(t, n) for t, n in lus if n is not None]
    if len(lus) < 25:
        raise EssaiRate(f"Chrono illisible ({len(lus)} images lues sur {len(film.photos)}).")
    glisse = (centre - phase_du_chrono(lus) + 0.5) % 1 - 0.5        # en images
    print(f"calage precedent, glisse de {glisse * IMAGE * 1000:+.1f} ms", flush=True)
    clavier.glisse = glisse * IMAGE * 1000
    return depart + glisse * IMAGE


def premiere_image(depart, reglage=0.0, delai=90):
    """L'instant ou commencera la solution : au milieu d'une image du jeu, dans une seconde et demie."""
    return depart + (int((time.perf_counter() - depart) / IMAGE) + delai + 0.5) * IMAGE + reglage


def jouer_au_clavier(mouvements, clavier, depart, reglage=0.0, zero=None, duree=IMAGE):
    """Fait envoyer chaque touche au milieu de son image. Renvoie (instant de l'image 0, retards)."""
    if clavier.frappeur is None:
        clavier.preparer()
    zero, doigt = zero or premiere_image(depart, reglage), clavier.frappeur
    programme = {"zero": zero, "duree": duree, "evenements": [(n, TOUCHES[t], bas) for n, t, bas in evenements(mouvements)]}
    doigt.stdin.write(json.dumps(programme) + "\n")
    doigt.stdin.flush()
    reponse = []
    lecture = threading.Thread(target=lambda: reponse.append(doigt.stdout.readline()), daemon=True)
    lecture.start()
    try:
        while lecture.is_alive():
            lecture.join(0.05)
            if clavier.perdu:
                raise FenetrePerdue("Celeste n'est plus au premier plan : j'arrete.")
            if clavier.arret:
                raise EssaiRate(clavier.arret)
    finally:
        if lecture.is_alive():
            doigt.stdin.write("stop\n")
            doigt.stdin.flush()
            lecture.join(2)
        doigt.stdin.close()
        clavier.frappeur = None
    resultat = json.loads(reponse[0])
    if resultat["erreur"]:
        raise EssaiRate(resultat["erreur"])
    return zero, resultat["retards"]


def charger(chapitre):
    with open(os.path.join(DOSSIER, "solutions", f"chapitre{chapitre}.json")) as fichier:
        return json.load(fichier)["mouvements"]


# Ou l'on voit Madeline au debut du chapitre, sur un ecran de 320 x 180.
DEPARTS = {"1": (19, 144), "2": (240, 148), "3": (16, 128), "4": (24, 148)}


def attendre_le_chrono(pid, secondes=25):
    """Le chrono part quand le joueur prend la main sur Madeline."""
    limite = time.time() + secondes
    while time.time() < limite:
        with Film(pid, garder=lambda photo: photo[:80, :176]) as film:
            time.sleep(0.4)
        lus = [n for n in (lire_chrono(photo) for _, photo in film.photos) if n is not None]
        if len(lus) > 12 and 10 < (lus[-1] - lus[0]) % 1000 < 60:
            return
    raise EssaiRate("Le chrono du chapitre n'avance pas : Madeline est-elle bien au depart ?")


def jouer_chapitre(pid, chapitre, reglage=0.0):
    """Joue le chapitre depuis son debut, et garde une petite photo par seconde pour verifier."""
    attendre_le_chrono(pid)
    clavier = Clavier(pid)
    depart = caler(clavier, *DEPARTS[chapitre])
    mouvements = charger(chapitre)
    while not mouvements[0][1]:         # l'attente du debut est deja passee
        mouvements = mouvements[1:]
    zero = premiere_image(depart, reglage)
    suivi, photos = Suivi(chapitre, zero), []

    def garder(photo):
        """Dix fois par seconde : le chrono du jeu. Une fois par seconde : une petite photo."""
        suivi.lire(time.perf_counter(), lire_chrono(photo))
        clavier.arret = suivi.perdue
        if len(suivi.lectures) % 10 == 1:
            photos.append(photo[::2, ::2].copy())
        return photo[:1, :1]

    try:
        with Film(pid, par_seconde=10, garder=garder):
            _, retards = jouer_au_clavier(mouvements, clavier, depart, zero=zero)
            time.sleep(1)
        pire = int(np.argmax(retards))
        print(f"{len(retards)} touches envoyees, pire retard {retards[pire] * 1000:.1f} ms "
              f"a {evenements(mouvements)[pire][0] / 60:.1f} s", flush=True)
    finally:
        print(f"chrono du jeu - chrono prevu, en images : {suivi.changements[-12:]}", flush=True)
        np.save(os.path.join(DOSSIER, "partie", "temoin.npy"), np.stack(photos))
        np.save(os.path.join(DOSSIER, "partie", "chrono.npy"), np.array(suivi.lectures, dtype=float))


class Suivi:
    """Compare le chrono du jeu a celui de la repetition, pour savoir si Madeline suit le trajet.

    Le chrono s'arrete un instant a chaque dash ou a chaque mort : s'il s'ecarte, elle est ailleurs.
    """

    def __init__(self, chapitre, zero):
        chemin = os.path.join(DOSSIER, "solutions", f"chapitre{chapitre}.chrono.npy")
        self.prevu = np.load(chemin) if os.path.exists(chemin) else None
        self.zero, self.lectures, self.ecarts = zero, [], []
        self.base, self.perdue, self.changements = None, None, []

    def lire(self, instant, numero):
        image = int((instant - self.zero) * 60)
        self.lectures.append((instant - self.zero, -1 if numero is None else numero))
        if numero is None or self.prevu is None or not 0 <= image < len(self.prevu):
            return
        self.ecarts.append((numero - int(self.prevu[image])) % 1000)
        if self.base is None:
            if len(self.ecarts) == 15:
                self.base = float(np.median(self.ecarts))
            return
        ecart = float(np.median([(e - self.base + 500) % 1000 - 500 for e in self.ecarts[-15:]]))
        if not self.changements or abs(ecart - self.changements[-1][1]) >= 1:
            self.changements.append((round(image / 60, 1), round(ecart)))
        if abs(ecart) > 6:
            self.perdue = f"Madeline a quitte le trajet vers {image / 60 - 1:.0f} s"


def chapitre_fini(dossier, chapitre):
    """Le jeu a-t-il note ce chapitre comme termine, dans la partie du bot ?"""
    with open(os.path.join(dossier, "Saves", "0.celeste")) as fichier:
        bloc = re.search(rf'<AreaStats ID="{chapitre}".*?<AreaModeStats ([^>]*)>', fichier.read(), re.S)
    return 'Completed="true"' in bloc.group(1).replace('SingleRunCompleted="true"', "")


def dans_le_menu(pid, *etapes):
    """Ouvre le menu pause et appuie sur ces touches : (touche, attente ensuite)."""
    clavier = Clavier(pid)
    for nom, attente in (("S", 0.8), *etapes):
        clavier.touche(nom, True)
        time.sleep(0.1)
        clavier.touche(nom, False)
        time.sleep(attente)


def finir(pid, dossier, chapitre):
    """Apres la derniere touche : attend que le jeu note le chapitre comme termine."""
    for tour in range(20):
        if chapitre_fini(dossier, chapitre):
            return True
        if tour in (2, 8, 14):      # la scene de fin attend : on la passe, deuxieme ligne du menu
            dans_le_menu(pid, ("D", 0.3), ("O", 1))
        time.sleep(2)
    return False


def jouer_jusqu_a_la_fin(pid, dossier, chapitre, essais=6):
    """Rejoue le chapitre jusqu'a le finir : un a-coup du Mac peut faire rater un saut."""
    for essai in range(1, essais + 1):
        try:
            jouer_chapitre(pid, chapitre)
            if finir(pid, dossier, chapitre):
                print(f"chapitre {chapitre} termine a l'essai {essai}", flush=True)
                return True
            raison = "Madeline n'est pas arrivee au bout"
        except EssaiRate as arret:
            raison = arret
            time.sleep(3)           # le temps qu'elle revienne au debut de la salle
        print(f"essai {essai} rate : {raison}", flush=True)
        if essai < essais:
            # "recommencer le chapitre" est l'avant-derniere ligne, et "oui" est au-dessus d'"annuler"
            dans_le_menu(pid, ("U", 0.3), ("U", 0.3), ("O", 0.8), ("U", 0.3), ("O", 5))
    return False


if __name__ == "__main__":
    import partie

    numero = sys.argv[1] if len(sys.argv) > 1 else "1"
    jeu = partie.pid_du_jeu()
    if jeu is None or not mettre_devant(jeu):
        sys.exit("Ouvre d'abord le jeu avec partie.py, et va au debut du chapitre.")
    garde = priorite()
    sys.exit(0 if jouer_jusqu_a_la_fin(jeu, partie.DOSSIER, numero) else 1)
