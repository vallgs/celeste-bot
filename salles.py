"""Joue un chapitre salle par salle, au clavier : une salle ratee se rejoue, sans tout recommencer.

La solution (bot.py, option par_salles) recommence chaque salle par le menu pause en y entrant.
Chaque morceau part donc toujours de la meme situation, quoi qu'il se soit passe avant.

    python3 salles.py photos 5      sur une copie : une photo de Madeline au depart de chaque salle
    python3 salles.py 5             dans le vrai jeu : joue, compare aux photos, rejoue ce qui rate
    python3 salles.py 5 36          pareil, en reprenant vers le morceau 36
"""
import os
import sys
import time

import numpy as np

import clavier
import partie
import succes
from clavier import Clavier, EssaiRate, FenetrePerdue, IMAGE, caler, jouer_au_clavier, premiere_image, recaler
from ecran import Film, mettre_devant

DOSSIER = os.path.dirname(os.path.abspath(__file__))
RENAITRE = [[4, ["S"]], [20, []], [4, ["D"]], [10, []], [4, ["O"]]]      # comme dans bot.py
ECART_MAX = 0.65    # au-dela, deux photos ne montrent pas la meme salle


def morceaux(mouvements):
    """Coupe la solution a chaque salle recommencee : [mouvements de la salle, ...]."""
    mouvements = [[n, list(t)] for n, t in mouvements]
    debuts = [i for i in range(len(mouvements)) if mouvements[i:i + len(RENAITRE)] == RENAITRE
              and mouvements[i + len(RENAITRE)][0] > 60 and not mouvements[i + len(RENAITRE)][1]]
    return [mouvements[a:b] for a, b in zip(debuts, debuts[1:] + [len(mouvements)])]


def duree(mouvements):
    return sum(n for n, _ in mouvements)


def impossible_a_refaire(parts, k):
    """Le passage ou l'on joue le monstre : le menu n'y propose pas de recommencer la salle."""
    return duree(parts[k][len(RENAITRE):len(RENAITRE) + 1]) >= 500


def finit_par_une_scene(morceau):
    """Le bot y passe une scene par le menu pause. Le vrai jeu met plus ou moins longtemps a en sortir :
    apres ce morceau on s'arrete, et on regarde ou l'on est avant de continuer."""
    return any(morceau[i:i + len(RENAITRE)] == RENAITRE for i in range(1, len(morceau)))


def naissance(morceau):
    """L'image ou Madeline est debout, prete a jouer (juste avant sa premiere touche)."""
    return duree(morceau[:len(RENAITRE) + 1]) - 3


def reduire(photo):
    """Une petite photo en gris, sans la barre de titre ni le chrono."""
    gris = photo[28:568, :, :3].astype(np.float32).mean(-1)
    gris[:70, :200] = 0
    return gris.reshape(135, 4, 240, 4).mean((1, 3))


def contours(photo):
    """Ce qui ressort de la photo : chaque point moins la moyenne de ses voisins. Le temple est si sombre que
    deux salles differentes ont presque la meme luminosite ; leurs contours, eux, n'ont rien a voir."""
    large = np.pad(photo, 3, mode="edge")
    somme = np.cumsum(np.cumsum(np.pad(large, ((1, 0), (1, 0))), 0), 1)
    voisins = (somme[7:, 7:] - somme[:-7, 7:] - somme[7:, :-7] + somme[:-7, :-7]) / 49
    traits = np.clip(photo - voisins, -25, 25)
    traits[:20, :52] = 0        # le chrono
    return traits


def accord(a, b):
    """1 : memes contours. 0 : rien a voir."""
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-6))


def autour(place, taille=10):
    """Le petit carre de la photo reduite ou se trouve Madeline (place : sur un ecran de 320 x 180)."""
    x, y = int(place[0] * 0.75), int((place[1] - 8) * 0.75)
    return (slice(max(0, y - taille), y + taille), slice(max(0, x - taille), x + taille))


