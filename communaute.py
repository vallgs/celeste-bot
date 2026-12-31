"""Joue au clavier, dans le vrai jeu, un trajet tire des TAS de la communaute.

Merci a VampireFlower, UltraMarlin, EuniverseCat, ShootMe et aux autres auteurs :
https://github.com/VampireFlower/CelesteTAS   (sans licence : leurs fichiers restent hors du depot)

    python3 communaute.py 5b        Madeline doit etre au depart du chapitre
    python3 communaute.py 5b 8 2    8 essais de la 2e partie seulement (depart au point de passage)

Un trajet = quelques parties. Avant chacune Madeline est immobile : on en profite pour se recaler.
Si elle meurt en route, on reprend au dernier point de passage.
"""
import collections
import json
import os
import subprocess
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
clavier.TOUCHES.update({"Z": 3, "V": 11, "N": 7, "W": 45})      # F, B, X (parler : la meme touche que le dash, il faut etre posee a cote), et la lettre N : un dash, rien d'autre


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


def se_caler(c, x, y, places=()):
    """La camera du vrai jeu n'est pas toujours tout a fait celle de la copie : on essaie plusieurs places."""
    for essai, (x, y) in enumerate([(x, y), *places, (160, 168), (160, 160), (160, 152), (160, 144)]):
        try:
            depart = caler(c, x, y, seulement_accroupie=essai < 4 + len(places))
            if places and c.accords < 16:       # trop peu d'appuis d'accord : ce calage serait faux d'une fraction d'image
                os.path.exists(clavier.REPERE) and os.remove(clavier.REPERE)
                raise EssaiRate(f"calage peu sur ({c.accords} appuis d'accord), je recommence")
            return depart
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


def duree_du_rythme(r):
    """Combien d'images un bloc reste allume, et combien dure un tour de toutes les couleurs."""
    une = 80 / r.get("tempo", 1)
    return une, une * r.get("couleurs", 2)


def lire_le_rythme(pid, r):
    """Les blocs-cassette s'allument chacun leur tour, 80 images par couleur au tempo 1 : on en regarde un, avec le chrono de la meme photo.

    r : {"zone": [x, y, largeur, hauteur], "attente": images entre l'allumage et le depart, "couleurs": 2 a 4, "tempo": 1}.
    Renvoie (instant, compte, allumage)."""
    x, y, l, h = r["zone"]
    allume_dure, tour = duree_du_rythme(r)
    vus = []

    def garder(photo):
        vus.append((time.perf_counter(), lire_chrono(photo), float(photo[y:y + h, x:x + l, :3].mean())))
        return photo[:1, :1]

    with Film(pid, par_seconde=60, garder=garder):
        time.sleep(max(6, 1.3 * tour / 60))
    vus = [(t, n, v) for t, n, v in vus if n is not None]
    if len(vus) < 60:
        raise EssaiRate(f"rythme illisible ({len(vus)} photos)")
    t0, n0 = vus[0][:2]
    comptes = np.array([n0 + (t - t0) * 60 + (n - n0 - (t - t0) * 60 + 500) % 1000 - 500 for t, n, _ in vus])
    clair = np.array([v for _, _, v in vus])
    if clair.max() - clair.min() < 25:
        raise EssaiRate("je ne vois pas le bloc changer")
    allume = clair > (clair.max() + clair.min()) / 2
    essais = np.arange(0, tour, .5)
    notes = np.array([int((((comptes - p) % tour < allume_dure) == allume).sum()) for p in essais])
    bons = essais[notes == notes.max()]
    if bons.min() < tour / 4 and bons.max() > tour * 3 / 4:      # l'allumage tombe a cheval sur le zero
        bons = np.where(bons > tour / 2, bons - tour, bons)
    instant0 = float(np.median([t - (n - n0) / 60 for (t, _, _), n in zip(vus, comptes)]))
    print(f"  rythme : allumage a {np.mean(bons):.1f} sur {tour:.0f} ({len(bons)} valeurs possibles, {notes.max()} photos sur {len(vus)})", flush=True)
    # les comptes sont entiers : un allumage a l'image A donne les valeurs A - 0.5 et A
    return instant0, n0, float(np.max(bons)), len(bons) <= 2


