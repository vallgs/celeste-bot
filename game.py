import json
import urllib.request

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

print(position())