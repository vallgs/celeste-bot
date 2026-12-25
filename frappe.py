"""Le doigt du bot : un petit programme qui ne fait qu'une chose, envoyer chaque touche a l'heure.

clavier.py filme l'ecran et surveille la partie ; si l'envoi des touches etait dans le meme programme,
une image a analyser pourrait le retarder. Ici, rien ne le derange.

Il recoit deux sortes de lignes : le programme des touches, puis eventuellement "stop".
"""
import ctypes
import gc
import json
import queue
import sys
import threading
import time

import Quartz

IMAGE = 1 / 60


def temps_reel():
    """Demande a macOS de reveiller ce programme pile a l'heure, comme il le fait pour le son."""
    systeme = ctypes.CDLL("/usr/lib/libSystem.dylib")
    base = (ctypes.c_uint32 * 2)()
    systeme.mach_timebase_info(base)
    tic = lambda ms: int(ms * 1e6 * base[1] / base[0])
    # une fois par image, au plus 3 ms de calcul, a finir dans les 6 ms
    regles = (ctypes.c_uint32 * 4)(tic(1000 * IMAGE), tic(3), tic(6), 1)
    systeme.mach_thread_self.restype = ctypes.c_uint32
    return systeme.thread_policy_set(systeme.mach_thread_self(), 2, regles, 4) == 0


def frappe(touche, bas):
    """Une touche toute nue. Sans ca, macOS peut croire que fn est tenue : fn + F, c'est le plein ecran."""
    evenement = Quartz.CGEventCreateKeyboardEvent(None, touche, bas)
    Quartz.CGEventSetFlags(evenement, 0)
    return evenement


def attendre(instant, arret):
    """Dort par petits bouts, puis attend activement pendant les deux dernieres millisecondes."""
    while not arret.is_set():
        reste = instant - time.perf_counter()
        if reste <= 0.002:
            while time.perf_counter() < instant:
                pass
            return
        time.sleep(min(reste - 0.0015, 0.05))


def jouer(pid, zero, evenements, arret, duree=IMAGE):
    """evenements = [(image, numero de touche, enfoncee ?), ...]. Renvoie (retards, erreur)."""
    prets = [(zero + image * duree, touche, bas, frappe(touche, bas))
             for image, touche, bas in evenements]
    # Le tout premier envoi prend 30 ms (macOS ouvre la connexion) : on le fait d'avance, pour rien,
    # en relachant une touche deja relachee.
    Quartz.CGEventPostToPid(pid, frappe(125, False))
    retards, tenues, erreur = [], set(), None
    gc.disable()
    for instant, touche, bas, evenement in prets:
        attendre(instant, arret)
        retard = time.perf_counter() - instant
        if arret.is_set() or retard > IMAGE / 2:
            erreur = "" if arret.is_set() else (
                f"une touche est partie {retard * 1000:.0f} ms trop tard, a {instant - zero:.1f} s")
            break
        Quartz.CGEventPostToPid(pid, evenement)
        (tenues.add if bas else tenues.discard)(touche)
        retards.append(time.perf_counter() - instant)
    for touche in tenues:       # ne jamais laisser une touche enfoncee
        Quartz.CGEventPostToPid(pid, frappe(touche, False))
    return retards, erreur


if __name__ == "__main__":
    pid, lignes, arret = int(sys.argv[1]), queue.Queue(), threading.Event()

    def ecouter():
        for ligne in sys.stdin:
            if ligne.strip() == "stop":
                break
            lignes.put(json.loads(ligne))
        arret.set()             # "stop", ou clavier.py s'est arrete
        lignes.put(None)

    threading.Thread(target=ecouter, daemon=True).start()
    print("pret", temps_reel(), flush=True)
    programme = lignes.get()
    if programme:
        retards, erreur = jouer(pid, programme["zero"], programme["evenements"], arret, programme.get("duree", IMAGE))
        print(json.dumps({"retards": retards, "erreur": erreur}), flush=True)
