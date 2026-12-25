"""enchainer.py : joue toutes les salles a la suite dans le vrai mini-jeu (sur une copie de Celeste), depuis l'ecran-titre.

Le nombre d'images avant que Madeline apparaisse change un peu quand on arrive de la salle precedente : on le lit dans
les notes, puis on ajoute la salle suivante. Le resultat va dans ../solutions/pico8.json (60 images par seconde)."""
import json
import os
import sys

from verifier import ICI, essayer, noms, trajet

SOLUTION = os.path.join(ICI, "..", "solutions", "pico8.json")


def salle_et_joueur(ligne):
    mots = ligne.split()
    return int(mots[mots.index("salle") + 1]) if "salle" in mots else None, "player" in mots


def ou_en_est(notes):
    """(derniere salle atteinte, premiere image de cette salle ou Madeline peut bouger ou None)."""
    vues = [salle_et_joueur(ligne) for ligne in notes]
    fin = vues[-1][0]
    debut = max(i for i, v in enumerate(vues) if i == 0 or vues[i - 1][0] != fin and v[0] == fin)
    return fin, next((i for i in range(debut, len(vues)) if vues[i] == (fin, True)), None)


if __name__ == "__main__":
    # l'ecran-titre : attendre, puis sauter pour commencer
    mouvements = json.load(open(SOLUTION))["mouvements"] if os.path.exists(SOLUTION) and "neuf" not in sys.argv else [[600, []], [10, ["J"]]]
    while True:
        notes = essayer(0, 0, [(n, t) for n, t in mouvements], apres=260)
        salle, debut = ou_en_est(notes)
        print("salle", salle, "| Madeline bouge a l'image", debut, "sur", len(notes), flush=True)
        if debut is None or salle > 30:
            print("\n".join(notes[::20][-12:]))
            break
        total = sum(n for n, _ in mouvements)
        attendu = getattr(sys.modules[__name__], "derniere", None)
        if attendu == salle:
            print("la salle", salle, "n'est pas passee")
            break
        derniere = salle
        # le mini-jeu avance une image sur deux ; "debut" est la premiere note ou elle existe : elle bouge juste apres
        attente = debut - total + 2         # (dans ma copie, la premiere image de Madeline est toujours une image d'attente)
        if attente < 0:
            print("trop tard", attente)
            break
        mouvements += [[attente, []]] + [[2 * i, noms(t)] for i, t in trajet(salle)[1]]
        if salle == 30:
            mouvements += [[600, []]]
            json.dump({"mouvements": mouvements, "images": sum(n for n, _ in mouvements)}, open(SOLUTION, "w"))
            print("tout est la :", sum(n for n, _ in mouvements), "images")
            break
        json.dump({"mouvements": mouvements, "images": sum(n for n, _ in mouvements)}, open(SOLUTION, "w"))