def jouer_partie(pid, c, part, fin=(), decalage=0, rate_ici=0, compte=None):
    # le dernier calage sert encore quelques minutes, tant que l'horloge du jeu n'a pas trop glisse
    c.repere = None if rate_ici % 2 else dernier_repere(pid)
    depart = recaler(c) if c.repere else None
    if depart is None or abs(c.glisse) > 2.5:
        depart = se_caler(c, *part["ecran"], [tuple(p) for p in part.get("places", ())])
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
    if part.get("rythme"):
        for _ in range(4):      # il faut l'allumage a l'image pres : si deux images restent possibles, on relit
            t0, n0, allumage, sur = lire_le_rythme(pid, part["rythme"])
            if sur or part["rythme"].get("tempo", 1) != 1:
                break
        zero = premiere_image(depart, delai=90)
        glisse = -3 + [0, 1, -1, 0, 2, -2][rate_ici % 6]      # (mesure en comparant le chrono du vrai jeu a celui de la copie)
        rang = n0 + (zero - t0) * 60
        image = np.floor(rang + .1)        # le rang est un nombre entier d images, lu avec 0.1 a 0.8 de plus
        zero += round((allumage + part["rythme"]["attente"] + glisse - image) % duree_du_rythme(part["rythme"])[1]) * clavier.IMAGE
        print(f"  allumage {allumage:.1f}, image {rang:.2f} -> je pars au rang {n0 + (zero - t0) * 60 - allumage:.1f} du rythme (essai {glisse:+d})", flush=True)
    elif compte and part.get("cycle", 1) > 1:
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
    depuis = recalages[-1][1] if recalages else 165 if recommence else 0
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
        with Film(pid, par_seconde=60 if loupe or part.get('repart') else 30 if recalages else 10, garder=garder):
            retards, fait = [], 0
            for fin_du_retry, appui in recalages:
                # Recharger la salle fait perdre quelques images au vrai jeu, jamais le meme nombre : on joue jusque-la,
                # on relit le chrono, et on decale toute la suite d'autant.
                bout, mouvements = couper(mouvements, fin_du_retry - fait)
                retards += jouer_au_clavier(bout, c, depart, zero=zero + fait * clavier.IMAGE)[1]
                c.preparer()
                while time.perf_counter() < zero + (appui - (9 if part.get('repart') else 14)) * clavier.IMAGE:
                    time.sleep(0.004)
                avant = [e for n, e in lus if 5 <= n < recalages[0][0] - 45]
                apres = [e for n, e in lus if n > fin_du_retry + 66][-24:]
                if part.get("repart"):      # premiere salle du chapitre : "recommencer" remet le chrono a zero, ici comme dans la copie
                    avant = [float(os.environ.get("RETARD_ECRAN", "-1.75"))] * 5      # le retard normal de l'affichage (mesure) : ce n'est pas une image perdue
                    apres = [e for n, e in lus if n > fin_du_retry + 66 and suivi.prevu[n] > 0][-24:]      # (tant qu'il est a zero, il ne dit rien)
                if len(avant) < 5 or len(apres) < 5:
                    raise EssaiRate(f"chrono illisible pour se recaler ({len(avant)} et {len(apres)} lectures)")
                # (une lecture fausse de temps en temps : on ne garde que celles qui s'accordent)
                avant, apres = ([e for e in liste if abs(e - np.median(liste)) < 3] for liste in (avant, apres))
                if len(avant) < 4 or len(apres) < 4:
                    raise EssaiRate(f"les lectures du chrono ne s'accordent pas ({[round(e, 1) for n, e in lus if n > fin_du_retry + 6][::4]}, {[int(n) for n, e in lus if n > fin_du_retry + 6][::4]})")
                ecart = float(np.mean(apres) - np.mean(avant))
                perdues = round(ecart)
                print(f"  recalage : {ecart:+.2f} image(s) d'ecart apres le rechargement ({len(avant)} et {len(apres)} lectures)", flush=True)
                zero = debut - perdues * clavier.IMAGE
                suivi.zero, suivi.depuis, suivi.base, suivi.ecarts, fait = zero, recalages[-1][1], None, [], fin_du_retry     # (deux rechargements : on ne surveille qu'apres le dernier)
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
        if part.get("rythme"):      # de quoi comparer chaque essai a la copie (essais/signature_rythme.py)
            np.save(os.path.join(clavier.DOSSIER, "partie", f"lectures_{part['salle']}_{rate_ici}_{glisse}.npy"), np.array(suivi.lectures))
        if loupe_photos:
            np.savez(os.path.join(clavier.DOSSIER, "partie", "loupe.npz"), images=np.array([i for i, _ in loupe_photos]),
                     photos=np.stack([p for _, p in loupe_photos]))
        if photos:
            np.save(os.path.join(clavier.DOSSIER, "partie", "temoin.npy"), np.stack(photos[-600:]))


