"""Le doigt des longs trajets : comme frappe.py, mais on peut decaler la suite pendant qu'il joue.

Le vrai jeu perd une image ou deux chaque fois qu'il charge une salle. communaute.py lit le chrono pendant que
Madeline ne fait rien, et envoie "decale <image> <secondes>" : tout ce qui vient a partir de cette image glisse d'autant.
"""
import gc
import json
import queue
import sys
import threading
import time

import Quartz

from frappe import IMAGE, frappe, temps_reel


def jouer(pid, zero, evenements, arret, decalages):
    prets = [(image, touche, bas, frappe(touche, bas)) for image, touche, bas in evenements]
    Quartz.CGEventPostToPid(pid, frappe(125, False))
    retards, tenues, erreur = [], set(), None
    gc.disable()

    def instant_de(image):
        return zero + image * IMAGE + next((s for depuis, s in reversed(decalages) if image >= depuis), 0)

    for image, touche, bas, evenement in prets:
        while not arret.is_set():
            instant = instant_de(image)
            reste = instant - time.perf_counter()
            if reste <= 0.002:
                while time.perf_counter() < instant:
                    pass
                break
            time.sleep(min(reste - 0.0015, 0.02))
        retard = time.perf_counter() - instant_de(image)
        if arret.is_set() or retard > IMAGE / 2:
            erreur = "" if arret.is_set() else f"une touche est partie {retard * 1000:.0f} ms trop tard, a l'image {image}"
            break
        Quartz.CGEventPostToPid(pid, evenement)
        (tenues.add if bas else tenues.discard)(touche)
        retards.append(time.perf_counter() - instant_de(image))
    for touche in tenues:
        Quartz.CGEventPostToPid(pid, frappe(touche, False))
    return retards, erreur


if __name__ == "__main__":
    pid, lignes, arret, decalages = int(sys.argv[1]), queue.Queue(), threading.Event(), []

    def ecouter():
        for ligne in sys.stdin:
            if ligne.startswith("decale"):
                _, depuis, secondes = ligne.split()
                decalages.append((int(depuis), float(secondes)))
            elif ligne.strip() == "stop":
                break
            else:
                lignes.put(json.loads(ligne))
        arret.set()
        lignes.put(None)

    threading.Thread(target=ecouter, daemon=True).start()
    print("pret", temps_reel(), flush=True)
    programme = lignes.get()
    if programme:
        retards, erreur = jouer(pid, programme["zero"], programme["evenements"], arret, decalages)
        print(json.dumps({"retards": retards, "erreur": erreur}), flush=True)
