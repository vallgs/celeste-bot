import json
import urllib.request
import time
import os

ADRESSE = "http://localhost:32270"

def etat():
    reponse = urllib.request.urlopen(ADRESSE + "/tas/game_state").read()
    return json.loads(reponse)

def position():
    infos = etat()
    gamer = infos["Player"]
    pos = gamer["Position"]
    x = pos["X"]
    y = pos["Y"]
    return x, y

def jouer(fichier, adresse=ADRESSE):
    chemin = os.path.abspath(fichier)
    urllib.request.urlopen(adresse + "/tas/playtas?filePath=" + chemin).read()

if __name__ == "__main__":
    jouer("salle1.tas")
    time.sleep(6)
    print(position())