PAIRES = {"W": ("W", "C"), "C": ("W", "C"), "J": ("J", "K"), "K": ("J", "K"), "Z": ("Z", "V"), "V": ("Z", "V")}


def alterner(mouvements):
    """Chaque nouvel appui (dash ou saut) prend l'autre touche. Quand le trajet ne relache une touche qu'une seule image,
    le vrai jeu ne voit pas toujours le relachement, et le nouvel appui serait perdu."""
    tenues, derniere, pause = {}, {}, False       # touche du trajet -> touche envoyee, tant qu'elle est tenue
    for m in mouvements:
        menu, pause = pause, "S" in m[1]
        if menu:        # juste apres la pause, C sert a confirmer dans le menu : K ne le fait pas
            tenues = {t: t for t in m[1]}
            continue
        prises, suite = set(tenues.values()), {}
        for t in m[1]:
            if t in tenues or t not in PAIRES:
                suite[t] = tenues.get(t, t)
                continue
            libres = [k for k in PAIRES[t] if k not in prises and k not in suite.values()] or [t]
            suite[t] = next((k for k in libres if k != derniere.get(PAIRES[t])), libres[0])
            derniere[PAIRES[t]] = suite[t]
        tenues, m[1] = suite, list(suite.values())


def jouer_long(pid, c, part, rate_ici=0):
    """Un long trajet d'une traite. A chaque pause d'au moins 22 images, on relit le chrono et on decale la suite
    de la fraction d'image dont le vrai jeu a glisse, pour que chaque touche tombe au milieu de son image."""
    c.repere = None if rate_ici % 2 else dernier_repere(pid)
    depart = recaler(c) if c.repere else None
    if depart is None or abs(c.glisse) > 2.5:
        depart = se_caler(c, *part["ecran"])
    attente = 60        # elle commence par ne rien faire : le chrono donne la reference
    prevu = np.array([part["chrono"][0] - attente + i for i in range(attente)] + part["chrono"])
    mouvements, avant = [[attente, []]] + [list(m) for m in part["mouvements"]], []
    for m in mouvements:
        m[1] = ["X" if t == "C" and "N" in avant else "W" if t == "X" else t for t in m[1]]
        avant = m[1]
    alterner(mouvements)
    touches = [(n, clavier.TOUCHES[t], bas) for n, t, bas in clavier.evenements(mouvements)]
    rangs = sorted({n for n, _, _ in touches})
    pauses = [(a, b) for a, b in zip([0] + rangs, rangs) if b - a >= 22]
    droit = np.array([0 <= i - 4 and i + 4 < len(prevu) and prevu[i + 4] - prevu[i - 4] == 8 for i in range(len(prevu))])
    doigt = subprocess.Popen([sys.executable, os.path.join(clavier.DOSSIER, "frappe_longue.py"), str(pid)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    doigt.stdout.readline()
    # Le jeu lit le clavier juste apres avoir dessine l'image d'avant : plus le dessin est long, plus il lit tard, jamais plus tot.
    # On envoie donc les touches un peu apres le milieu de l'image.
    reglages = [float(v) for v in os.environ.get("REGLAGE", "0").split(",")]
    reglage = reglages[rate_ici % len(reglages)]
    zero = premiere_image(depart, reglage / 1000, delai=90)
    horloge = []        # toutes les lectures du chrono, pour etudier un rate
    suivi, photos, lus, derniere, notes = SuiviDuTrajet(list(prevu), zero), [], [], [0.0], []
    suivi.prevu = prevu % 1000
    c.arret, perdues = None, 0
    boucle = collections.deque(maxlen=260) if os.environ.get("BOUCLE") else None     # le film des dernieres secondes, pour comprendre un rate

    def garder(photo):
        instant, numero = time.perf_counter(), lire_chrono(photo)
        suivi.lire(instant, numero)
        rang = (instant - zero) * 60
        if numero is not None:
            horloge.append((rang + perdues, numero))
        if numero is not None and 0 <= rang < len(prevu) and droit[int(rang)]:
            lus.append((rang, (numero - prevu[int(rang)] - rang % 1 + 500) % 1000 - 500))
        if time.perf_counter() - derniere[0] > 0.095:
            derniere[0] = time.perf_counter()
            photos.append(photo[::3, ::3, 2::-1].copy())
        if boucle is not None:
            boucle.append((rang + perdues, -1 if numero is None else numero, photo[::2, ::2, 2::-1].copy()))
        return photo[:1, :1]

    try:
        with Film(pid, par_seconde=int(os.environ.get("CADENCE", 12)), garder=garder):
            doigt.stdin.write(json.dumps({"zero": zero, "evenements": touches}) + "\n")
            doigt.stdin.flush()
            base, perdues = None, 0
            for a, b in pauses:
                while time.perf_counter() < zero + (b + perdues - 7) * clavier.IMAGE:
                    if suivi.perdue or doigt.poll() is not None or c.perdu:
                        break
                    time.sleep(0.003)
                if suivi.perdue or doigt.poll() is not None or c.perdu:
                    break
                ici = [e for n, e in lus if a + perdues + 4 <= n]
                ici = [e for e in ici if abs(e - np.median(ici)) < 1.2]
                if len(ici) < 3:
                    continue
                if base is None:
                    base = float(np.mean(ici))
                    continue
                ecart = float(np.mean(ici)) - base
                notes.append((a, round(ecart, 2), len(ici)))
                if abs(ecart + perdues) > 2.5:      # d'un coup : elle a rate un dash, ou elle est morte
                    suivi.perdue = f"le chrono a saute de {ecart + perdues:+.1f} image(s) avant l'image {a} ({a / 60:.0f} s)"
                    break
                if abs(ecart + perdues) > 0.1:
                    perdues = -ecart
                    doigt.stdin.write(f"decale {b} {perdues * clavier.IMAGE}\n")
                    doigt.stdin.flush()
                    suivi.zero, suivi.ecarts = zero + perdues * clavier.IMAGE, []
            while doigt.poll() is None and not suivi.perdue and not c.perdu:
                time.sleep(0.02)
            if not suivi.perdue and not c.perdu:
                time.sleep(1)
        if suivi.perdue or c.perdu:
            erreur = EssaiRate(suivi.perdue or "Celeste n'est plus au premier plan")
            erreur.image = int(horloge[-1][0]) if horloge else 0
            raise erreur
        fin = json.loads(doigt.stdout.readline())
        if fin["erreur"]:
            raise EssaiRate(fin["erreur"])
        print(f"  {len(fin['retards'])} touches, pire retard {max(fin['retards']) * 1000:.1f} ms", flush=True)
    finally:
        if doigt.poll() is None:
            doigt.stdin.write("stop\n")
            doigt.stdin.flush()
            doigt.wait(3)
        print(f"  images perdues (image, ecart, lectures) : {notes[-12:]}", flush=True)
        print(f"  chrono du jeu - chrono prevu : {suivi.changements[-8:]}", flush=True)
        if photos:
            np.save(os.path.join(clavier.DOSSIER, "partie", "temoin.npy"), np.stack(photos[-400:]))
        np.savez(os.path.join(clavier.DOSSIER, "partie", "horloges", f"{int(time.time())}_{reglage:+.0f}.npz"), horloge=np.array(horloge), reglage=reglage, zero=time.time() - time.perf_counter() + zero)
        if boucle:
            np.savez(os.path.join(clavier.DOSSIER, "partie", f"saut_{rate_ici}.npz"), rangs=np.array([b[0] for b in boucle]),
                     chrono=np.array([b[1] for b in boucle]), photos=np.stack([b[2] for b in boucle]))
        if len(lus) > 20:
            ecarts = np.array([e for _, e in lus])
            local = np.array([ecarts[i] - np.median(ecarts[max(0, i - 8):i + 9]) for i in range(len(ecarts))])
            print(f"  images du jeu en retard : {np.mean((local < -0.45) & (local > -2.4)) * 100:.1f} % sur {len(lus)} lectures", flush=True)
        for i in range(12, len(lus) - 6):       # le premier endroit ou le chrono saute : c'est le dash rate
            saut = np.median([e for _, e in lus[i:i + 6]]) - np.median([e for _, e in lus[i - 12:i]])
            if abs(saut) > 2.2:
                image = int(lus[i][0] + perdues)
                autour = [(n, next(k for k, v in clavier.TOUCHES.items() if v == t), "bas" if bas else "haut")
                          for n, t, bas in touches if image - 9 <= n <= image + 4]
                print(f"  PREMIER SAUT {saut:+.1f} a l'image {image} : {autour}", flush=True)
                tard = [round(lus[j][0] + perdues) for j in range(max(8, i - 120), i)
                        if -2.4 < lus[j][1] - np.median([e for _, e in lus[max(0, j - 8):j + 9]]) < -0.45]
                print(f"  images en retard avant : {tard}", flush=True)
                break
        np.save(os.path.join(clavier.DOSSIER, "partie", "lus.npy"), np.array(lus))


def compter_les_images(pid, vers=None):
    """Combien d'images le chrono du chapitre comptait-il a un instant donne ? Renvoie (instant, images).

    L'ecran ne donne ce nombre qu'a 1000 pres : au tout debut il est petit, ensuite on repart du compte precedent."""
    with Film(pid, garder=lambda photo: photo[:80, :176].copy()) as film:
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
    with Film(pid, garder=lambda photo: photo[:80, :176].copy()) as film:
        time.sleep(1)
    lus = [n for n in (lire_chrono(photo) for _, photo in film.photos) if n is not None]
    return len(lus) < 10 or (lus[-1] - lus[0]) % 1000 < 5


def compteur(pid, c):
    """Le compteur de fraises, affiche en haut a gauche pendant la pause (on ouvre la pause, on photographie, on referme)."""
    for attente in (1.2, 1.6, 2.2, 1.6):
        taper(c, ("S", attente))
        with Film(pid) as film:
            time.sleep(0.3)
        if not film.photos:
            continue
        photo = film.photos[-1][1]
        h, w = photo.shape[:2]
        chiffres = photo[int(h * 0.155):int(h * 0.215), int(w * 0.045):int(w * 0.125), :3].astype(np.int16).copy()      # les chiffres seulement
        blancs = int((chiffres.min(axis=2) > 225).sum()) * 77 * 34 / (chiffres.shape[0] * chiffres.shape[1])
        if 120 < blancs < 360 and (chiffres.max(axis=2) < 40).mean() > 0.25:       # "x 149" en blanc sur fond noir : c'est bien le compteur
            taper(c, ("S", 0.8))
            return chiffres      # sinon le premier appui avait ete ignore : l'appui du tour suivant ouvre la pause
    raise EssaiRate("le compteur de fraises n'est pas lisible")


def reconnaitre(pid, photos, attendue, voisines=False):
    """Le numero de la partie dont l'ecran montre le depart (None si ce n'est aucune) : mourir ne se voit pas au chrono.

    Plusieurs parties peuvent partir du meme endroit (une par fraise) : a ressemblance egale, c'est la partie attendue."""
    with Film(pid) as film:
        time.sleep(0.4)
    vue = contours(reduire(film.photos[-1][1]))
    notes = [accord(vue, contours(photo.astype(np.float32))) for photo in photos]
    if voisines:       # Farewell : les etoiles du fond bougent, aucune note n'est haute ; on compare seulement les salles d'a cote
        notes = [note if abs(i - attendue) < 2 else -1 for i, note in enumerate(notes)]
    k = int(np.argmax(notes))
    if notes[attendue] > notes[k] - 0.06:
        k = attendue
    print(f"  ecran : partie {k + 1} (ressemblance {notes[k]:.2f})", flush=True)
    if voisines:       # et on ne repasse jamais par la carte : ce serait recommencer tout le morceau
        return k
    if notes[k] > float(os.environ.get("SEUIL", 0.7)):
        return k
    np.save(os.path.join(clavier.DOSSIER, "partie", "inconnu.npy"), film.photos[-1][1][::2, ::2, 2::-1])
    return None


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
    rates_ici = {}
    flou, k, rates, neuve = 0, depuis - 1, 0, True       # neuve : le chapitre vient d'etre ouvert a cette partie
    memoire = os.path.join(clavier.DOSSIER, "partie", f"prises_{trajet}.json")      # les fraises deja comptees : inutile de les reprendre
    prises = set(json.load(open(memoire))) if os.path.exists(memoire) else set()
    while rates < essais:
        while k in prises and k + 1 < len(parties) and parties[k + 1]["debut"] == parties[k]["debut"]:
            print(f"partie {k + 1} : fraise deja prise, je passe", flush=True)
            k += 1
        part, derniere = parties[k], k == len(parties) - 1
        print(f"partie {k + 1} sur {len(parties)} (salle {part['salle']}), {rates} rate(s)", flush=True)
        perdue = False
        try:
            c = Clavier(pid)
            if not neuve:       # elle arrive en courant ou en bondissant : on la laisse finir, puis "recommencer la salle"
                time.sleep(3)
                if not part.get("doree"):       # avec une fraise doree, "recommencer la salle" la ferait perdre
                    taper(c, ("S", 0.5), ("D", 0.3), ("O", 3))
                if part.get("apres_scene"):       # la premiere fois a passe la scene, la seconde recommence la salle
                    taper(c, ("S", 0.5), ("D", 0.3), ("O", 3))
            if neuve and part.get("scene"):     # une scene bloque le depart : pause, puis "passer la scene"
                taper(c, ("S", 0.8), ("D", 0.3), ("O", 3))
            attendre_le_chrono(pid)
            compte = compter_les_images(pid) if neuve else None
            time.sleep(4)
            if vues is not None:
                ici = k if part.get("doree") and not neuve else reconnaitre(pid, vues, k, parties[-1].get("troncon"))     # en plein enchainement, elle ne peut etre qu'ici
                if ici is None:
                    neuve = perdue = False
                    flou += 1
                    if par_salles and flou % 2 == 0:    # un nouveau "recommencer la salle" avant de repasser par la carte
                        perdue = True
                    if par_salles and not perdue:
                        raise EssaiRate("je ne reconnais pas l'ecran, je recommence la salle")
                    raise EssaiRate("elle est morte dans une autre salle")
                if ici != k and par_salles:
                    k = ici
                    while k in prises and k + 1 < len(parties) and parties[k + 1]["debut"] == parties[k]["debut"]:
                        k += 1
                    part, derniere = parties[k], k == len(parties) - 1
                if ici != k and rates < essais - 1:
                    neuve = False       # pour repasser par la carte, et choisir la bonne partie
                    raise EssaiRate(f"elle est au depart de la partie {ici + 1}")
                if ici != k:
                    print(f"  elle est en fait au depart de la partie {ici + 1}", flush=True)
                    k = ici
                    part, derniere = parties[k], k == len(parties) - 1
            baie = part.get("etape", "").startswith("*") and not part.get("doree") and k not in prises
            avant = compteur(pid, c) if baie else None
            if part.get("fraises"):
                jouer_long(pid, c, part, rates)
                print("trajet joue jusqu'au bout", flush=True)
                return True
            if rates_ici.get(k):       # deja ratee : mes calculs font sauter des images au jeu, je les suspends le temps de la partie
                subprocess.run(["bash", "essais/calcul.sh", "pause"], capture_output=True)
            try:
                jouer_partie(pid, c, part, fin if derniere else (), part.get("reste", rates % part.get("cycle", 1)), rates, compte)
            finally:
                subprocess.run(["bash", "essais/calcul.sh", "reprise"], capture_output=True)
            if baie:       # la fraise est-elle vraiment comptee ? le nombre affiche en pause doit avoir change
                time.sleep(5 if part.get("vite") else 1.5)      # vite : une boule de neige va la tuer sur place, on attend qu'elle renaisse
                apres = compteur(pid, c)
                change = float((np.abs(apres - avant).max(axis=2) > 90).mean())
                np.save(os.path.join(clavier.DOSSIER, "partie", f"compteur_{k + 1}.npy"), np.stack([avant, apres]))
                print(f"  compteur de fraises : {change * 100:.2f} % de l'image a change", flush=True)
                if change < 0.012:
                    raise EssaiRate("la fraise n'est pas comptee")
                prises.add(k)
                with open(memoire, "w") as sortie:
                    json.dump(sorted(prises), sortie)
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
            if part.get("etape", "").startswith("*") or part.get("troncon"):       # la derniere fraise est posee, ou le chapitre se joue en plusieurs morceaux : rien d'autre a attendre
                print("trajet joue jusqu'au bout", flush=True)
                return True
            raison = "au bout du trajet, le chrono tourne encore"
        except EssaiRate as erreur:
            raison = erreur
        rates += 1
        rates_ici[k] = rates_ici.get(k, 0) + 1
        print(f"  rate : {raison}", flush=True)
        lectures = os.path.join(clavier.DOSSIER, "partie", "lectures.npy")
        if os.path.exists(lectures):
            os.replace(lectures, os.path.join(clavier.DOSSIER, "partie", f"lectures_{rates % 10}.npy"))
        temoin = os.path.join(clavier.DOSSIER, "partie", "temoin.npy")
        if os.path.exists(temoin):
            os.replace(temoin, os.path.join(clavier.DOSSIER, "partie", f"temoin_{rates % 10}.npy"))
        if getattr(raison, "image", 0) > float(os.environ.get("GARDER", 1e9)):
            print(f"  elle est allee jusqu'a l'image {raison.image} : je la laisse dans cette salle", flush=True)
            return False
        time.sleep(4)
        if part.get("doree"):       # la fraise doree ne pardonne rien : on recommence le chapitre
            taper(Clavier(pid), ("S", 0.8), ("U", 0.3), ("U", 0.3), ("O", 0.8), ("U", 0.3), ("O", 6))
            k, neuve = 0, True
        elif part.get("retour"):       # elle portait une meduse depuis une salle d'avant : perdue en route, on repart du point de passage
            with Film(pid) as film:
                time.sleep(0.4)
            note = accord(contours(reduire(film.photos[-1][1])), contours(vues[k].astype(np.float32)))
            if note > 0.25:       # toujours dans la salle de depart : la meduse y est encore, on reessaie sur place
                print(f"  encore au depart ({note:.2f}) : je reessaie", flush=True)
                neuve = False
            else:
                print(f"  la meduse est perdue ({note:.2f}) : retour au point de passage", flush=True)
                taper(Clavier(pid), ("S", 1.4), ("U", 0.5), ("U", 0.7), ("O", 1), ("O", 9))
                k, neuve = 0, True
        elif par_salles and not perdue:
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