class Reperes:
    """Les photos du depart de chaque morceau : pour savoir ou l'on est."""

    def __init__(self, chapitre):
        fichier = np.load(os.path.join(DOSSIER, "solutions", f"chapitre{chapitre}.photos.npz"))
        self.photos, self.places, self.salles = fichier["photos"].astype(np.float32), fichier["places"], fichier["salles"]
        self.contours = [contours(photo) for photo in self.photos]
        # Les photos prises en vraie partie, pour les salles que la copie ne montre pas pareil (camera qui zoome...)
        self.vraies, appris = {}, os.path.join(DOSSIER, "solutions", f"chapitre{chapitre}.vraies.npz")
        if os.path.exists(appris):
            self.vraies = {int(k): [contours(photo.astype(np.float32)) for photo in photos]
                           for k, photos in np.load(appris).items()}

    def visible(self, k):
        """Fausse quand on joue le monstre : l'ecran est presque noir, et sa photo ressemble a toutes les autres."""
        return 0 <= self.places[k][0] <= 320 and 0 <= self.places[k][1] <= 180

    def cachee(self, k):
        """Madeline est sous le chrono, dans le coin en haut a gauche."""
        return self.places[k][0] < 72 and self.places[k][1] < 36

    def pareils(self, j, k):
        """Deux morceaux qui partent du meme endroit de la meme salle (une scene ou une cle les separe)."""
        return self.salles[j] == self.salles[k] and float(np.abs(self.places[j] - self.places[k]).max()) < 3

    def note(self, photo, k, traits=None):
        """De 0 (la photo montre le depart du morceau k : meme salle, Madeline au meme endroit) a 1."""
        traits = contours(photo) if traits is None else traits
        modeles = [self.contours[k], *self.vraies.get(k, [])]
        if not self.visible(k):
            return 1 - max(accord(traits, modele) for modele in modeles)
        ici = autour(self.places[k])
        return 1 - max(accord(traits, modele) + accord(traits[ici], modele[ici]) for modele in modeles) / 2

    def ailleurs(self, photo, k):
        """La photo ressemble-t-elle nettement plus au depart d'une autre salle ? (dans le noir, tout se ressemble)"""
        note = self.note(photo, k)
        # cachee par le chrono, elle ressemble plus a une autre entree de la meme salle : ca ne compte pas
        autres = [j for j in range(len(self.photos)) if self.visible(j) and not self.pareils(j, k)
                  and not (self.cachee(k) and self.salles[j] == self.salles[k])]
        return note > ECART_MAX or min(self.note(photo, j) for j in autres) < note - 0.1

    def reconnaitre(self, photo, prevu):
        """(numero du morceau, note) : le plus ressemblant ; a egalite, le plus proche de celui qu'on attend."""
        traits = contours(photo)
        notes = [self.note(photo, k, traits) if self.visible(k) or k == prevu else 99 for k in range(len(self.photos))]
        mieux = int(np.argmin(notes))
        bons = [k for k, note in enumerate(notes) if note < notes[mieux] + 0.05 or self.pareils(k, mieux)
                or k == prevu and self.cachee(k) and self.salles[k] == self.salles[mieux]]
        k = min(bons, key=lambda k: (abs(k - prevu), notes[k]))
        return k, notes[k]


def taper(c, *touches):
    """Quelques touches dans un menu, sans avoir besoin d'etre a l'image pres : (touche, attente ensuite)."""
    for nom, attente in touches:
        c.touche(nom, True)
        time.sleep(0.07)
        c.touche(nom, False)
        time.sleep(attente)


def verifier_les_reglages():
    """Quand elle vient de mourir, "Retry" est grise et nos touches peuvent tomber dans le menu Options :
    un reglage change (attraper en "Invert"...) fait rater toutes les salles sans qu'on voie pourquoi."""
    with open(os.path.join(partie.DOSSIER, "Saves", "settings.celeste")) as fichier:
        texte = fichier.read()
    for voulu in ("<GrabMode>Hold<", "<CrouchDashMode>Press<", "<Keys>K</Keys>", "<SpeedrunClock>true<"):
        if voulu not in texte:
            raise SystemExit(f"Un reglage du jeu a change (attendu : {voulu}) : a remettre dans Options.")


def recommencer(pid, c, secondes):
    """Recommence la salle par le menu. Renvoie ce qu'on y voit des que Madeline est la : pendant un combat,
    tout a deja bouge une seconde plus tard."""
    taper(c, ("S", 0.35), ("D", 0.2))
    with Film(pid, par_seconde=30, garder=reduire) as film:
        debut = time.perf_counter()
        taper(c, ("O", secondes))
    return [photo for instant, photo in film.photos if instant > debut + 1.4]


def se_retrouver(pid, c, reperes, prevu):
    """Recommence la salle ou l'on est, et regarde laquelle c'est."""
    for _ in range(6):
        photos = recommencer(pid, c, 3)
        k, note = min((reperes.reconnaitre(photo, prevu) for photo in photos[::-5]), key=lambda resultat: resultat[1])
        if note < ECART_MAX:
            return k
        print(f"  je ne reconnais pas l'endroit (au mieux le morceau {k + 1}, note {note:.2f})", flush=True)
        taper(c, ("C", 1.2))        # si un menu etait reste ouvert, le dash le ferme
    raise EssaiRate("Je ne sais plus ou est Madeline.")


