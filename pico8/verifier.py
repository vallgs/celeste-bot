"""verifier.py <salle> [images d'attente] : joue la salle dans le vrai mini-jeu (sur une copie de Celeste) et note tout."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("COPIES", "1")
from bot import Equipe, VITESSE_NORMALE

ICI = os.path.dirname(os.path.abspath(__file__))
TOUCHES = [(1, "L"), (2, "R"), (4, "U"), (8, "D"), (16, "J"), (32, "X")]


def trajet(salle):
    """(images avant que le joueur apparaisse, [(images, touches)]) ; ici 30 images par seconde."""
    attente, *suite = open(os.path.join(ICI, "trajets", f"{salle}.txt")).read().split()
    return int(attente), [tuple(int(v) for v in m.split(":")) for m in suite]


def noms(touches):
    return [nom for bit, nom in TOUCHES if touches & bit]


def essayer(salle, avant, mouvements, apres=20):
    """mouvements : [(images a 60 par seconde, [touches])]. Renvoie ce que le mini-jeu a note a chaque image."""
    jeu = Equipe().libres.get()
    notes = jeu.nom + "_mini.txt"
    if os.path.exists(notes):
        os.remove(notes)
    lignes = ["EvalLua if oublier then oublier() end", "console load 1", "1", VITESSE_NORMALE, "60",
              f"EvalLua dofile([[{os.path.join(ICI, 'mini.lua')}]])", f"EvalLua mini_tout={'true' if os.environ.get('MINI_TOUT') else 'false'}", f"EvalLua mini_ouvrir({salle % 8},{salle // 8})"]
    total = 61
    for images, touches in [(avant, []), *mouvements, (apres, [])]:
        for _ in range(images):
            lignes += [",".join(["1", *touches]), "EvalLua mini_noter()"]
        total += images
    lignes += [f"EvalLua mini_ecrire([[{notes}]])", "ExportGameInfo " + jeu.mesures, "1"]
    try:
        jeu.jouer_lignes(lignes, total + 1, secondes=20)
    except Exception as erreur:
        print("erreur :", erreur)
    return open(notes).read().splitlines() if os.path.exists(notes) else []


if __name__ == "__main__":
    n = int(sys.argv[1])
    avant = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    attente, suite = trajet(n)
    r = essayer(n, avant, [(2 * attente, [])] + [(2 * i, noms(t)) for i, t in suite])
    for i, l in enumerate(r):
        if len(sys.argv) > 3 or i < 12 or i % 10 == 0 or i > len(r) - 25:
            print(i, l)