def enchainer(pid, c, parts, reperes, k, depart):
    """Joue tous les morceaux a partir du k-ieme. Renvoie le dernier dont le depart etait bon."""
    debuts = np.cumsum([0] + [duree(p) for p in parts[k:]])
    zero = premiere_image(depart, delai=40)
    # (le depart du premier morceau vient d'etre verifie)
    rendez_vous = [(zero + (debuts[i] + naissance(p)) * IMAGE, k + i) for i, p in enumerate(parts[k:]) if i]
    atteint, notes = [k], []

    def garder(photo):
        instant = time.perf_counter()
        while rendez_vous and instant > rendez_vous[0][0] + 0.15:       # trop tard pour celui-la
            rendez_vous.pop(0)
        if rendez_vous and instant >= rendez_vous[0][0] - 0.01:
            _, j = rendez_vous.pop(0)
            petite = reduire(photo)
            note = reperes.note(petite, j)
            notes.append((j + 1, round(note, 2)))
            if reperes.ailleurs(petite, j):
                c.arret = f"le morceau {j} a rate (note {note:.2f})"
            else:
                atteint[0] = j
        if film_complet is not None:
            film_complet.append((instant - zero, reduire(photo).astype(np.uint8)))
        return photo[:1, :1]

    film_complet = [] if os.environ.get("FILMER") else None     # pour comprendre un rate, image par image
    c.arret = None
    try:
        with Film(pid, par_seconde=30, garder=garder):
            jouer_au_clavier([m for p in parts[k:] for m in p], c, depart, zero=zero)
        return len(parts)
    except EssaiRate as raison:
        print(f"  {raison}", flush=True)
        return atteint[0]
    finally:
        c.arret = None
        print(f"  salles reconnues : {notes[-6:]}", flush=True)
        if film_complet:
            np.savez_compressed(os.environ["FILMER"], temps=np.array([t for t, _ in film_complet]), photos=np.array([p for _, p in film_complet]))


def jouer(pid, chapitre, rates_max=60, jusqu_a=None, depuis=1):
    """Joue tout le chapitre (ou seulement les premiers morceaux). A chaque rate, on reprend a la salle ou
    Madeline se trouve. depuis : le morceau attendu (utile quand plusieurs partent du meme endroit)."""
    parts, reperes = morceaux(clavier.charger(chapitre))[:jusqu_a], Reperes(chapitre)
    c, k, rates = Clavier(pid), depuis - 1, {}
    c.repere = clavier.dernier_repere(pid)
    while sum(rates.values()) < rates_max:
        k = se_retrouver(pid, c, reperes, k)
        if pid == partie.pid_du_jeu():
            verifier_les_reglages()
        print(f"morceau {k + 1} sur {len(parts)}", flush=True)
        try:
            # Le dernier calage reste bon quelques minutes. Apres un rate, ou si l'horloge a trop glisse, on le refait
            # (une fois sur trois on garde le rapide : il y a des departs ou elle ne peut pas rester sans bouger).
            depart = recaler(c) if c.repere and rates.get(k, 0) % 3 != 1 else None
            if depart is None or abs(c.glisse) > 2.5 and rates.get(k, 0) % 3 == 0:
                depart = caler(c, *(int(v) for v in reperes.places[k]))
        except EssaiRate as raison:
            print(f"  {raison}", flush=True)
            rates[k] = rates.get(k, 0) + 1
            continue
        # Pendant le calage un tir a pu la toucher, et "Retry" est grise quand elle vient de mourir :
        # on repart d'une salle toute neuve, ou elle a deux secondes de tranquillite.
        if min(reperes.note(photo, k) for photo in recommencer(pid, c, 2.1)[::-3]) > ECART_MAX:
            print("  elle n'est pas revenue au depart", flush=True)
            rates[k] = rates.get(k, 0) + 1
            continue
        halte = next((i + 1 for i in range(k, len(parts)) if finit_par_une_scene(parts[i])
                      and i + 1 < len(parts) and not impossible_a_refaire(parts, i + 1)), len(parts))
        atteint = enchainer(pid, c, parts[:halte], reperes, k, depart)
        if atteint == len(parts):
            return True
        if atteint == halte:
            time.sleep(5)
            k = halte
            continue
        k = atteint
        rates[k] = rates.get(k, 0) + 1
        if impossible_a_refaire(parts, k):
            print("Le monstre n'est pas arrive jusqu'a Madeline : il faut sauvegarder, quitter, et reprendre la.", flush=True)
            return False
        time.sleep(1)
    print("Trop de rates :", {n + 1: r for n, r in rates.items()}, flush=True)
    return False


def apprendre(pid, chapitre, k):
    """En vraie partie, Madeline etant au depart du morceau k + 1 : retient a quoi la salle ressemble vraiment."""
    fichier = os.path.join(DOSSIER, "solutions", f"chapitre{chapitre}.vraies.npz")
    appris = dict(np.load(fichier)) if os.path.exists(fichier) else {}
    c, photos = Clavier(pid), []
    for _ in range(2):
        photos += recommencer(pid, c, 3)[12::8]
        time.sleep(0.5)
    appris[str(k)] = np.array(photos).round().astype(np.uint8)
    np.savez_compressed(fichier, **appris)
    print(f"{len(photos)} photos retenues pour le morceau {k + 1}")


def photographier(chapitre):
    """Sur la copie 1 (fenetre visible) : le depart de chaque morceau, tel que le vrai jeu le montrera."""
    import subprocess

    import bot

    mouvements = [[n, list(t)] for n, t in bot.charger(chapitre)[0]]
    parts, jeu = morceaux(mouvements), bot.Jeu(32281)
    with open(os.path.join(DOSSIER, "copies", "1", "pid")) as fichier:
        pere = fichier.read().strip()
    pid = int(subprocess.run(["pgrep", "-P", pere], capture_output=True, text=True).stdout.split()[0])
    place = os.path.join(DOSSIER, "essais", "place.txt")
    avant, photos, places, noms = duree(mouvements) - sum(duree(p) for p in parts), [], [], []
    tete = bot.couper(mouvements, avant)
    for k, part in enumerate(parts):
        jusque = tete + bot.couper(part, naissance(part))
        camera = (f"EvalLua local n=require('#TAS.EverestInterop.Lua.LuaHelpers') local v=n.GetLevel() local j=n.GetEntity('Player') "
                  f"local f=io.open([[{place}]],'w') f:write(j.X-v.Camera.X,' ',j.Y-v.Camera.Y,' ',v.Session.Level) f:close()")
        lignes = ["EvalLua if oublier then oublier() end", "Set Invincible false", bot.chargement(chapitre), "1"]
        jeu.jouer_lignes(lignes + bot.en_lignes(jusque) + [camera, "ExportGameInfo " + jeu.mesures, "1"], duree(jusque) + 2)
        time.sleep(0.2)
        with Film(pid, par_seconde=30) as film:
            time.sleep(0.2)
        photos.append(reduire(film.photos[-1][1]))
        with open(place) as fichier:
            x, y, salle = fichier.read().split()
        places.append((float(x), float(y)))
        noms.append(salle)
        print(f"morceau {k + 1} : salle {salle}, Madeline en ({float(x):.0f}, {float(y):.0f}) a l'ecran", flush=True)
        tete = tete + part
    np.savez_compressed(os.path.join(DOSSIER, "solutions", f"chapitre{chapitre}.photos.npz"),
                        photos=np.array(photos).round().astype(np.uint8), places=np.array(places), salles=np.array(noms))


if __name__ == "__main__":
    if sys.argv[1] == "photos":
        import bot
        photographier(bot.lire_chapitre(sys.argv[2]))
        sys.exit()
    vrai = partie.pid_du_jeu()
    if vrai is None or not mettre_devant(vrai):
        sys.exit("Ouvre d'abord le jeu avec partie.py, et va au debut du chapitre.")
    if sys.argv[1] == "apprend":        # salles.py apprend <chapitre> <morceau ou se trouve Madeline>
        sys.exit(apprendre(vrai, sys.argv[2], int(sys.argv[3]) - 1))
    garde = clavier.priorite()
    try:
        depuis, dernier, fini = int((sys.argv + [1])[2]), len(morceaux(clavier.charger(sys.argv[1]))), False
        for _ in range(15):     # rien ne suit le dernier morceau : seule la sauvegarde dit s'il est reussi
            if not jouer(vrai, sys.argv[1], depuis=depuis):
                break
            if sys.argv[1].isdigit():
                fini = clavier.finir(vrai, partie.DOSSIER, sys.argv[1])
            else:               # un trajet a part (une cassette, un coeur) : c'est Steam qui dit s'il est reussi
                import bot
                fini = succes.attendre(bot.CHAPITRES[sys.argv[1]]["succes"])
            if fini:
                break
            print("  la fin du chapitre n'est pas notee : on refait le dernier morceau", flush=True)
            depuis = dernier
    except FenetrePerdue as raison:
        sys.exit(str(raison))
    print("CHAPITRE FINI" if fini else "pas fini", flush=True)
