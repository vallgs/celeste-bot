"""Le bot : il cherche tout seul les mouvements pour finir un chapitre.

Usage : python3 bot.py            (chapitre 1)
        python3 bot.py 1 3        (chapitre 1, trois salles de plus)

Le bot reprend toujours la ou il s'etait arrete (dossier solutions/).
"""
import hashlib
import heapq
import inspect
import itertools
import json
import math
import os
import pickle
import queue
import random
import re
import shutil
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import cartes
import copies
from game import jouer
from tas import ligne

DOSSIER = os.path.dirname(os.path.abspath(__file__))
SOLUTIONS = os.path.join(DOSSIER, "solutions")
PHOTO = os.path.join(DOSSIER, "photo.lua")
with open(PHOTO) as fichier:
    # la liste des objets mobiles est dans photo.lua : une seule liste pour les deux programmes
    MOBILES = {nom[0].lower() + nom[1:] for nom in fichier.read().split("[[")[1].split("]]")[0].split()}
MOBILES |= {"crumbleBlock"} | {"triggerSpikes" + sens for sens in ("Up", "Down", "Left", "Right")}
# Les noms, dans les cartes, d'Oshiro en colere, du bouton et des interrupteurs a dash.
MOBILES |= {"friendlyGhost", "colorSwitch", "dashSwitchH", "dashSwitchV"}
# Les plumes dorees (deux secondes de vol libre) et les boules qui repoussent Madeline.
PLUMES = {"infiniteStar", "flyFeather"}
MOBILES |= PLUMES | {"bigSpinner", "finalBossFallingBlock"}

BAZARS = ["clutterDoor:Red", "clutterDoor:Yellow", "clutterDoor:Green"]

# Un coeur ne s'attrape que d'un elan ; ensuite on lit le poeme et on le ferme.
LIRE_LE_POEME = [(420, []), (4, ["J"]), (120, [])]
# Une cassette : lire son message, le fermer, et une bulle ramene Madeline au debut de la salle.
BULLE = {"puis": [(300, []), (4, ["J"])], "fin": "StCassetteFly"}
PRENDRE_A_DROITE = [(14, ["R", "X"]), *LIRE_LE_POEME]
# Haut, gauche, bas-droite, haut-droite, gauche, haut-gauche : le coeur du chapitre 1 apparait.
CODE_DU_COEUR = [(70, []), (14, ["U", "X"]), (50, []), (14, ["L", "X"]), (45, []), (14, ["D", "R", "X"]), (45, []),
                 (14, ["U", "R", "X"]), (60, []), (14, ["L", "X"]), (45, []), (25, ["R"]), (15, []), (14, ["U", "L", "X"]),
                 (395, []), (9, ["J"]), *PRENDRE_A_DROITE]

# Pour chaque chapitre : la carte, la duree de l'intro, et les etapes a atteindre dans l'ordre.
# Une etape finit dans une salle, soit sur la zone d'une scene ("evenement"), soit dans un
# rectangle ("zone") suivi de quelques mouvements ("puis"), ou bien par un verbe :
#   "cle" ramasser la cle de la salle, "verrou" ouvrir sa porte, "parler" au personnage,
#   "scene" avec "vol" : monter dans une bulle rouge qui l'emporte jusque dans une autre salle,
#   "bouton" l'ecraser d'un dash vers le bas, "scene" declencher la scene en allant "vers" un point,
#   "fraise" la toucher (numero : laquelle), puis se poser sur un vrai sol : c'est la qu'elle est gagnee.
# closes : les salles dont une porte ne s'ouvre que de l'autre cote, il faut faire le tour.
# reves : les blocs de reve sont actifs. direct : charger une salle seule donne la meme situation.
# Devant la statue du chapitre 6. Quatre torches attendent chacune six elans : le code du chapitre 1, puis le meme
# en miroir, puis tete en bas, puis les deux. On casse le mur de gauche pour avoir la place, et on revient au coeur.
TORCHES = ("U L RD RU L UL", "U R LD LU R UR", "D L RU RD L DL", "D R LU LD R DR")
CODES_DE_LA_STATUE = [(60, []), (14, ["L", "X"]), (50, []), (30, ["L"]), (10, ["L", "J"]), (20, ["L"]), (30, [])]
for elan in " ".join(TORCHES).split():
    CODES_DE_LA_STATUE += [(14, [*elan, "X"]), (60 if "U" in elan else 40 if elan == "D" else 45, [])]
CODES_DE_LA_STATUE += [(60, []), (45, ["R"]), (6, ["R", "J"]), (26, ["R"]), (12, ["R", "J"]), (4, ["R"]), (50, []), (6, ["J"]),
                       (14, ["U", "X"]), *LIRE_LE_POEME]
CHAPITRES = {
    1: {"carte": "1-ForsakenCity", "intro": 89, "etapes": [
        {"salle": "end", "evenement": "end_city", "direct": True}]},
    2: {"carte": "2-OldSite", "intro": 189, "etapes": [
        # passer devant le miroir : il se brise et reveille les blocs de reve
        {"salle": "d3", "zone": (1792, 600, 1808, 632), "puis": [(20, ["R"])], "direct": True},
        {"salle": "13", "evenement": "end_oldsite_dream", "reves": True},
        {"salle": "end_6", "evenement": "end_oldsite_awake", "direct": True}]},
    3: {"carte": "3-CelestialResort", "intro": 62, "etapes": [
        {"cle": "s3"}, {"verrou": "s3"},
        {"parler": "0x-a", "ouvre": ["0x-a/oshirodoor"]},       # la cloche du hall
        {"cle": "02-b"}, {"verrou": "02-a"},
        {"cle": "07-b"}, {"verrou": "07-a"},
        # Les trois bazars : a chaque bouton les portes se referment, il faut reparler a Oshiro.
        {"parler": "09-b", "ouvre": BAZARS}, {"bouton": "10-d"},
        {"parler": "09-b", "place": 1, "ouvre": BAZARS}, {"bouton": "10-x"},
        {"parler": "09-b", "place": 2, "ouvre": BAZARS}, {"bouton": "12-x"},
        {"cle": "09-b"}, {"verrou": "09-b"},
        {"scene": "04-d", "vers": (104, 144)},          # la crise d'Oshiro : sa poussiere ferme la salle
        {"cle": "02-c"}, {"verrou": "04-c"},            # on la contourne par en dessous
        {"scene": "00-d", "vers": (256, 112)},          # le miroir de la suite
        {"scene": "roof07", "vers": (48, 80)}]},        # la fin de la poursuite
    # tactiles : les salles ou il faut vraiment toucher les interrupteurs (le raccourci est trop etroit)
    # stricte : celles ou la boussole doit compter les chutes au plus juste
    # monture : celles qu'on traverse sur un bloc volant, sans jamais le perdre
    4: {"carte": "4-GoldenRidge", "intro": 80, "tactiles": ["c-09"], "stricte": ["c-09"], "monture": ["c-09"], "etapes": [
        {"scene": "d-10", "vers": (170, 800)}]},        # la montee dans le telepherique
    # par_salles : a chaque nouvelle salle, on la recommence par le menu pause. Le trajet de chaque salle
    # ne depend alors plus des precedentes : en vrai, un rate se rejoue en quelques secondes.
    # interdits : des portes qui ont l'air proches sur la carte, mais qu'on n'atteint pas en vrai par ce cote.
    5: {"carte": "5-MirrorTemple", "intro": 120, "par_salles": True,
        "interdits": [("d-00", "d-05"), ("d-00", "d-07")], "etapes": [
        {"cle": "a-08", "closes": ["a-08"]}, {"verrou": "a-13"},
        {"cle": "b-04"}, {"verrou": "b-06"},
        # le grand miroir du temple : il s'ouvre quand ses deux interrupteurs sont enfonces
        # derriere, on joue le monstre lui-meme jusqu'a Madeline : il sort de sa statue au bout de 525 images
        {"scene": "b-16", "vers": (160, 88), "boutons": [0, 1], "ensuite": (540, "monstre.json")},
        # Theo, prisonnier d'un cristal. Les cles de cette partie du temple ne servent qu'a une fraise.
        # (dans d-01, l'interrupteur est derriere la porte qu'il ouvre)
        {"salle": "e-00", "evenement": "ch5_found_theo", "closes": ["d-01"]},
        # on le porte jusqu'au grand oeil, et on le lui jette dessus
        {"scene": "e-11", "vers": (1080, 90)}]},
    # Le feu de camp avec Theo, puis un reve : une longue montee, de plume en plume.
    6: {"carte": "6-Reflection", "intro": 200, "par_salles": True,
        "ajouts": {"start": [{"nom": "infiniteStar", "x": 88, "y": 256}]}, "etapes": [
        {"scene": "start", "vers": (160, 2660)}, {"scene": "start", "vers": (160, 150)},
        {"salle": "boss-00", "evenement": "ch6_boss_intro"},
        # le combat contre l'autre Madeline, puis on la console
        {"scene": "boss-20", "vers": (600, 140)},
        # reconciliees, l'autre Madeline la lance tout en haut : on se laisse porter, la scene de fin est a l'arrivee
        {"scene": "after-01", "vers": (160, 1264), "puis": [(700, [])]}]},
    # Le sommet : une zone par ancien chapitre. L'autre Madeline la lance de l'une a la suivante.
    # (portee : on se laisse emmener jusque dans la zone suivante)
    7: {"carte": "7-Summit", "intro": 340, "par_salles": True, "dashs": 2,
        # (un passage secret plein de piquants, juste au-dessus du couloir a la bulle rouge)
        # (et la sortie de ce passage : un bloc friable d'une case, qui ne cede que par le dessus)
        "interdits": (("f-00", "f-02", 1), ("f-02", "f-02b")), "etapes": [
        {"scene": "a-06", "vers": (160, 408), "portee": True},
        {"scene": "b-09", "vers": (160, 664), "portee": True},
        {"scene": "c-09", "vers": (160, 616), "portee": True, "reves": True},
        {"scene": "d-11", "vers": (160, 648), "portee": True},
        {"scene": "e-13", "vers": (160, 624), "portee": True},
        {"cle": "f-07"}, {"verrou": "f-05"},
        {"scene": "f-11", "vers": (160, 528), "portee": True},
        # Les dernieres salles sont immenses, mais chaque petit drapeau y est un point de retour.
        {"drapeau": "g-00", "numero": 29},
        {"scene": "g-00", "vers": (280, 648), "portee": True},
        *({"drapeau": "g-00b", "numero": n} for n in range(27, 19, -1)),
        {"scene": "g-00b", "vers": (320, 664), "portee": True},
        *({"drapeau": "g-01", "numero": n} for n in range(18, 6, -1)),
        {"scene": "g-01", "vers": (1312, 360), "portee": True},
        *({"drapeau": "g-03", "numero": n} for n in range(4, 0, -1)),
        {"salle": "g-03", "evenement": "ch7_summit"}]},
    # Les six cristaux qui ouvrent la salle du coeur, un trajet par point de passage. En chemin, les fraises de la section.
    "7-1": {"succes": "HEART7", "carte": "7-Summit", "chapitre": 7, "intro": 340, "par_salles": True, "dashs": 2, "etapes": [
        *({"fraise": s, "numero": n} for s, n in (("a-02b", 61), ("a-04b", 85), ("a-04b", 136), ("a-05", 54))), {"cristal": "a-06"}]},
    "7-2": {"succes": "HEART7", "carte": "7-Summit", "chapitre": 7, "depart": (3056, -1784), "intro": 60, "par_salles": True, "dashs": 2, "etapes": [
        *({"fraise": s, "numero": n} for s, n in (("b-02", 101), ("b-02b", 102), ("b-02e", 112))), {"cristal": "b-02d"},
        *({"fraise": s, "numero": n} for s, n in (("b-08", 129), ("b-09", 167)))]},
    "7-2b": {"succes": "HEART7", "carte": "7-Summit", "chapitre": 7, "depart": (3560, -2408), "intro": 60, "par_salles": True, "dashs": 2,
             "etapes": [{"cristal": "b-02d"}]},
    "7-3": {"succes": "HEART7", "carte": "7-Summit", "chapitre": 7, "depart": (5912, -4328), "intro": 60, "par_salles": True, "dashs": 2, "etapes": [
        {"fraise": "c-03b", "numero": 228, "reves": True}, {"fraise": "c-05", "numero": 248, "reves": True},
        {"fraise": "c-06b", "numero": 281, "reves": True}, {"cristal": "c-06c", "reves": True},
        *({"fraise": s, "numero": n, "reves": True} for s, n in (("c-07b", 291), ("c-08", 331), ("c-09", 354)))]},
    "7-4": {"succes": "HEART7", "carte": "7-Summit", "chapitre": 7, "depart": (9976, -7176), "intro": 60, "par_salles": True, "dashs": 2, "etapes": [
        *({"fraise": s, "numero": n} for s, n in (("d-00", 43), ("d-01c", 226), ("d-01d", 282), ("d-03", 383), ("d-04", 388))), {"cristal": "d-05b"},
        *({"fraise": s, "numero": n} for s, n in (("d-07", 484), ("d-08", 527)))]},
    "7-5": {"succes": "HEART7", "carte": "7-Summit", "chapitre": 7, "depart": (14672, -8424), "intro": 60, "par_salles": True, "dashs": 2, "etapes": [
        {"cristal": "e-01c"}, *({"fraise": s, "numero": n} for s, n in (
            ("e-02", 7), ("e-05", 237), ("e-07", 473), ("e-10", 515), ("e-11", 425), ("e-13", 829)))]},
    "7-6": {"succes": "HEART7", "carte": "7-Summit", "chapitre": 7, "depart": (20072, -11456), "intro": 60, "par_salles": True, "dashs": 2, "etapes": [
        *({"fraise": s, "numero": n} for s, n in (("f-00", 590), ("f-01", 639))), {"cristal": "f-02b"}]},
    # Le Core : sa cassette, puis son coeur, tout au bout. (deux elans, que le sol ne rend pas)
    "9-coeur": {"succes": "HEART8", "carte": "9-Core", "chapitre": 9, "intro": 200, "par_salles": True, "dashs": 2, "route": 3,
                "etapes": [{"coeur": "space"}]},
    "9-coeur2": {"succes": "HEART8", "carte": "9-Core", "chapitre": 9, "depart": (1512, -136), "intro": 60, "par_salles": True, "dashs": 2, "route": 3,
                 "etapes": [{"coeur": "space"}]},
    # Des trajets a part, pour ramasser quelque chose : "depart" est un point de passage du chapitre.
    # fin : ce que fait Madeline juste apres (la cassette l'emporte dans une bulle, une fois le message lu)
    # chemin : la porte a prendre dans chaque salle (salle suivante, une case de la porte)
    "1-cassette": {"succes": "CASS", "carte": "1-ForsakenCity", "chapitre": 1, "depart": (3608, -2040), "intro": 60, "par_salles": True,
        "etapes": [{"chemin": {"9b": ("10", (3, 0)), "10": ("11", (6, 0)), "11": ("11z", (0, 23))}, "salle": "11z", "zone": (3256, -2608, 3280, -2592), "puis": [(300, []), (4, ["J"])],
                    "fin": "StCassetteFly"}]},
    "2-cassette": {"succes": "CASS", "carte": "2-OldSite", "chapitre": 2, "intro": 189, "par_salles": True, "etapes": [
        {"salle": "d3", "zone": (1792, 600, 1808, 632), "puis": [(20, ["R"])]}, {"cassette": "d9", "reves": True, **BULLE}]},
    "3-cassette": {"succes": "CASS", "carte": "3-CelestialResort", "chapitre": 3, "depart": (4816, -368), "intro": 60, "par_salles": True,
                   "etapes": [{"cassette": "01-c", **BULLE}]},
    "4-cassette": {"succes": "CASS", "carte": "4-GoldenRidge", "chapitre": 4, "intro": 60, "par_salles": True,
                   "interdits": [("a-08", "a-07")], "etapes": [{"cassette": "a-11", **BULLE}]},
    "5-cassette": {"succes": "CASS", "carte": "5-MirrorTemple", "chapitre": 5, "depart": (2288, 32), "intro": 60, "par_salles": True,
                   "etapes": [{"cassette": "b-22", **BULLE}]},
    "6-cassette": {"succes": "CASS", "carte": "6-Reflection", "chapitre": 6, "depart": (-1080, -2632), "intro": 60, "par_salles": True,
                   "etapes": [{"cassette": "04e", **BULLE}]},
    "7-cassette": {"succes": "CASS", "carte": "7-Summit", "chapitre": 7, "depart": (9976, -7176), "intro": 60, "par_salles": True, "dashs": 2,
                   "etapes": [{"cassette": "d-03b", **BULLE}]},
    # le coeur du chapitre 1 : devant le grand ordinateur, six elans dans le bon ordre le font apparaitre
    "1-coeur": {"succes": "HEART1", "carte": "1-ForsakenCity", "chapitre": 1, "depart": (1312, -1040), "intro": 60, "par_salles": True,
        "etapes": [{"chemin": {"6b": ("s0", (0, 6)), "s0": ("s1", (0, 2))}, "salle": "s1", "zone": (1136, -1504, 1184, -1496), "puis": CODE_DU_COEUR, "fin": "StNormal"}]},
    # (des piles de linge rouge bouchent la salle du coeur : il faut d'abord vider le bazar rouge)
    "3-coeur": {"succes": "HEART3", "carte": "3-CelestialResort", "chapitre": 3, "depart": (4360, 0), "intro": 60, "par_salles": True,
                "etapes": [{"parler": "09-b", "ouvre": BAZARS},
                           {"bouton": "12-x"}, {"coeur": "11-c"}]},
    # la borne du mini-jeu cache, sur le meme chemin (la partie elle-meme : voir pico8/)
    "3-pico": {"succes": "PICO8", "carte": "3-CelestialResort", "chapitre": 3, "depart": (4360, 0), "intro": 60, "par_salles": True,
               "etapes": [{"parler": "09-b", "ouvre": BAZARS},
                          {"chemin": {"09-b": ("11-a", (79, 34))}, "salle": "11-a", "zone": (5872, -8, 5888, 0), "fin": "StNormal"}]},
    "4-coeur": {"succes": "HEART4", "carte": "4-GoldenRidge", "chapitre": 4, "depart": (4416, -1016), "intro": 60, "par_salles": True,
                "etapes": [{"coeur": "b-sec"}]},
    # (la cle qui ouvre d'habitude la suite du temple ouvre aussi la salle du coeur)
    "5-coeur": {"succes": "HEART5", "carte": "5-MirrorTemple", "chapitre": 5, "depart": (2288, 32), "intro": 60, "par_salles": True,
                "etapes": [{"cle": "b-04"}, {"verrou": "b-14"}, {"coeur": "b-15"}]},
    # trente fraises pour un succes : toutes celles des deux premiers chapitres, sauf les fraises ailees
    # et celle de d1 (67) : elle n'apparait qu'apres trois pepins ramasses sans toucher le sol
    "1-fraises": {"succes": "STRB1", "carte": "1-ForsakenCity", "chapitre": 1, "intro": 89, "par_salles": True, "etapes": [
        {"fraise": salle, "numero": numero} for salle, numero in (
            ("2", 11), ("3", 9), ("5", 21), ("5a", 2), ("5z", 10), ("6", 12), ("7zb", 2), ("7z", 3), ("8zb", 1), ("9z", 3), ("7a", 12),
            ("8b", 1), ("9", 14), ("9b", 9), ("10zb", 1), ("11", 9), ("12z", 8))]},
    "2-fraises": {"succes": "STRB1", "carte": "2-OldSite", "chapitre": 2, "intro": 189, "par_salles": True, "etapes": [
        {"salle": "d3", "zone": (1792, 600, 1808, 632), "puis": [(20, ["R"])]},
        *({"fraise": salle, "numero": numero, "reves": True} for salle, numero in (
            ("d3", 10), ("d2", 9), ("d2", 31), ("d6", 2), ("d0", 6), ("d4", 6), ("d5", 12), ("1", 1),
            ("4", 4), ("5", 15), ("8", 18)))]},
    # la suite, depuis le point de passage "Intervention" (un trajet court se verifie bien plus vite)
    "2-fraises2": {"succes": "STRB2", "carte": "2-OldSite", "chapitre": 2, "depart": (400, -352), "intro": 60, "par_salles": True, "etapes": [
        {"fraise": salle, "numero": numero, "reves": True} for salle, numero in (
            ("9b", 5), ("9", 22), ("10", 27), ("12c", 7), ("12d", 44))]},
    # quatre-vingts fraises : le chapitre 4, un trajet par point de passage
    "4-fraises": {"succes": "STRB2", "carte": "4-GoldenRidge", "chapitre": 4, "intro": 60, "par_salles": True, "etapes": [
        {"fraise": salle, "numero": numero} for salle, numero in (
            ("a-01x", 11), ("a-02", 8), ("a-03", 33), ("a-04", 11), ("a-06", 6), ("a-07", 16))]},     # (reste a-09, la 12)
    "4-fraises2": {"succes": "STRB2", "carte": "4-GoldenRidge", "chapitre": 4, "depart": (4416, -1016), "intro": 60, "par_salles": True, "monture": ["b-01"], "etapes": [
        {"fraise": salle, "numero": numero} for salle, numero in (
            ("b-01", 6), ("b-01", 13), ("b-02", 20), ("b-03", 5), ("b-07", 15), ("b-04", 1), ("b-02", 58), ("b-08", 11))]},
    "4-fraises3": {"succes": "STRB2", "carte": "4-GoldenRidge", "chapitre": 4, "depart": (5576, -2144), "intro": 60, "par_salles": True, "etapes": [
        {"fraise": salle, "numero": numero} for salle, numero in (
            ("c-00", 17), ("c-05", 21), ("c-06", 35), ("c-06b", 43), ("c-08", 28), ("c-10", 55))]},
    "4-fraises4": {"succes": "STRB2", "carte": "4-GoldenRidge", "chapitre": 4, "depart": (9360, -4360), "intro": 60, "par_salles": True, "etapes": [
        {"fraise": salle, "numero": numero} for salle, numero in (
            ("d-00b", 11), ("d-01", 7), ("d-04", 88), ("d-07", 70), ("d-09", 18))]},
    # le chapitre 5, du depart au premier point de passage, puis apres
    "5-fraises": {"succes": "STRB2", "carte": "5-MirrorTemple", "chapitre": 5, "intro": 120, "par_salles": True, "etapes": [
        {"fraise": salle, "numero": numero} for salle, numero in (
            ("a-00x", 7), ("a-01", 256), ("a-02", 23), ("a-03", 4), ("a-04", 2), ("a-05", 22), ("a-06", 2), ("a-07", 6),
            ("a-01", 164), ("a-14", 12), ("a-15", 182), ("a-11", 2))]},
    "5-fraises2": {"succes": "STRB2", "carte": "5-MirrorTemple", "chapitre": 5, "depart": (2288, 32), "intro": 60, "par_salles": True, "etapes": [
        {"fraise": salle, "numero": numero} for salle, numero in (
            ("b-18", 2), ("b-01c", 85), ("b-20", 72), ("b-20", 183), ("b-03", 24), ("b-05", 23), ("b-10", 4), ("b-12", 3), ("b-17", 14))]},
    # le coeur du chapitre 6 : devant la statue, quatre codes de six elans allument quatre torches
    "6-coeur": {"succes": "HEART6", "carte": "6-Reflection", "chapitre": 6, "depart": (-1080, -2632), "intro": 60, "par_salles": True,
                "etapes": [{"salle": "04c", "zone": (-1920, -3448, -1888, -3440), "puis": CODES_DE_LA_STATUE, "fin": "StNormal"}]},
    # le coeur du chapitre 2, deux ecrans au-dessus du tout debut. Changer d'ecran recharge l'elan : on monte en zigzag
    # entre les deux premieres salles, puis on grimpe le mur. (partition ecrite a la main, elle est dans solutions/)
    "2-coeur": {"succes": "HEART2", "carte": "2-OldSite", "chapitre": 2, "intro": 189, "par_salles": True, "etapes": [{"coeur": "s2"}]},
}
# Le verbe de l'etape -> l'objet de la carte qu'elle vise.
CIBLES = {"cle": "key", "verrou": "lockBlock", "parler": "npc", "bouton": "colorSwitch", "drapeau": "summitcheckpoint",
          "coeur": "blackGem", "fraise": "strawberry", "cassette": "cassette", "cristal": "summitgem"}
# Menu pause, "passer la scene", valider.
PASSER = [(4, ["S"]), (20, []), (4, ["D"]), (10, []), (4, ["O"])]
# Les memes touches, hors d'une scene : la deuxieme ligne du menu est alors "recommencer la salle".
RENAITRE = PASSER

# Ce que le bot a le droit de tenter a chaque etape.
# "J" = saut, "X" = dash, "G" = s'accrocher.
ACTIONS = [
    [(10, ["R"])],
    [(10, ["L"])],
    [(10, [])],
    [(12, ["R", "J"])],
    [(12, ["L", "J"])],
    [(12, ["J"])],
    [(3, ["R", "J"]), (7, ["R"])],
    [(3, ["L", "J"]), (7, ["L"])],
    [(15, ["R", "X"])],
    [(15, ["L", "X"])],
    [(15, ["U", "X"])],
    [(15, ["R", "U", "X"])],
    [(15, ["L", "U", "X"])],
    [(15, ["R", "U", "G"])],
    [(15, ["L", "U", "G"])],
    [(12, ["U", "G", "J"])],
    [(10, ["G"])],
]
# En l'air contre un mur : sauter sans direction puis y revenir. On grimpe ainsi sans se fatiguer.
SAUTS_NEUTRES = [[(1, ["J"]), (23, ["R", "J"])], [(1, ["J"]), (23, ["L", "J"])]]
# Au sol : un dash coupe par un saut garde sa vitesse et part tres loin (encore plus loin et plus bas
# si on dashe vers le bas). Le saut dure peu (sous un plafond) ou longtemps.
SAUTS_GLISSES = [[(8, [cote, *bas, "X"]), (n, [cote, "J"])] for cote in "RL" for bas in ([], ["D"]) for n in (3, 12)]
# Dans un creux : elle dashe contre le mur, puis saute de l'autre cote. Elle part aussi vite qu'avec un saut glisse,
# et comme elle est restee au sol assez longtemps, son dash est deja recharge pour la suite du vol.
SAUTS_RETOURNES = [[(11, [mur, "X"]), (30, [cote, "J"])] for mur, cote in ("RL", "LR")]
# En plus, quand les blocs de reve sont actifs : on peut plonger dedans.
PLONGER = [[(15, ["D", "X"])], [(15, ["R", "D", "X"])], [(15, ["L", "D", "X"])]]
# Un bloc volant se dirige : haut ou bas quand elle est dessus, gauche ou droite quand elle s'y accroche.
# (le trajet est long : on tient aussi une direction pendant une demi-seconde)
CONDUIRE = {"StNormal": [[(n, t)] for n, t in ((10, ["U"]), (10, ["D"]), (30, ["U"]), (30, ["D"]), (30, []))],
            "StClimb": [[(n, t)] for n, t in ((10, ["L", "G"]), (10, ["R", "G"]), (30, ["L", "G"]), (30, ["R", "G"]), (30, ["G"]))]}


def bloc_proche(im):
    """La place du bloc volant juste a cote d'elle, ou None (les objets sont notes en cases de 16)."""
    return next(((x, y) for nom, x, y in im["objets"] if nom == "MoveBlock"
                 and -24 <= im["x"] - x * 16 <= 64 and -24 <= im["y"] - y * 16 <= 64), None)


def pres_de_la_monture(im):
    """Le bloc volant est-il assez pres pour y remonter ?"""
    return any(-80 <= im["x"] - x * 16 <= 112 and -130 <= im["y"] - y * 16 <= 70
               for nom, x, y in im["objets"] if nom == "MoveBlock")


def sur_la_monture(im):
    """La place du bloc volant sur lequel elle est debout, ou None."""
    return next(((x * 16, y * 16) for nom, x, y in im["objets"] if nom == "MoveBlock"
                 and -14 <= im["x"] - x * 16 <= 46 and abs(im["y"] - y * 16) <= 9), None)


# Avec le cristal de Theo dans les bras il faut garder G : le lacher, c'est le lancer devant soi
# (ou le poser, en tenant bas). Elle ne peut alors ni dasher ni grimper.
AVEC_THEO = [[(n, [*t, "G"])] for n, t in ((10, ["R"]), (10, ["L"]), (10, []), (30, ["R"]), (30, ["L"]), (12, ["R", "J"]), (12, ["L", "J"]), (12, ["J"]))]
AVEC_THEO += [[(3, [cote, "J", "G"]), (7, [cote, "G"])] for cote in "RL"]
AVEC_THEO += [[(10, [cote])] for cote in "RL"] + [[(8, [cote, "J", "G"]), (8, [cote, "J"])] for cote in "RL"] + [[(10, ["D"])]]
# A cote de lui : l'attraper, sur place ou en chemin.
PRENDRE_THEO = [[(14, ["G"])], [(14, ["R", "G"])], [(14, ["L", "G"])], [(12, ["R", "J", "G"])], [(12, ["L", "J", "G"])]]
# Dans une bulle, le dash la fait partir tout de suite dans la direction tenue.
DANS_UNE_BULLE = [[(15, d + ["X"])] for d in (["U"], ["R", "U"], ["L", "U"], ["R"], ["L"], ["D"], ["R", "D"], ["L", "D"])]
# Une bulle rouge file jusqu'au premier mur : on la laisse aller, ou on en sort d'un dash ou d'un saut.
DANS_UNE_ROUGE = [[(5, [])], [(15, [])]] + [[(17, action[0][1])] for action in DANS_UNE_BULLE]
# Avec une plume, elle vole dans la direction tenue. Un dash, un saut contre un mur ou s'accrocher : le vol s'arrete.
HUIT = (["R"], ["L"], ["U"], ["D"], ["R", "U"], ["L", "U"], ["R", "D"], ["L", "D"])
EN_VOL = [[(10, d)] for d in HUIT]
SE_TRANSFORMER = [[(36, d)] for d in HUIT]      # (une demi-seconde immobile, puis elle part dans la direction tenue)
SORTIR_DU_VOL = [[(15, d + ["X"])] for d in (["R"], ["L"], ["U"], ["R", "U"], ["L", "U"])]
AU_BORD = [[(12, ["R", "J"])], [(12, ["L", "J"])], [(12, ["R", "G"])], [(12, ["L", "G"])]]
# Collee contre l'autre Madeline, elle ne commande plus rien : une demi-seconde plus tard elle est repoussee.
ATTIREE = [[(30, d)] for d in ([], ["R"], ["L"])]
# Dans un bloc de reve on file tout droit : on choisit seulement ce qu'on tient a la sortie.
DANS_UN_REVE = [[(10, [])], [(10, ["R"])], [(10, ["L"])], [(12, ["R", "J"])], [(12, ["L", "J"])]]
# Garder J enfonce ne refait pas un saut : la touche jumelle K permet de rappuyer.
JUMELLES = {"J": "K", "K": "J", "X": "C", "C": "X"}


# ---------- Jouer un essai et lire ce qui s'est passe ----------

# Pres d'un monstre qui charge, le jeu passe au ralenti. Si l'essai d'avant s'est arrete a ce moment-la,
# le ralenti resterait dans le chapitre qu'on recharge.
VITESSE_NORMALE = "EvalLua require('#Monocle.Engine').TimeRate=1"


class EssaiRate(Exception):
    """Le jeu n'a pas pu finir l'essai (copie plantee, par exemple)."""


def images_de(debut):
    """Le debut peut contenir quelques attentes, pour preparer la salle avant de jouer."""
    return sum(int(texte) for texte in debut.split("\n") if texte.isdigit())


class Jeu:
    """Une fenetre de Celeste a qui l'on fait jouer des essais."""

    def __init__(self, port):
        self.port = port
        self.adresse = f"http://localhost:{port}"
        self.nom = os.path.join(DOSSIER, "essais", str(port))
        self.mesures = self.nom + ".txt"
        self.numero = int(time.time() * 1000) % 1000000000  # jamais un nom deja pris, meme par un autre programme lance a la meme seconde
        # (sinon la copie peut rejouer l'ancien essai au lieu de relire le fichier)
        self.photo_de = None  # le point de depart garde en photo dans cette fenetre
        self.pesee = time.time() + random.random() * 60     # derniere mesure de sa memoire
        os.makedirs(os.path.dirname(self.nom), exist_ok=True)

    def infos(self):
        try:
            page = urllib.request.urlopen(self.adresse + "/tas/info", timeout=5).read().decode()
        except OSError:     # le jeu est trop occupe pour repondre : on redemandera
            return {}
        return dict(re.findall(r"(State|CurrentFrame|TotalFrames): ([^<]*)<", page))

    def surveiller_la_memoire(self):
        """Une copie grossit et ralentit a force d'essais (six fois plus lente au bout d'une heure) : on la redemarre."""
        if time.time() - self.pesee < 60:
            return
        self.pesee = time.time()
        poids, age = copies.memoire(self.port), copies.age(self.port)
        # (pas toutes en meme temps : chacune a son heure)
        if poids > 1700 or age > 900 + 60 * (self.port % 10):
            print(f"  la copie {self.port} prend {poids} Mo et a {age / 60:.0f} minutes : je la redemarre", flush=True)
            copies.relancer(self.port)
            self.photo_de = None

    def jouer_lignes(self, lignes, total, secondes=8, signal=None):
        """Ecrit le fichier, le fait jouer en accelere, attend la fin, lit les mesures.

        signal : le fichier que le jeu ecrit quand il a fini. On evite de lui demander sans arret ou il en est :
        repondre le ralentit, et finit parfois par le figer.
        """
        for _ in range(2):
            # Un nouveau fichier a chaque fois : le jeu est ainsi oblige de relire.
            self.numero += 1
            essai = f"{self.nom}_{self.numero}.tas"
            if os.path.exists(self.mesures):
                os.remove(self.mesures)
            with open(essai, "w") as fichier:
                fichier.write("\n".join(lignes + ["EndExportGameInfo", "***1000", "1", ""]))
            jouer(essai, self.adresse)
            vieux = f"{self.nom}_{self.numero - 2}.tas"
            if os.path.exists(vieux):
                os.remove(vieux)
            debut, limite = time.time(), time.time() + secondes + total / float(os.environ.get("LENT", "400"))
            relance = debut + 1
            while time.time() < limite:
                time.sleep(0.005 if signal else 0.025)
                if signal and time.time() < relance and not os.path.exists(signal):
                    continue
                relance = time.time() + 1
                infos = self.infos()
                if (infos.get("State") == "Paused" and infos["TotalFrames"] == str(total + 1)
                        and int(infos["CurrentFrame"]) >= total and os.path.exists(self.mesures)):
                    return lire_mesures(self.mesures)
                if infos.get("State") == "Disabled" and time.time() > debut + 5:
                    break       # la copie n'a meme pas commence : inutile d'attendre
        self.photo_de = None
        if self.port != 32270:
            # De quoi comprendre apres coup : l'etat du jeu, et une copie de l'essai qui l'a bloque.
            try:
                etat = dict(infos)
            except Exception as erreur:
                etat = erreur
            shutil.copy(essai, self.nom + "_bloque.tas")
            if os.path.exists(self.nom + "_programme.lua"):
                shutil.copy(self.nom + "_programme.lua", self.nom + "_bloque.lua")
            print(f"  la copie {self.port} ne repond plus ({etat}) : je la relance", flush=True)
            copies.relancer(self.port)
        raise EssaiRate(f"La fenetre {self.port} ne finit pas l'essai (attendu {total + 1})")

    def essayer(self, debut, avant, nouveaux):
        """Rejoue tout depuis le debut (sans tricher) et renvoie les images de `nouveaux`."""
        self.photo_de = None
        lignes = ["EvalLua if oublier then oublier() end", "Set Invincible false", debut, "1", VITESSE_NORMALE] + en_lignes(avant)
        lignes += [f"ExportGameInfo {self.mesures} TheoCrystal Strawberry {os.environ.get('SUIVRE', '')}".rstrip()] + en_lignes(nouveaux)
        return self.jouer_lignes(lignes, 1 + images_de(debut) + duree(avant) + duree(nouveaux))

    def explorer(self, debut, avant, salle, groupes, tout=False, murs=(), suivis=()):
        """Fait beaucoup d'essais d'un coup, en rembobinant Madeline entre chaque.

        groupes = [(chemin, [suite, suite, ...]), ...]. Renvoie pour chaque groupe la liste
        des images de chaque suite, ou None si l'essai n'a pas pu etre fait.
        """
        self.surveiller_la_memoire()
        depart = (debut, tout, tuple((n, tuple(t)) for n, t in avant))
        alerte = self.nom + ".erreur"
        temoin = self.nom + ".fait"
        for vieux in (alerte, temoin):
            if os.path.exists(vieux):
                os.remove(vieux)
        lignes, total = ["Set Invincible true"], 0
        if self.photo_de != depart:
            lignes = ["EvalLua if oublier then oublier() end", "Set Invincible false", debut, "1", VITESSE_NORMALE] + en_lignes(avant)
            lignes += [f"EvalLua dofile([[{PHOTO}]])", f"EvalLua alerte=[[{alerte}]]",
                       "Set Invincible true",
                       f"EvalLua photo(0,{str(tout).lower()})"]
            lignes += [f"EvalLua murer({x},{y},{w},{h})" for x, y, w, h in murs]
            total = 1 + images_de(debut) + duree(avant)
        self.photo_de = depart
        lignes.append(" ".join(["ExportGameInfo", self.mesures, *suivis]))
        # Le jeu suit un programme : a telle image, prendre ou remettre telle photo.
        plan, position, etapes, jeu = [], 0, [], []
        for chemin, suites in groupes:
            jeu += ["1"] + en_lignes(chemin)
            etapes.append((position + 1, "rembobine", 0))
            position += 1 + duree(chemin)
            morceaux = [(position - duree(chemin), position)]
            if chemin:
                etapes.append((position, "photo", 1))
            for suite in suites:
                jeu += ["1"] + en_lignes(suite)
                etapes.append((position + 1, "rembobine", 1 if chemin else 0))
                position += 1 + duree(suite)
                etapes.append((position, "fin", 0))
                morceaux.append((position - duree(suite), position))
            plan.append(morceaux)
        programme = self.nom + "_programme.lua"
        with open(programme, "w") as fichier:
            fichier.write("programmer({" + ",".join(f'{{{p},"{a}",{n}}}' for p, a, n in etapes)
                          + f"}}, {position}, {str(tout).lower()}, [[{temoin}]])")
        lignes += [f"EvalLua dofile([[{programme}]])"] + jeu
        images = self.jouer_lignes(lignes, total + position, 60, temoin)     # (certaines salles sont lourdes, et le Mac est charge)
        if os.path.exists(alerte):
            self.photo_de = None
            with open(alerte) as fichier:
                raise EssaiRate(f"photo ratee dans la fenetre {self.port} ({fichier.read()[:150]})")
        if not os.path.exists(temoin):
            self.photo_de = None
            raise EssaiRate(f"programme interrompu dans la fenetre {self.port}")
        with open(temoin) as fichier:       # les images ou le jeu voulait la tuer
            contenu = (fichier.read() + "\n\n\n").split("\n")
        _, tuee, sonne = [{int(n) for n in texte.split()} for texte in contenu[:3]]
        allumages = {int(n): frozenset(tuple(map(int, p.split(","))) for p in places.split(";") if p)
                     for n, places in (mot.split(":") for mot in contenu[3].split())}
        allumes = frozenset()
        for n, im in enumerate(images, 1):
            im["tue"] = n in tuee
            im["sonne"] = n in sonne        # un monstre a pris un coup sur la tete : c'est le moment de passer
            allumes = im["allumes"] = allumages.get(n, allumes)     # les interrupteurs tactiles deja touches
        # Si Madeline a change de salle, ou si une scene a commence, la suite du fichier ne vaut plus rien.
        fin = next((n for n, im in enumerate(images) if im["salle"] != salle or im["mode"] == "StDummy"), None)
        if fin is not None or len(images) != position:
            self.photo_de = None
        fin = len(images) if fin is None else fin
        return [[images[a:b] if a < b <= len(images) and a <= fin else None for a, b in morceaux]
                for morceaux in plan]


class Equipe:
    """Toutes les fenetres ouvertes : chacune prend le prochain essai a faire."""

    def __init__(self):
        # Les copies travaillent ; la vraie fenetre ne sert que s'il n'y en a aucune.
        # COPIES=1,2 : n'en prendre que certaines, pour chercher deux choses a la fois.
        voulues = [copies.PORT + int(n) for n in os.environ.get("COPIES", "").split(",") if n]
        self.jeux = [Jeu(port) for port in copies.actives() or [32270] if not voulues or port in voulues]
        self.libres = queue.Queue()
        for jeu in self.jeux:
            self.libres.put(jeu)
        self.bras = ThreadPoolExecutor(len(self.jeux))
        self.seule = None       # la derniere salle resolue, quand on sait la jouer sans tout le debut du chapitre

    def essayer(self, debut, avant, nouveaux):
        jeu = self.libres.get()
        try:
            return jeu.essayer(debut, avant, nouveaux)
        except EssaiRate:
            return jeu.essayer(debut, avant, nouveaux)
        finally:
            self.libres.put(jeu)

    def explorer(self, debut, avant, salle, paquets, tout=False, murs=(), suivis=()):
        """Un paquet de groupes par fenetre ; les resultats reviennent dans le meme ordre."""
        def travail(groupes):
            jeu = self.libres.get()
            try:
                for _ in range(2):
                    try:
                        return jeu.explorer(debut, avant, salle, groupes, tout, murs, suivis)
                    except EssaiRate as erreur:
                        print(f"  essai refait : {erreur}", flush=True)
                # deux fois de suite : ces situations posent probleme, on les abandonne
                return [[[]] + [[] for _ in suites] for _, suites in groupes]
            finally:
                self.libres.put(jeu)
        return self.bras.map(travail, paquets)


def fusionner(murs):
    """Colle les petits murs voisins, pour en poser le moins possible."""
    lignes = []
    for x, y, w, h in sorted({tuple(m) for m in murs}):
        for m in lignes:
            if m[0] == x and m[2] == w and m[1] + m[3] == y:
                m[3] += h
                break
            if m[1] == y and m[3] == h and m[0] + m[2] == x:
                m[2] += w
                break
        else:
            lignes.append([x, y, w, h])
    return lignes


def en_lignes(mouvements):
    return [ligne(image, touches) for image, touches in mouvements]


# Nom dans la carte -> nom dans le jeu, pour les objets dont la position change la situation.
SUIVIS = {"zipMover": "ZipMover", "fallingBlock": "FallingBlock", "moveBlock": "MoveBlock",
          "swapBlock": "SwapBlock", "crushBlock": "CrushBlock", "cloud": "Cloud",
          "movingPlatform": "MovingPlatform", "sinkingPlatform": "SinkingPlatform",
          "dashSwitchH": "DashSwitch", "dashSwitchV": "DashSwitch",
          "theoCrystal": "TheoCrystal", "templeBigEyeball": "TempleBigEyeballShockwave", "seeker": "Seeker", "seekerStatue": "Seeker",
          "finalBossMovingBlock": "FinalBossMovingBlock", "finalBoss": "FinalBoss", "switchGate": "SwitchGate", "bounceBlock": "BounceBlock", "floatySpaceBlock": "FloatySpaceBlock"}


# Suivis aussi, mais leur position ne fait pas une situation differente.
DECOR = ("FinalBoss", "Spikes", "DreamBlock", "DashSwitch", "TheoCrystal", "Seeker", "TempleBigEyeballShockwave", "Strawberry")


def kevin(texte):
    """Le sens dans lequel un gros bloc a visage est en train de charger, ou None."""
    # (s'ils sont plusieurs dans la salle : "Kevin: { [08a:544] 1.0, 0.0, [08a:563] 0.0, 0.0 }")
    sens = [(round(float(a)), round(float(b))) for a, b in re.findall(r"(-?\d+\.\d+), (-?\d+\.\d+)", texte.partition("Kevin:")[2])]
    return next((s for s in sens if s != (0, 0)), None)


def lire_mesures(chemin):
    """Transforme le fichier du mod en liste d'images (une image = 1/60 s)."""
    images = []
    with open(chemin) as fichier:
        for texte in fichier.read().splitlines()[1:]:
            cases = texte.split("\t")
            salle = re.search(r"\t\[([^\]\t]+)\]", texte)
            if len(cases) < 8 or not salle:
                continue
            x, y = map(float, cases[4].split(", "))
            vx, vy = map(float, cases[5].split(", "))
            suivis = re.findall(r"\tCeleste\.(\w+): (-?[\d.]+), (-?[\d.]+)", texte)
            bloque = re.search(r"NoControl\((\d+)\)", cases[7])
            plume = re.search(r"Vol: (-?[\d.]+) (\w+)", texte)
            dashs = re.search(r"Dashs: (\d)", texte)
            # combien de fois l'autre Madeline peut encore la lancer en l'air (la derniere est la bonne)
            elan = re.search(r"Elan: (\d+)/(\d+)", texte)
            elan = int(elan[2]) - int(elan[1]) if elan else None
            images.append({
                "x": x, "y": y, "vx": vx, "vy": vy,
                **({"brut": texte} if os.environ.get("INFO_PLUS") else {}),      # pour enqueter : la ligne telle que le jeu l'ecrit
                # (elle la tient un instant avant de la lancer : ce n'est pas une scene, sauf la derniere fois)
                "mode": "StElan" if cases[6] == "StDummy" and elan else cases[6],
                "temps": int(cases[3].split("(")[-1].rstrip(")") or 0),   # n'avance pas quand tout est fige
                "noyau": "Hot" if "Noyau: Hot" in texte else "Cold" if "Noyau: Cold" in texte else None,    # le Core : feu ou glace
                "dash": "CanDash" in cases[7], "dashs": int(dashs[1]) if dashs else int("CanDash" in cases[7]),
                "lancers": elan,
                "mort": "Dead" in cases[7],
                "bloque": int(bloque.group(1)) if bloque else 0,
                "sol": "Coyote(5)" in cases[7], "salle": salle.group(1),
                # les images de vol qui restent avec une plume
                "vol": round(60 * float(plume[1])) if plume and cases[6] == "StStarFly" else 0,
                "transforme": bool(plume) and plume[2] == "True",
                # vers ou charge Kevin, et ou il est
                "charge": kevin(texte), "kevins": [(float(a), float(b)) for nom, a, b in suivis if nom == "CrushBlock"],
                # ou sont les plateformes mobiles (en cases de 16 pixels)
                "objets": tuple((nom, round(float(a) / 16), round(float(b) / 16))
                                for nom, a, b in suivis if nom not in DECOR),
                "places": [(float(a), float(b)) for nom, a, b in suivis if nom not in DECOR],
                "reves": [(float(a), float(b)) for nom, a, b in suivis if nom == "DreamBlock"],
                "theo": next(((float(a), float(b)) for nom, a, b in suivis if nom == "TheoCrystal"), None),
                "rivale": next(((float(a), float(b)) for nom, a, b in suivis if nom == "FinalBoss"), None),
                "fraises": sum(nom == "Strawberry" for nom, _, _ in suivis),
                "baies": [(float(a), float(b)) for nom, a, b in suivis if nom == "Strawberry"],
                "betes": [(float(a), float(b)) for nom, a, b in suivis if nom == "Seeker"],
                "ondes": tuple(round(float(a) / 48) for nom, a, _ in suivis if nom == "TempleBigEyeballShockwave"),
                "monstres": tuple((round(float(a) / 32), round(float(b) / 32)) for nom, a, b in suivis if nom == "Seeker"),
                # un interrupteur a dash s'enfonce de 8 pixels
                "boutons": [(float(a), float(b)) for nom, a, b in suivis if nom == "DashSwitch"],
                # les pics accroches a une plateforme bougent avec elle
                "pics": [(float(a), float(b)) for nom, a, b in suivis if nom == "Spikes"],
            })
    # un elan compte encore quelques images apres sa fin : assez pour briser un coeur
    for i, im in enumerate(images):
        im["attaque"] = any(autre["mode"] == "StDash" for autre in images[max(0, i - 4):i + 1])
    return images


# ---------- La carte : a quelle distance est la sortie ? ----------

def boites_mortelles(objet):
    """Les rectangles qui tuent : (gauche, haut, droite, bas, sens de la vitesse mortelle)."""
    nom, x, y = objet["nom"], objet["x"], objet["y"]
    large, haut = objet.get("width", 8), objet.get("height", 8)
    if nom == "spikesUp":
        return [(x, y - 3, x + large, y, (0, 1))]
    if nom == "spikesDown":
        return [(x, y, x + large, y + 3, (0, -1))]
    if nom == "spikesLeft":
        return [(x - 3, y, x, y + haut, (1, 0))]
    if nom == "spikesRight":
        return [(x, y, x + 3, y + haut, (-1, 0))]
    if nom == "spinner":
        return [(x - 8, y - 3, x + 8, y + 1, None), (x - 5, y - 5, x + 5, y + 5, None)]
    return []


APPUIS = {"zipMover", "crumbleBlock", "fallingBlock", "moveBlock", "swapBlock", "bounceBlock",
          "crushBlock", "sinkingPlatform", "movingPlatform", "starJumpBlock", "cloud", "jumpThru",
          "switchGate", "floatySpaceBlock", "invisibleBarrier", "finalBossMovingBlock"}
# Salle -> les cases au-dessus desquelles lacher Theo : il tombe sur un bloc mobile, qui
# le catapulte au premier dash sur un interrupteur que Madeline ne peut pas atteindre (il est derriere des piquants).
CATAPULTES = {"5/e-05": [(18, 12), (19, 12), (20, 12), (21, 12)]}
# Salle -> (gauche, droite, haut, passe, cases) : un bloc mobile qui sert d'ascenseur a Theo. On le pose dans ces
# cases, un dash fait monter le bloc, et Theo est sauve une fois au-dessus de "haut" ou a droite de "passe" (en
# pixels, dans la salle).
ASCENSEURS = {"5/e-08": (184, 240, 56, 284, [(24, 16), (25, 16), (26, 16), (27, 16)])}
# Salle -> (x, y) d'un bloc mobile qui bouche le passage : il faut poser Theo, dasher pour lever le bloc, et
# reprendre Theo pour passer dessous avant qu'il redescende.
TRAPPES = {"5/e-08": (392, 104)}
# Des interrupteurs que seul le monstre peut atteindre, ou qui sont derriere un bloc qu'il doit casser. Madeline se
# place a l'appat, attend qu'il charge, et l'esquive. (places en pixels dans la salle)
LEURRES = {"5/d-03": {"cible": (40, 128), "appat": (100, 144)},
           "5/d-20": {"cible": (80, 24), "bloc": (64, 8), "appat": (102, 36)}}
# Salle -> (gauche, haut, droite, bas), en cases : un gouffre plus large qu'un saut et un dash. Elle le survole quand
# meme, en coupant un dash par un saut (ce qui garde la vitesse du dash) : la, on ne compte pas son elan.
# De meme la ou un ressort la projette de cote, ou un nuage fragile vers le haut.
SURVOLS = {"5/d-04": [(4, 8, 22, 12)],
           "7/g-01": [(221, 274, 238, 285), (207, 203, 219, 216), (149, 130, 159, 146)],
           "7/f-07": [(25, 8, 26, 11)]}      # (un saut depuis le mur, puis deux dashs : juste assez haut)
# Ce que coute, en images, de frôler une boule de cristal. Dans ces salles-la, deux boules laissent un trou plus
# etroit que Madeline : on augmente le prix pour que la boussole prenne l'autre chemin, meme plus long.
PEAGES = {"7/f-11": 500}
# Un dash vers le haut porte plus loin (six cases) que la moyenne comptee ci-dessous. Dans ces salles, tout se joue la.
DASHS_HAUTS = {"5b/b-08": 14, "7/g-01": 12, "7/g-03": 12}
# Des vides trop larges pour un saut et un dash : elle ne les passe qu'accrochee a un gros bloc qui fonce (Kevin).
# (nom, x, y de la salle) -> (gauche, haut, droite, bas), en cases
VIDES = {("02", -1272, -1936): (4, 61, 16, 69), ("00", -1320, -512): (19, 1, 34, 7)}
RECHARGES = {"refill", "spring", "wallSpringLeft", "wallSpringRight", "booster", "bigSpinner"}
SAUT, DASH = 8, 9  # ce que Madeline peut parcourir en l'air, en cases
VOL = 80           # et avec une plume, pendant 120 images : compte en demi-cases (une image et demie chacune)


# Ce qui bouche le passage tant qu'une etape du chapitre ne l'a pas ouvert : (largeur, hauteur).
FERMETURES = {"lockBlock": (32, 32), "oshirodoor": (32, 32), "clutterDoor": (24, 32),
              "redBlocks": None, "yellowBlocks": None, "greenBlocks": None, "ridgeGate": None}


def portes_a_bouton(salle):
    """[(numero de l'interrupteur a dash, porte de temple qu'il ouvre)] : la plus proche encore libre."""
    portes = [o for o in salle.objets if o["nom"] == "templeGate" and o.get("type") == "NearestSwitch"]
    paires, prises = [], []
    for n, bouton in enumerate(boutons_de(salle)):
        libres = [p for p in portes if p["id"] not in prises]
        if bouton.get("allGates"):
            paires += [(n, p) for p in portes]
        elif libres:
            porte = min(libres, key=lambda p: (p["x"] - bouton["x"]) ** 2 + (p["y"] - bouton["y"]) ** 2)
            prises.append(porte["id"])
            paires.append((n, porte))
    return paires


def boutons_de(salle):
    return [o for o in salle.objets if o["nom"] in ("dashSwitchH", "dashSwitchV")]


def cle_de(objet, salle):
    """Le nom que les etapes emploient pour dire qu'une fermeture est ouverte."""
    if objet["nom"] in ("lockBlock", "oshirodoor"):
        return f"{salle.nom}/{objet['nom']}"
    if objet["nom"] == "ridgeGate":     # une porte de pierre : elle n'apparait qu'une fois ses fraises prises
        return f"ridgeGate:{salle.nom}:{objet['id']}"
    return objet["nom"] + (":" + objet["type"] if objet["nom"] == "clutterDoor" else "")


def lieux_des_elans(salle, objet):
    """Les places successives de l'autre Madeline qui lance en l'air."""
    return [(objet["x"], objet["y"])] + [(e["x"] + salle.x, e["y"] + salle.y) for e in objet["enfants"]]


class Boussole:
    """Temps estime (en images) jusqu'au but, depuis n'importe quelle case.

    En l'air, Madeline a une reserve : avancer coute 1, monter coute 2, tomber est gratuit.
    Toucher un sol ou un mur remplit la reserve. Sans reserve, elle ne peut plus que tomber.
    """

    def __init__(self, salle, buts, murs=(), reves=False, ouverts=()):
        self.salle, self.murs, self.reves, self.ouverts = salle, fusionner(murs), reves, ouverts
        # Les doubles ne reviennent pas en arriere avec Madeline : la, on juge les pieges nous-memes.
        self.poursuite = reves and any(o["nom"] == "darkChaser" for o in salle.objets)
        self.pieges = [boite for objet in salle.objets for boite in boites_mortelles(objet)]
        self.fixes = [boite for objet in salle.objets if not objet["nom"].startswith("spikes")
                      for boite in boites_mortelles(objet)]
        self.pics = {(round(o["x"]), round(o["y"])): boites_mortelles(o)
                     for o in salle.objets if o["nom"].startswith("spikes")}
        self.pics_depart = self.places_depart = None
        self.barres = {}            # case -> temps a ajouter : la ou la recherche a deja cale
        self.cale_en = None
        danger = {case for g, h, d, b, _ in self.pieges for case in self._cases(g, h, d, b)}
        # Une boule de poussiere ne se frole pas : traverser son milieu, c'est mourir. Ca coute tres cher.
        self.coeurs = {(c, r) for o in salle.objets if o["nom"] == "spinner"
                       for c, r in self._cases(o["x"] - 16, o["y"] - 16, o["x"] + 16, o["y"] + 24)
                       if self._touche_une_boule(o, salle.x + c * 8 + 4, salle.y + r * 8 + 8)}
        self.boules = [o for o in salle.objets if o["nom"] == "spinner"]
        self.piquants = [boite[:4] for o in salle.objets if o["nom"] != "spinner" for boite in boites_mortelles(o)]
        dessus = set()   # les plateformes qu'on traverse par en dessous
        trajets = set()  # la ou une plateforme ne fait que passer : le reste du temps, rien n'empeche d'y tomber
        self.traines = set()        # la ou passe un gros bloc qui fonce : elle peut s'y accrocher
        solides = set(salle.mur)
        recharge, blocs = set(), set()
        # Dans l'eau elle nage ou elle veut, sans se fatiguer.
        eau = {case for o in salle.objets if o["nom"] == "water"
               for case in self._cases(o["x"], o["y"], o["x"] + o["width"], o["y"] + o["height"])} - solides
        if salle.espace:
            eau |= {(c, r) for c in range(salle.larg) for r in range(salle.long)} - solides
        recharge |= eau
        # Les portes a interrupteurs tactiles : ouvertes d'avance, sauf si on veut s'en passer.
        portail = any(o["nom"] == "touchSwitch" for o in salle.objets)
        # Pour quelqu'un qui porte Theo : ni dash, ni escalade. (souple : elle peut rebondir contre un mur)
        self.souple = "charge souple" in ouverts
        self.charge = self.souple or "charge" in ouverts
        self.sans_portail = "sans portail" in ouverts
        # Chute stricte : en tombant, elle descend deux fois plus vite qu'elle n'avance.
        self.stricte = "chute stricte" in ouverts
        # Monture : un bloc volant qu'on dirige doit porter Madeline d'un bout a l'autre de la salle.
        self.monture = "monture" in ouverts
        # "elan2" : l'autre Madeline attend a sa place numero 2 ("elan-1" : ne pas compter sur elle).
        self.elan = next((int(o[4:]) for o in ouverts if o.startswith("elan")), None)
        # Ou se trouve Kevin en ce moment ("kevin12:34,56"), s'il n'est plus a sa place de depart.
        self.suspendus, self.forcer = set(), False      # (forcer : passer par Kevin, meme si un chemin semble exister sans lui)
        self.kevins = {int(n): (int(g), int(h)) for n, g, h in
                       (re.match(r"kevin(\d+):(-?\d+),(-?\d+)", o).groups() for o in ouverts if o.startswith("kevin"))}
        # Et la charge qu'il vient de lancer ("charge12:34,56,-1,0,20") : elle peut se laisser emmener, sur 20 cases.
        self.en_charge = {n: ((g, h), (sx, sy), loin) for n, g, h, sx, sy, loin in
                          (map(int, re.findall(r"-?\d+", o)) for o in ouverts if o.startswith("charge") and ":" in o)}
        for objet in map(self._a_sa_place, salle.objets):
            large, haut = objet.get("width") or 8, objet.get("height") or 8
            if objet["nom"] == "dreamBlock":
                # actif, un bloc de reve se traverse en dashant et rend le dash a la sortie
                # (elle en ressort lancee : le dash ne lui manque pas tout de suite)
                autour = 16 if reves else 0
                (recharge if reves else blocs).update(
                    self._cases(objet["x"] - autour, objet["y"] - autour, objet["x"] + large + autour, objet["y"] + haut + autour))
            elif objet["nom"] in FERMETURES:
                if cle_de(objet, salle) not in ouverts:
                    l, h = FERMETURES[objet["nom"]] or (large, haut)
                    blocs.update(self._cases(objet["x"], objet["y"], objet["x"] + l, objet["y"] + h))
            elif portail and (objet["nom"] == "switchGate" or objet.get("type") == "TouchSwitches"):
                if self.sans_portail:
                    blocs.update(self._cases(objet["x"], objet["y"], objet["x"] + large, objet["y"] + haut))
            elif objet["nom"] == "templeGate" and objet.get("type") == "NearestSwitch":
                if not {f"{salle.nom}/porte{objet['id']}", "boutons"} & set(ouverts):
                    blocs.update(self._cases(objet["x"], objet["y"], objet["x"] + 8, objet["y"] + haut))
            elif objet["nom"] == "templeCrackedBlock":
                if "fissures" not in ouverts:       # un mur, sauf si on compte sur le monstre pour le casser
                    blocs.update(self._cases(objet["x"], objet["y"], objet["x"] + large, objet["y"] + haut))
            elif self.charge and TRAPPES.get(salle.titre) == (objet["x"] - salle.x, objet["y"] - salle.y):
                continue
            elif objet["nom"] == "dashBlock" and f"mur{objet['id']}" in ouverts:    # un mur que seul Kevin peut casser
                blocs.update(self._cases(objet["x"], objet["y"], objet["x"] + large, objet["y"] + haut))
            elif objet["nom"] == "cassetteBlock":       # solide une fois sur deux : on le traverse, ou on s'y appuie
                dessus.update(self._cases(objet["x"], objet["y"], objet["x"] + large, objet["y"] + haut))
            elif objet["nom"] == "zipMover" and objet["enfants"] and objet["enfants"][0]["y"] + salle.y > objet["y"] + 16:
                pass        # une tyrolienne qui descend : elle ne bouche le passage que tant qu'on n'est pas monte dessus
            elif objet["nom"] in APPUIS:
                fin = objet["y"] + (haut if objet["nom"] != "jumpThru" else 8)
                (dessus if objet["nom"] in ("jumpThru", "cloud") else solides).update(
                    self._cases(objet["x"], objet["y"], objet["x"] + large, fin))
            elif objet["nom"] in RECHARGES:
                autour = 16 if objet["nom"] == "booster" else 8     # une bulle lance plus loin qu'un dash
                recharge.update(self._cases(objet["x"] - autour, objet["y"] - autour, objet["x"] + autour, objet["y"] + autour))
            trajets |= self._trajet(objet, solides)
        self.planchers = set(dessus)
        dessus |= trajets
        # Une seule case de haut avec des piquants dedans : meme accroupie, elle n'y passe pas.
        fixes = salle.mur | blocs
        for objet in salle.objets:
            if objet["nom"] in ("spikesUp", "spikesDown"):
                sens = 1 if objet["nom"] == "spikesUp" else -1
                rang = (objet["y"] - salle.y) // 8 - (sens == 1)
                blocs.update((c, r) for c, r in self._cases(objet["x"], salle.y + 8 * rang, objet["x"] + objet["width"], salle.y + 8 * rang + 8)
                             if (c, r - sens) in fixes)
        solides |= blocs
        self.lances = self._lanceurs(solides)
        self.plumes = {} if self.charge else {
            (round(o["x"]), round(o["y"])): self._cases(o["x"] - 12, o["y"] - 12, o["x"] + 12, o["y"] + 16)
            for o in salle.objets if o["nom"] in PLUMES}
        for gauche, haut, droite, bas in SURVOLS.get(salle.titre, ()) if not self.charge else ():
            recharge |= {(c, r) for c in range(gauche, droite + 1) for r in range(haut, bas + 1)} - solides
        # Le vent fort porte Madeline : avancer avec lui ne coute rien, meme en l'air.
        vents = {salle.vent} | {z.get("pattern") for z in salle.zones if z["nom"] == "windTrigger"}
        self.portee = {sens for sens, nom in ((1, "Right"), (-1, "Left")) if any((v or "").startswith(nom) for v in vents)}
        self.fermes = blocs | {case for o in salle.objets if o["nom"] == "invisibleBarrier"
                               for case in self._cases(o["x"], o["y"], o["x"] + o["width"], o["y"] + o["height"])}
        if (salle.nom, salle.x, salle.y) in VIDES:
            gauche, haut, droite, bas = VIDES[salle.nom, salle.x, salle.y]
            self.fermes |= {(c, r) for c in range(gauche, droite + 1) for r in range(haut, bas + 1)} - self.traines
        self.solides, self.dessus, self.danger = solides | dessus, dessus, danger
        # Un bloc friable cede sous elle, ou si elle s'accroche a son cote ; mais d'en dessous, c'est un plafond.
        self.friables = {case for o in salle.objets if o["nom"] == "crumbleBlock"
                         for case in self._cases(o["x"], o["y"], o["x"] + (o.get("width") or 8), o["y"] + 8)}
        self.pleins = self.solides - dessus
        self.recharges, self.buts, self.fins = recharge, list(buts), None
        self.tailles = {}   # la plus grande plateforme mobile de chaque sorte
        for objet in salle.objets:
            if objet["nom"] in SUIVIS:
                nom = SUIVIS[objet["nom"]]
                l, h = self.tailles.get(nom, (0, 0))
                self.tailles[nom] = (max(l, objet.get("width") or 32), max(h, objet.get("height") or 16))
        self.dashs = getattr(salle, "dashs", 1)     # (au sommet, elle a deux dashs de suite)
        self.avare = getattr(salle, "avare", False) # (dans le Core, le sol rend le saut mais pas les dashs)
        # Un vent qui souffle vers le bas ecrase les sauts (deux cases au lieu de quatre), pas les dashs ;
        # vers le haut, il les allonge (six cases).
        self.peage, self.dash = PEAGES.get(salle.titre, 150), DASHS_HAUTS.get(salle.titre, DASH)
        self.saut = {"Down": 5, "Up": 12}.get(salle.vent, SAUT)
        self.plein = self.saut if self.charge else self.saut + self.dash * self.dashs
        self.appui = {}
        for c in range(salle.larg):
            for r in range(salle.long):
                if (c, r) in salle.mur:
                    continue
                sol = (c, r + 1) in solides or (c, r + 1) in dessus
                # (au plus juste, le bas d'un mur ne suffit pas : il en faut deux cases pour repartir)
                cote = (not self.charge or self.souple) and any((k, r) in solides and (not self.stricte or (k, r + 1) in solides) for k in (c - 1, c + 1))
                if (c, r) in recharge or ((sol or cote) and ((c, r) not in danger or self._place_sure(c, r, sol, solides))):
                    self.appui[(c, r)] = "sol" if sol or (c, r) in eau else "mur"
                elif (c, r) in self.traines and (c, r) not in danger and not self.charge:
                    self.appui[(c, r)] = "mur"
        self.vols = self._vols()
        # On part du but et on remonte le temps (Dijkstra a l'envers).
        self.temps, prises = {}, {}
        file = [(0, c, r, 0) for c, r in buts]
        while file:
            t, c, r, reserve = heapq.heappop(file)
            if self.temps.get((c, r, reserve), 1e9) <= t:
                continue
            for cout, bc, br in self.lances.get((c, r), ()):
                if t + cout < self.temps.get((bc, br, 0), 1e9):
                    heapq.heappush(file, (t + cout, bc, br, 0))
            if reserve <= self.saut // 2 + self.dash:
                for cout, plume in self.vols.get((c, r), ()):
                    if t + cout < prises.get(plume, 1e9):
                        prises[plume] = t + cout
                        for case in self.plumes[plume]:
                            heapq.heappush(file, (t + cout, *case, 0))
            # avoir plus de reserve n'est jamais pire
            for plus in range(reserve, self.plein + 1):
                if self.temps.get((c, r, plus), 1e9) > t:
                    self.temps[(c, r, plus)] = t
            for dc in (-1, 0, 1):
                for dr in (-1, 0, 1):
                    p = (c - dc, r - dr)   # la case d'avant
                    if (not dc and not dr) or not self.libre(*p):
                        continue
                    if dc and dr and not (self.libre(c, p[1]) and self.libre(p[0], r)):
                        continue
                    if dr == 1 and (c, r) in self.planchers or dr == -1 and (c, r) in self.friables:
                        continue
                    prix = 0 if dr == 0 and dc in self.portee else self.prix(dc, dr, r)
                    grimpe = dr == -1 and self.appui.get(p) and self.appui.get((c, r))
                    if (c, r) in self.appui:
                        besoin = 0 if grimpe or (dr == 0 and self.appui.get(p) == "sol") else prix
                        if reserve > self.plein:
                            continue
                    else:
                        besoin = reserve + prix
                    if besoin > self.plein:
                        continue
                    cout = 10 if grimpe else (7 if dc and dr else 5)
                    if (c, r) in danger:
                        cout += 400 if (c, r) in self.coeurs else 15
                    if t + cout < self.temps.get((*p, besoin), 1e9):
                        heapq.heappush(file, (t + cout, *p, besoin))

    def _vols(self):
        """case -> [(temps, plume)] : les plumes d'ou elle peut y arriver en volant."""
        vols, self.loin = {}, {}
        for plume, cases in self.plumes.items():
            loin, file = {}, [(0, case) for case in cases if self.libre(*case) and case not in self.solides]
            while file:
                n, (c, r) = heapq.heappop(file)
                if loin.get((c, r), VOL + 1) <= n:
                    continue
                loin[(c, r)] = n
                self.loin[(c, r)] = min(n, self.loin.get((c, r), VOL))
                vols.setdefault((c, r), []).append((30 + n * 3 // 2, plume))
                for case, pas in self._pas_de_vol(c, r):
                    if n + pas <= VOL:
                        heapq.heappush(file, (n + pas, case))
        return vols

    def _pas_de_vol(self, c, r):
        """Les cases voisines en vol : (case, duree en demi-cases)."""
        for dc, dr in itertools.product((-1, 0, 1), repeat=2):
            case = c + dc, r + dr
            if case == (c, r) or not self.libre(*case) or case in self.pleins or case in self.coeurs:
                continue
            if dc and dr and not (self.libre(c, case[1]) and self.libre(case[0], r)):
                continue
            yield case, (3 if dc and dr else 2)

    def _lanceurs(self, solides):
        """case -> [(temps, case du lanceur)] : une bulle rouge file dans 8 directions jusqu'a un mur,
        un ressort envoie neuf cases plus haut (et rend le dash). Un bloc mobile qui monte aussi : elle saute
        pendant qu'il monte, et garde son elan."""
        lances = {}
        for objet in map(self._a_sa_place, self.salle.objets):
            if objet["nom"] == "zipMover" and objet["enfants"] and not self.charge:
                # la tyrolienne accelere jusqu'au bout : elle saute a l'arrivee et part loin dans le meme sens
                fin = objet["enfants"][0]
                x, y = objet["x"] - self.salle.x, objet["y"] - self.salle.y
                dx, dy = fin["x"] - x, fin["y"] - y
                loin = math.hypot(dx, dy)
                if loin >= 32 and dy < 24:
                    haut, bas, vol = int(fin["y"]) // 8 - 1, int(y) // 8 - 1, 30 + loin / 4
                    for i in range(int(objet["width"]) // 8):
                        depart, bout = (int(x) // 8 + i, bas), (int(fin["x"]) // 8 + i, haut)
                        for saut in range(4):
                            for n in range(1, 11):
                                case = bout[0] + round(n * dx / loin), bout[1] + round(n * min(0, dy) / loin) - min(n, saut)
                                if not self.salle.libre(*case) or case in solides:
                                    break
                                lances.setdefault(case, []).append((vol + 3 * n, *depart))
            if objet["nom"] == "cloud" and not self.charge:     # il s'enfonce puis remonte : sauter a ce moment-la lance tres haut
                x, haut = int(objet["x"] - self.salle.x) // 8, int(objet["y"] - self.salle.y) // 8 - 1
                for c in range(x - 1, x + 2):
                    for n in range(1, 10):
                        if not self.salle.libre(c, haut - n) or (c, haut - n) in solides:
                            break
                        lances.setdefault((c, haut - n), []).append((30 + 3 * n, c, haut))
            if objet["nom"] == "swapBlock" and objet["enfants"] and not self.charge:
                fin = objet["enfants"][0]           # (la carte donne sa place dans la salle)
                x, y = objet["x"] - self.salle.x, objet["y"] - self.salle.y
                if fin["y"] <= y - 16 and fin["x"] == x:
                    haut, bas = int(fin["y"]) // 8 - 1, int(y) // 8 - 1
                    for c in range(int(objet["x"] - self.salle.x) // 8, int(objet["x"] + objet["width"] - self.salle.x) // 8):
                        for n in range(1, 11):
                            if not self.salle.libre(c, haut - n) or (c, haut - n) in solides:
                                break
                            lances.setdefault((c, haut - n), []).extend([(20 + 3 * n, c, haut), (35 + 3 * n, c, bas)])
            if objet["nom"] == "crushBlock" and objet.get("axes") != "Horizontal" and not self.charge:
                # frappe par en dessus, il monte d'un coup, avec elle : elle saute avec son elan
                large, long = int(objet["width"]) // 8, int(objet["height"]) // 8
                for g, h, sens, n in self._courses(objet):
                    if sens != (0, -1):
                        continue
                    h, d = h - n, g + large - 1
                    flancs = [(c, r) for c in (g - 1, d + 1) for r in range(h, h + long)] + [(c, h - 1) for c in range(g, d + 1)]
                    flancs = [case for case in flancs if self.salle.libre(*case)]
                    ligne = set(range(g - 1, d + 2))        # de proche en proche : elle ne traverse pas un plafond
                    for k in range(1, 10):
                        ligne = {c for c in range(g - 1 - k // 2, d + 2 + k // 2) if {c - 1, c, c + 1} & ligne
                                 and self.salle.libre(c, h - k) and (c, h - k) not in solides}
                        for c in ligne:
                            lances.setdefault((c, h - k), []).extend((25 + 3 * k, *case) for case in flancs)
            if objet["nom"] == "spring":
                bc, br = int(objet["x"] - self.salle.x) // 8, int(objet["y"] - self.salle.y) // 8 - 1
                for n in range(1, 10):
                    if not self.salle.libre(bc, br - n) or (bc, br - n) in solides:
                        break
                    for c in range(bc - 1 - n // 2, bc + 1 + n // 2):
                        if self.salle.libre(c, br - n) and (c, br - n) not in solides:
                            for case in ((bc - 1, br), (bc, br)):
                                lances.setdefault((c, br - n), []).append((5 + 3 * n, *case))
            if objet["nom"] == "bounceBlock" and not self.charge:
                # le bloc du volcan s'enfonce sous elle puis la renvoie : elle saute avec son elan
                g, h, large = int(objet["x"] - self.salle.x) // 8, int(objet["y"] - self.salle.y) // 8, int(objet["width"]) // 8
                haut = [(c, h - 1) for c in range(g, g + large)]
                for depart in haut:
                    for cote in range(-10, 11):
                        for n in range(1, 11):
                            case = depart[0] + round(cote * n / 10), h - 1 - n
                            if not self.salle.libre(*case) or case in solides:
                                break
                            lances.setdefault(case, []).append((30 + 3 * n, *depart))
            if objet["nom"] in ("wallSpringLeft", "wallSpringRight") and not self.charge:
                # contre un mur, il la renvoie en face : une dizaine de cases, et cinq vers le haut (et il rend le dash)
                sens = 1 if objet["nom"] == "wallSpringLeft" else -1
                bc, br = int(objet["x"] - self.salle.x) // 8 - (sens < 0), int(objet["y"] - self.salle.y) // 8
                autour = [(bc + sens * i, br + j) for i in (0, 1) for j in (0, 1)]
                for monte in range(6):
                    for n in range(1, 13):
                        case = bc + sens * n, br - min(monte, round(n * 0.55))
                        if not self.salle.libre(*case) or case in solides:
                            break
                        lances.setdefault(case, []).extend((5 + 3 * n, *c) for c in autour)
            if objet["nom"] == "badelineBoost" and not self.charge:
                # L'autre Madeline la lance quinze cases plus haut, et file a sa place suivante. De la derniere,
                # elle l'envoie tout en haut, dans la salle suivante.
                lieux = lieux_des_elans(self.salle, objet)
                for k, (x, y) in enumerate(lieux):
                    if self.elan not in (None, k):
                        continue
                    bc, br = int(x - self.salle.x) // 8, int(y - self.salle.y) // 8
                    autour = [(bc + i, br + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
                    if k == len(lieux) - 1:
                        for c in range(self.salle.larg):
                            lances.setdefault((c, 0), []).extend((60 + 2 * br, *case) for case in autour)
                        continue
                    for n in range(1, 16):
                        if not self.salle.libre(bc, br - n) or (bc, br - n) in solides:
                            break
                        for c in range(bc - 1 - n // 3, bc + 2 + n // 3):
                            if self.salle.libre(c, br - n) and (c, br - n) not in solides:
                                lances.setdefault((c, br - n), []).extend((25 + 2 * n, *case) for case in autour)
            if objet["nom"] != "booster" or not objet.get("red"):
                continue
            bc, br = int(objet["x"] - self.salle.x) // 8, int(objet["y"] - self.salle.y) // 8
            autour = [(bc + i, br + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
            for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                for n in range(1, 80):
                    c, r = bc + dc * n, br + dr * n
                    if not self.salle.libre(c, r) or (c, r) in solides or (c, r) in self.coeurs:
                        break
                    for case in autour:     # 240 pixels par seconde, et une demi-seconde pour partir
                        lances.setdefault((c, r), []).append((20 + round(n * (2.8 if dc and dr else 2)), *case))
        return lances

    def _place_sure(self, c, r, sol, solides):
        """Dans une case a moitie prise par un piege, reste-t-il un pixel ou se poser (ou s'accrocher) sans mourir ?"""
        s = self.salle
        gauche, haut = s.x + 8 * c, s.y + 8 * r
        if sol:
            places = [(x, haut + 8) for x in range(gauche, gauche + 9)]
        else:
            places = [(x, y) for x, k in ((gauche + 4, c - 1), (gauche + 4, c + 1)) if (k, r) in solides
                      for y in range(haut + 4, haut + 12)]
        return any(not any(self._touche_une_boule(o, x, y) for o in self.boules if abs(o["x"] - x) < 16 and abs(o["y"] - y) < 24)
                   and not any(x + 4 > g and x - 4 < d and y - 2 > h and y - 11 < b for g, h, d, b in self.piquants)
                   for x, y in places)

    def prix(self, dc, dr, r):
        """L'elan que coute un pas en l'air."""
        if self.stricte and dc and dr == 1:
            return r % 2
        return {-1: 2, 0: 1, 1: 0}[dr]

    @staticmethod
    def _touche_une_boule(boule, x, y):
        """Madeline (pieds en x, y) toucherait-elle cette boule ? Un rond de 6 pixels et une barre."""
        dx, dy = max(abs(x - boule["x"]) - 4, 0), max(y - 11 - boule["y"], boule["y"] - (y - 2), 0)
        return dx * dx + dy * dy < 36 or (dx < 8 and y - 11 < boule["y"] + 1 and y - 2 > boule["y"] - 3)

    def _a_sa_place(self, objet):
        """Kevin, la ou il se trouve apres les coups deja donnes. Les autres objets : inchanges."""
        if objet["nom"] != "crushBlock" or objet["id"] not in self.kevins:
            return objet
        g, h = self.kevins[objet["id"]]
        return {**objet, "x": self.salle.x + 8 * g, "y": self.salle.y + 8 * h}

    def course(self, objet, g, h, sx, sy):
        """De combien de cases ce gros bloc avance-t-il, lance de (g, h) dans ce sens ?"""
        large, haut, n = int(objet["width"]) // 8, int(objet["height"]) // 8, 0
        # (devant lui, seule la rangee de cases qu'il va occuper compte. Un bloc suspendu l'arrete aussi, tant qu'il tient.)
        devant = [(large - 1 if sx > 0 else 0, j) for j in range(haut)] if sx else [(i, haut - 1 if sy > 0 else 0) for i in range(large)]
        while n < 400 and all(self.salle.libre(g + sx * (n + 1) + i, h + sy * (n + 1) + j)
                              and (g + sx * (n + 1) + i, h + sy * (n + 1) + j) not in self.suspendus for i, j in devant):
            n += 1
        return n

    @staticmethod
    def sens_de(bloc):
        """Les sens dans lesquels ce Kevin accepte de charger."""
        axes = bloc.get("axes")
        return [(1, 0), (-1, 0)] * (axes != "Vertical") + [(0, 1), (0, -1)] * (axes != "Horizontal")

    def au_retour(self, bloc, g, h, sx, sy, n):
        """Apres sa charge, il revient tout doucement a sa place : en chemin, on peut le frapper la ou un passage
        s'ouvre sur le cote (sous un puits, par exemple). [(temps a attendre, (colonne, ligne)), ...]"""
        rendez_vous = []
        for tx, ty in self.sens_de(bloc):
            if (tx == 0) == (sx == 0):
                continue
            au_bout = self.course(bloc, g + sx * n, h + sy * n, tx, ty)
            zone = []
            for m in range(n - 1, -1, -1):
                if m and self.course(bloc, g + sx * m, h + sy * m, tx, ty) >= max(8, au_bout + 6):
                    zone.append(m)
                elif zone:
                    milieu = zone[len(zone) // 2]
                    rendez_vous.append((40 + 8 * (n - milieu), (g + sx * milieu, h + sy * milieu)))
                    zone = []
        return rendez_vous

    def _courses(self, objet):
        """Les courses d'un gros bloc a visage : frappe d'un dash, il fonce vers elle jusqu'au premier mur, et on peut
        le refrapper la ou il s'arrete. [(colonne, ligne, (sens x, sens y), nombre de cases), ...]"""
        if objet["id"] in self.kevins:      # on suit ses coups un par un : seulement la charge en cours
            if objet["id"] not in self.en_charge:
                return []
            (g, h), sens, loin = self.en_charge[objet["id"]]
            return [(g, h, sens, loin)]
        depart = int(objet["x"] - self.salle.x) // 8, int(objet["y"] - self.salle.y) // 8
        courses, file, vues = [], [(depart, 0)], {depart}
        while file:
            (g, h), fois = file.pop(0)
            for sx, sy in self.sens_de(objet):
                n = self.course(objet, g, h, sx, sy)
                if n:
                    courses.append((g, h, (sx, sy), n))
                    if fois == 2:
                        continue
                    for fin in [(g + sx * n, h + sy * n)] + [ou for _, ou in self.au_retour(objet, g, h, sx, sy, n)]:
                        if fin not in vues:
                            vues.add(fin)
                            file.append((fin, fois + 1))
        return courses

    def _trajet(self, objet, solides):
        """Les cases ou une plateforme en mouvement peut porter Madeline, en plus de son depart."""
        x, y, large, haut = objet["x"], objet["y"], objet.get("width") or 8, objet.get("height") or 8
        if objet["nom"] in ("movingPlatform", "swapBlock", "finalBossMovingBlock", "zipMover") and objet["enfants"]:
            fin = objet["enfants"][0]
            dx, dy = fin["x"] + self.salle.x - x, fin["y"] + self.salle.y - y
            if objet["nom"] == "zipMover" and dx == 0 and dy > 0:       # un ascenseur vers le bas : il s'ote du chemin
                return set()
        elif objet["nom"] == "moveBlock":       # il avance tout droit jusqu'a rencontrer un mur
            sx, sy = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}[objet.get("direction") or "Left"]
            if self.monture and objet.get("canSteer") and sy < 0:
                return self._pilote(x, y, large, haut) - solides
            loin = 200 if self.monture else 60
            pas = next((n for n in range(1, loin) if any(not self.salle.libre(*case) for case in
                        self._cases(x + sx * 8 * n, y + sy * 8 * n, x + sx * 8 * n + large, y + sy * 8 * n + haut))), loin) - 1
            dx, dy = sx * 8 * pas, sy * 8 * pas
        elif objet["nom"] == "fireBall":        # quand il gele, on rebondit sur ces boules comme sur des marches
            lieux = [(x, y)] + [(e["x"] + self.salle.x, e["y"] + self.salle.y) for e in objet["enfants"]]
            return {case for (a, b), (c, d) in zip(lieux, lieux[1:]) for n in range(17)
                    for case in self._cases(a + (c - a) * n / 16 - 4, b + (d - b) * n / 16 - 4, a + (c - a) * n / 16 + 4, b + (d - b) * n / 16 + 4)
                    if case not in solides}
        elif objet["nom"] == "crushBlock":
            cases = set()
            for g, h, (sx, sy), n in self._courses(objet):
                for k in range(n + 1):
                    ici = {(g + sx * k + i, h + sy * k + j) for i in range(int(large) // 8) for j in range(int(haut) // 8)}
                    cases |= {(c, r) for c, r in ici if (c, r - 1) not in ici and (c, r) not in solides}
                    self.traines |= ici         # elle peut aussi se laisser tirer, accrochee a son flanc
            return cases
        else:
            return set()
        pas = max(1, int(max(abs(dx), abs(dy)) // 8))
        return {case for n in range(pas + 1) for case in
                self._cases(x + dx * n / pas, y + dy * n / pas, x + dx * n / pas + large, y + dy * n / pas + 8)
                if case not in solides}

    def _pilote(self, x, y, large, haut):
        """Un bloc qui monte et que Madeline dirige debout dessus (il devie de 45 degres au plus) : ou peut-il la porter ?"""
        g, h = int(x - self.salle.x) // 8, int(y - self.salle.y) // 8
        large, haut = int(large) // 8, int(haut) // 8
        file, vues = [(g, h)], {(g, h)}
        while file:
            g, h = file.pop()
            for c in (g - 1, g, g + 1):
                if (c, h - 1) not in vues and h > 1 and all(self.salle.libre(c + i, h - 1 + j) for i in range(large) for j in range(haut)):
                    vues.add((c, h - 1))
                    file.append((c, h - 1))
        return {(g + i, h) for g, h in vues for i in range(large)}

    def libre(self, c, r):
        return self.salle.libre(c, r) and (c, r) not in self.fermes

    def _cases(self, gauche, haut, droite, bas):
        s = self.salle
        return {(c, r) for c in range(int(gauche - s.x) // 8, int(droite - s.x - 1) // 8 + 1)
                for r in range(int(haut - s.y) // 8, int(bas - s.y - 1) // 8 + 1)}

    def affiner(self):
        """Calcul plus juste, pour la salle en cours : un mur rend le saut, mais pas le dash.

        Une situation = (case, elan qui reste, dash). On remonte depuis le but.
        dash : 0 = utilise, 1 = disponible, 2 = en vol avec une plume, 3 = deux dashs disponibles.
        Avec deux dashs le calcul est long : on garde le resultat d'une fois sur l'autre.
        """
        if self.dashs == 1:
            self.fins = self._affiner()
            return
        s = self.salle
        cle = (s.nom, int(s.x), int(s.y), sorted(self.buts), sorted(self.murs), sorted(self.barres.items()), sorted(self.ouverts), self.reves,
               repr(s.objets), inspect.getsource(Boussole))
        garde = os.path.join(DOSSIER, "essais", f"boussole_{s.nom}_{hashlib.md5(repr(cle).encode()).hexdigest()[:12]}.pickle")
        if os.path.exists(garde):
            with open(garde, "rb") as fichier:
                self.fins = pickle.load(fichier)
            return
        self.fins = self._affiner()
        with open(garde, "wb") as fichier:
            pickle.dump(self.fins, fichier)

    def _affiner(self):
        plein = self.plein
        fins = {}   # (c, r, dash) -> meilleur temps pour chaque quantite d'elan
        file = [(0, c, r, 0, d) for c, r in self.buts for d in (0, 1, 3)[:self.dashs + 1]]
        sol = {case for case, genre in self.appui.items() if genre == "sol"}
        sur_une_plume = {case for cases in self.plumes.values() for case in cases}
        while file:
            t, c, r, e, d = heapq.heappop(file)
            temps = fins.setdefault((c, r, d), [1e9] * ((VOL if d == 2 else plein) + 1))
            if temps[min(e + 6 * (d == 2), len(temps) - 1)] <= t:
                continue
            for plus in range(e, len(temps)):   # avoir plus d'elan n'est jamais pire
                if temps[plus] <= t:
                    break
                temps[plus] = t
            if d == 2:                          # en vol avec une plume : l'elan est le temps de vol qui reste
                avant = [(t + (30 if a_pied else 2), c, r, 0, 0 if a_pied else 2)
                         for a_pied in (False, True) if (c, r) in sur_une_plume]
                for p, pas in self._pas_de_vol(c, r):
                    # (inutile de compter sur plus de vol qu'il n'en reste en venant de la plume la plus proche)
                    if e + pas + self.loin.get(p, VOL) <= VOL + 6:
                        cout = pas + 1 + self.barres.get((c, r), 0) + 15 * ((c, r) in self.danger)
                        avant.append((t + cout, *p, min(e + pas, VOL), 2))
                for x in avant:     # (a trois cases de vol pres : au plus fin, le calcul prendrait des minutes)
                    deja = fins.get((x[1], x[2], x[4]))
                    if deja is None or deja[min(x[3] + 6 * (x[4] == 2), len(deja) - 1)] > x[0]:
                        heapq.heappush(file, x)
                continue
            avant = [(t, c, r, e, 1)] if d == 0 else []                 # garder son dash non plus
            if d == 1 and self.dashs == 2:
                avant += [(t, c, r, e, 3), (t, c, r, max(0, e - self.dash), 3)]      # garder les deux, ou utiliser le premier
            if e <= self.saut // 2 and (c, r) in self.vols:
                avant.append((t, c, r, 0, 2))                           # la fin d'un vol lui laisse un peu d'elan
            if d == 0 and not self.charge:
                avant.append((t, c, r, max(0, e - self.dash), 1))            # utiliser son dash
            if e <= self.saut // 2 or d == 0:
                avant += [(t + cout + max(self.barres.get((c, r), 0), self.barres.get((bc, br), 0)), bc, br, 0, 0)
                          for cout, bc, br in self.lances.get((c, r), ())]
            if (c, r) in self.recharges:
                avant.append((t, c, r, max(0, e - self.saut), 0))
            if e <= self.saut and (c, r) in sol:
                avant.append((t, c, r, 0, d if self.avare else 0))      # le sol rend tout
            elif e <= self.saut and (c, r) in self.appui:
                avant.append((t + 25 * self.charge, c, r, 0, d))        # un mur rend le saut
            for dc in (-1, 0, 1):
                for dr in (-1, 0, 1):
                    p = (c - dc, r - dr)
                    if (not dc and not dr) or not self.libre(*p):
                        continue
                    if dc and dr and not (self.libre(c, p[1]) and self.libre(p[0], r)):
                        continue
                    if dr == 1 and (c, r) in self.planchers or dr == -1 and (c, r) in self.friables:
                        continue
                    grimpe = dr == -1 and p in self.appui and (c, r) in self.appui and not self.charge
                    marche = dr == 0 and p in sol and (c, r) in sol
                    porte = dr == 0 and dc in self.portee
                    besoin = e + (0 if grimpe or marche or porte else self.prix(dc, dr, r))
                    if besoin <= plein:
                        cout = (10 if grimpe else 7 if dc and dr else 5) + (0 if (c, r) not in self.danger else self.peage if (c, r) in self.coeurs else 15)
                        cout += self.barres.get((c, r), 0)
                        avant.append((t + cout, *p, besoin, d))
            for x in avant:
                deja = fins.get((x[1], x[2], x[4]))
                if deja is None or deja[x[3]] > x[0]:
                    heapq.heappush(file, x)
        return fins

    def barrer(self, x, y, rayon, prix=120):
        """La recherche a cale ici : ce passage devient cher, pour essayer d'abord les autres."""
        c, r = int((x - self.salle.x) // 8), int((y - 5 - self.salle.y) // 8)
        for i in range(-rayon, rayon + 1):
            for j in range(-rayon, rayon + 1):
                self.barres[(c + i, r + j)] = self.barres.get((c + i, r + j), 0) + prix
        self.affiner()

    def pres_d_un_appui(self, im):
        """Y a-t-il de quoi sauter ou s'accrocher dans les prochaines images ?"""
        if im["sol"] or im["mode"] == "StClimb":
            return True
        s = self.salle
        # la zone que Madeline peut atteindre pendant une action
        dx, dy = 14 + abs(im["vx"]) * 0.25, 12 + abs(im["vy"]) * 0.25
        zone = (im["x"] - dx, im["y"] - 11 - dy, im["x"] + dx, im["y"] + dy)
        if any(case in self.solides for case in self._cases(*zone)):
            return True
        for nom, px, py in im["objets"]:
            large, haut = self.tailles.get(nom, (64, 64))
            if (zone[0] < px * 16 + large + 16 and zone[2] > px * 16 - 16
                    and zone[1] < py * 16 + haut + 16 and zone[3] > py * 16 - 16):
                return True
        return False

    def pieges_de(self, im):
        """Les pieges tels qu'ils sont a cette image : certains pics voyagent sur une plateforme."""
        places = im.get("pics")
        if not places:
            return self.pieges
        if self.pics_depart is None:
            self.pics_depart = [(round(x), round(y)) for x, y in places]
        if len(places) != len(self.pics_depart) or set(self.pics_depart) != set(self.pics):
            return self.pieges
        boites = list(self.fixes)
        for (x, y), depart in zip(places, self.pics_depart):
            dx, dy = x - depart[0], y - depart[1]
            boites += [(g + dx, h + dy, d + dx, b + dy, sens) for g, h, d, b, sens in self.pics[depart]]
        return boites

    def contre_un_mur(self, im):
        """Collee a un mur invisible : en vrai, elle serait sortie de la salle."""
        x, y = round(im["x"]), round(im["y"])
        return any(gauche <= x + 4 and x - 4 <= gauche + large and haut <= y and y - 11 <= haut + long
                   for gauche, haut, large, long in self.murs)

    def mortel(self, im, tolerer_le_mur=False):
        """Pendant l'exploration Madeline est protegee : c'est nous qui reperons les pieges."""
        if self.places_depart is None:
            self.places_depart = im["places"]
        # un objet vient de bouger : une situation nouvelle, que la curiosite doit creuser
        im["bouge"] = im["places"] != self.places_depart
        x, y = round(im["x"]), round(im["y"])
        if not tolerer_le_mur and self.contre_un_mur(im):
            return True
        if y - 11 > self.salle.y + self.salle.h:
            return True
        if "tue" in im and not self.poursuite:      # le jeu a repondu lui-meme
            return im["tue"]
        for gauche, haut, droite, bas, sens in self.pieges_de(im):
            if x + 4 > gauche and x - 4 < droite and y - 2 > haut and y - 11 < bas:
                if sens is None or im["vx"] * sens[0] + im["vy"] * sens[1] >= 0:
                    return True
        return False

    def ecrasee(self, im):
        """A la sortie d'un bloc de reve : dans un mur, elle meurt (sauf si 5 pixels suffisent a la degager)."""
        if im["mode"] != "StDreamDash":
            return False
        x, y = round(im["x"]), round(im["y"])
        fixes = [(o["x"], o["y"], o["width"], o["height"]) for o in self.salle.objets if o["nom"] == "dreamBlock"]
        for bx, by in im["reves"] or [f[:2] for f in fixes]:
            # certains blocs se deplacent : le bloc de la carte le plus proche donne la taille
            _, _, large, haut = min(fixes, key=lambda f: abs(f[0] - bx) + abs(f[1] - by))
            if x + 4 > bx and x - 4 < bx + large and y > by and y - 11 < by + haut:
                return False
        if not self._dans_un_mur(x, y):
            return False
        return all(self._dans_un_mur(x + i * a, y + j * b) for i in range(1, 6) for j in range(1, 6)
                   for a in (-1, 1) for b in (-1, 1))

    def _dans_un_mur(self, x, y):
        # hors de la salle, on ne sait pas : on suppose que c'est libre
        return any(case in self.solides and case not in self.dessus for case in self._cases(x - 4, y - 11, x + 4, y))

    def distance(self, im):
        if im["mode"] == "StRedDash":
            return self._en_bulle_rouge(im)
        if im["mode"] in ("StElan", "StLaunch"):
            return self._lancee(im)
        c, r = int((im["x"] - self.salle.x) // 8), int((im["y"] - 5 - self.salle.y) // 8)
        vol = None
        if im["mode"] == "StStarFly" and self.fins is not None:
            vol = VOL if im["transforme"] else min(VOL, int(im["vol"] / 1.5))
        if im["sol"] or im["mode"] in ("StClimb", "StStarFly"):
            elan = self.saut
        else:
            elan = (5 if im["vy"] < -60 else 3 if im["vy"] < 60 else 2) + (3 if abs(im["vx"]) > 130 else 0)
        proches, peage = [], self.peage if self.fins is not None else 400
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                if vol is not None:
                    temps = (self.fins.get((c + i, r + j, 2)) or [1e9] * (VOL + 1))[vol]
                elif self.fins is not None:
                    temps = self.fins.get((c + i, r + j, (0, 1, 3)[min(im.get("dashs", im["dash"]), self.dashs)]))
                    temps = temps[elan] if temps else 1e9
                else:
                    temps = self.temps.get((c + i, r + j, elan + self.dash * min(im.get("dashs", im["dash"]), self.dashs)), 1e9)
                # La case d'a cote ne compte pas si on n'y entre pas : le dessous d'un bloc friable, une boule de cristal.
                if j < 0 and (c + i, r + j) in self.friables and (c + i, r) not in self.friables:
                    continue
                if (i or j) and (c + i, r + j) in self.coeurs and (c, r) not in self.coeurs:
                    temps += peage
                proches.append(temps + 6 * (abs(i) + abs(j)))
        # (se glisser entre deux boules n'est pas encore les avoir passees)
        return min(min(proches) + peage * ((c, r) in self.coeurs), 2000)

    def _lancee(self, im):
        """L'autre Madeline vient de la lancer (ou va le faire) : elle monte toute seule, et part d'ou elle veut."""
        vy, mieux, n = -330 if im["mode"] == "StElan" else im["vy"], 2000, 0
        ici = {**im, "mode": "StNormal", "vy": 0}
        while True:
            mieux = min(mieux, self.distance(ici) + n)
            vy, n = vy + 7.5 * 4, n + 4
            ici["y"] += vy / 15
            c, r = int((ici["x"] - self.salle.x) // 8), int((ici["y"] - 5 - self.salle.y) // 8)
            if vy >= 0 or (c, r) in self.pleins or not self.libre(c, r):
                return mieux

    def _en_bulle_rouge(self, im):
        """Elle file tout droit, et peut sauter ou dasher quand elle veut : on regarde tout le long du vol."""
        x, y, vx, vy = im["x"], im["y"] - 5, im["vx"] / 60, im["vy"] / 60
        mieux, n = 2000, 0
        while abs(vx) + abs(vy) > 1 and n < 160:
            c, r = int((x - self.salle.x) // 8), int((y - self.salle.y) // 8)
            if n and ((c, r) in self.solides and (c, r) not in self.dessus or not self.libre(c, r)):
                break
            if (c, r) in self.coeurs:       # une boule de poussiere sur la route : elle s'y tuerait
                break
            if self.fins is not None:
                temps = (self.fins.get((c, r, 1)) or [1e9] * (SAUT + 1))[SAUT // 2]
            else:
                temps = self.temps.get((c, r, SAUT // 2 + self.dash), 1e9)
            mieux = min(mieux, temps + n)
            x, y, n = x + vx * 2, y + vy * 2, n + 2
        return mieux

    def atteignable(self, im):
        """Y a-t-il vraiment un chemin depuis la case ou elle se trouve ?"""
        case = int((im["x"] - self.salle.x) // 8), int((im["y"] - 5 - self.salle.y) // 8)
        return (*case, self.plein) in self.temps


class Porteur:
    """La boussole d'une salle ou il faut emmener Theo : aller le chercher, puis l'emmener au but."""

    def __init__(self, sortie):
        s = self.sortie = sortie
        # Theo dans les bras : meme salle, mais sans dash ni escalade.
        self.chemin = Boussole(s.salle, s.buts, s.murs, s.reves, [*s.ouverts, "charge souple" if getattr(s, "rebonds", False) else "charge"])
        self.chemin.barres = s.barres
        self.chemin.affiner()
        self.flots = {}
        self.trappe = s.salle.titre in TRAPPES and tuple(a + b for a, b in zip(TRAPPES[s.salle.titre], (s.salle.x, s.salle.y)))
        self.ascenseur = None
        if s.salle.titre in ASCENSEURS and s.buts != ASCENSEURS[s.salle.titre][-1]:
            bloc = Boussole(s.salle, ASCENSEURS[s.salle.titre][-1], s.murs, s.reves, s.ouverts)
            bloc.rebonds, bloc.barres = getattr(s, "rebonds", False), s.barres
            self.ascenseur = Porteur(bloc)

    def possible(self, im):
        """Theo peut-il aller jusqu'au but, porte par quelqu'un qui n'a que ses jambes ?"""
        x, y = im["theo"]
        return self.chemin.atteignable({**im, "x": x, "y": y, "dash": False, "dashs": 0, "mode": "StNormal", "sol": True})

    def flot(self, x, y):
        """case -> temps pour rejoindre Theo, s'il est en (x, y), sans compter la pesanteur."""
        s = self.sortie
        but = int((x - s.salle.x) // 8), int((y - 5 - s.salle.y) // 8)
        if but not in self.flots:
            temps, bord = {but: 0}, [but]
            while bord:
                suite = []
                for c, r in bord:
                    for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                        p = c + dc, r + dr
                        if p in temps or not s.libre(*p) or (p in s.solides and p not in s.dessus):
                            continue
                        if dc and dr and not (s.libre(c + dc, r) and s.libre(c, r + dr)):
                            continue
                        temps[p] = temps[(c, r)] + 5
                        suite.append(p)
                bord = suite
            self.flots[but] = temps
        return self.flots[but]

    def jusqu_a_theo(self, x, y, theo):
        c, r = int((x - self.sortie.salle.x) // 8), int((y - 5 - self.sortie.salle.y) // 8)
        flot = self.flot(*theo)
        return min((flot.get((c + i, r + j), 1500) for i in (-1, 0, 1) for j in (-1, 0, 1)))

    def de_theo_au_but(self, im):
        tx, ty = im["theo"]
        tenu = porte_theo(im)
        lui = {**im, "x": tx, "y": im["y"] if tenu else ty, "dash": False, "dashs": 0, "mode": "StNormal", "sol": im["sol"] if tenu else True}
        return 1.3 * self.chemin.distance(lui)

    def distance(self, im):
        # Avec Theo dans les bras, impossible de semer un monstre : mieux vaut l'avoir assomme avant.
        danger = 120 if im.get("monstres") and not im.get("sonne") else 0
        if self.ascenseur:
            gauche, droite, haut, passe, _ = ASCENSEURS[self.sortie.salle.titre]
            x, y = im["theo"][0] - self.sortie.salle.x, im["theo"][1] - self.sortie.salle.y
            if x < passe and y > haut:
                if not gauche - 4 <= x < droite or y > haut + 96:
                    return 1000 + self.ascenseur.distance(im)
                # Il est sur le bloc : plus il monte, mieux c'est, et elle ne doit pas s'eloigner.
                return 700 + y + 0.3 * self.jusqu_a_theo(im["x"], im["y"], im["theo"])
        if self.trappe and im["theo"][0] < self.trappe[0] + 8 and any(
                abs(x - self.trappe[0]) < 2 and y > self.trappe[1] - 24 for x, y in im["places"]):
            danger += 70        # la trappe est encore fermee
        if porte_theo(im):
            return danger + self.de_theo_au_but(im)
        return danger + self.jusqu_a_theo(im["x"], im["y"], im["theo"]) + self.de_theo_au_but(im) + 30


class Interrupteurs:
    """Une salle a interrupteurs : ceux qu'on touche en passant, et ceux qu'on enfonce d'un dash.

    Il faut tous les faire avant que la voie soit libre. sortie.boutons : les interrupteurs a dash utiles.
    """

    def __init__(self, sortie):
        salle = sortie.salle
        self.sortie, self.boussoles = sortie, {}
        self.places = [(o["x"], o["y"], None) for o in salle.objets
                       if o["nom"] == "touchSwitch" and not sortie.sans_portail]
        zones = [(x - 8, y - 8, x + 8, y + 8) for x, y, _ in self.places]
        for n in getattr(sortie, "boutons", ()):
            bouton = boutons_de(salle)[n]
            x, y = bouton["x"], bouton["y"]
            # d'ou elle peut dasher dedans : dessous, dessus, ou a cote
            if bouton["nom"] == "dashSwitchV":
                zones.append((x, y + 8, x + 16, y + 24) if bouton.get("ceiling") else (x, y - 16, x + 16, y))
            else:
                zones.append((x + 8, y, x + 24, y + 16) if bouton.get("leftSide") else (x - 16, y, x, y + 16))
            self.places.append((x, y, n))
        self.cases = [[case for case in sortie._cases(*zone) if sortie.libre(*case)] for zone in zones]
        self.apres = {}
        self.catapulte = None
        if salle.titre in CATAPULTES and sortie.fins is not None:
            bloc = Boussole(salle, CATAPULTES[salle.titre], sortie.murs, sortie.reves, sortie.ouverts)
            bloc.rebonds, bloc.barres = getattr(sortie, "rebonds", False), sortie.barres
            self.catapulte = Porteur(bloc)
        self.porteur = Porteur(sortie) if any(o["nom"] == "theoCrystal" for o in salle.objets) and sortie.fins is not None else None

    def vers(self, k, restants):
        """La boussole vers l'interrupteur k, avec les portes que les autres ont deja ouvertes."""
        encore = frozenset(self.places[n][2] for n in restants if self.places[n][2] is not None)
        if (k, encore) not in self.boussoles:
            s = self.sortie
            ouverts = [*s.ouverts, *(f"{s.salle.nom}/porte{p['id']}" for n, p in portes_a_bouton(s.salle)
                                     if n in getattr(s, "boutons", ()) and n not in encore)]
            ouverts = [o for o in ouverts if o not in {f"{s.salle.nom}/porte{p['id']}"
                                                       for n, p in portes_a_bouton(s.salle) if n in encore}]
            boussole = Boussole(s.salle, self.cases[k], s.murs, s.reves, ouverts)
            boussole.barres = s.barres
            boussole.affiner()
            self.boussoles[(k, encore)] = boussole
        return self.boussoles[(k, encore)]

    def reste(self, dernier, restants):
        """Le temps qu'il reste en partant de l'interrupteur qu'on vient de faire."""
        if (dernier, restants) not in self.apres:
            self.apres[(dernier, restants)] = self._mieux(self.sortie, self.cases[dernier]) if not restants else min(
                self._mieux(self.vers(k, restants), self.cases[dernier]) + self.reste(k, restants - {k})
                for k in restants)
        return self.apres[(dernier, restants)]

    @staticmethod
    def _mieux(boussole, cases):
        """En arrivant sur un interrupteur, il reste en general un peu d'elan mais pas le dash."""
        if boussole.fins is None:
            boussole.affiner()
        valeurs = [boussole.fins[(c, r, 0)][SAUT // 2] for c, r in cases if (c, r, 0) in boussole.fins]
        if not boussole.stricte:
            valeurs += [boussole.fins[(c, r, 1)][SAUT] + 30 for c, r in cases if (c, r, 1) in boussole.fins]
        return min(min(valeurs, default=1e9), 3000)

    def toucher(self, im, restants):
        """Les interrupteurs qui restent apres cette image."""
        if not restants:
            return restants
        return frozenset(k for k in restants if not self._fait(im, *self.places[k]))

    @staticmethod
    def _fait(im, x, y, bouton):
        if bouton is not None:      # enfonce, il n'est plus a sa place
            return bool(im["boutons"]) and all(abs(a - x) + abs(b - y) > 4 for a, b in im["boutons"])
        if "allumes" in im:
            return (int(x), int(y)) in im["allumes"]
        if im.get("theo") and abs(im["theo"][0] - x) < 12 and y - 8 < im["theo"][1] < y + 18:
            return True             # Theo les allume aussi
        # zone de contact du jeu : un carre de 16 pixels, contre Madeline (8 de large, 11 de haut)
        return (abs(round(im["x"]) - x) < 12 and round(im["y"]) - 11 < y + 8 and round(im["y"]) > y - 8)

    def _avec_theo(self, im, restants):
        """Les interrupteurs d'abord (elle seule), puis Theo, puis la sortie."""
        if not restants:
            return self.porteur.distance(im)
        if self.catapulte:
            x, y = im["theo"][0] - self.sortie.salle.x, im["theo"][1] - self.sortie.salle.y
            if x // 8 in {c for c, _ in self.catapulte.sortie.buts} and not porte_theo(im):
                return 640 + y      # pret a partir ; plus il est haut, mieux c'est
            return 850 + self.catapulte.distance(im)
        salle, fin = self.sortie.salle, self.porteur.de_theo_au_but(im) + 30
        def ensuite(k, encore):
            if not encore:
                x, y, _ = self.places[k]
                return self.porteur.jusqu_a_theo(x + 8, y, im["theo"]) + fin
            return min(self._mieux(self.vers(j, encore), self.cases[k]) + ensuite(j, encore - {j}) for j in encore)
        return min(self.vers(k, restants).distance(im) + ensuite(k, restants - {k}) for k in restants)

    def _avec_leurre(self, im, restants, k, leurre):
        """Ce qui compte, c'est la distance du monstre a sa cible, et que Madeline soit au bon endroit pour l'attirer."""
        x, y, _ = self.places[k]
        loin = min((math.hypot(a - x, b - y) for a, b in im.get("betes") or ()), default=300)
        appat = math.hypot(im["x"] - self.sortie.salle.x - leurre["appat"][0], im["y"] - self.sortie.salle.y - leurre["appat"][1])
        autres = restants - {k}
        apres = min((self.vers(n, frozenset(range(len(self.places)))).distance(im) for n in autres), default=0)
        return 700 + 1.5 * loin + (500 + apres if autres else 0.5 * max(appat - 16, 0))

    def distance(self, im, restants):
        leurre = LEURRES.get(self.sortie.salle.titre)
        if leurre:
            coin = self.sortie.salle.x, self.sortie.salle.y
            k = next((k for k, (x, y, _) in enumerate(self.places) if (x - coin[0], y - coin[1]) == leurre["cible"]), None)
            casse = "bloc" in leurre and (leurre["bloc"][0] + coin[0], leurre["bloc"][1] + coin[1]) in im.get("allumes", ())
            if k in restants and not casse:
                return self._avec_leurre(im, restants, k, leurre)
        if self.porteur and im.get("theo"):
            return self._avec_theo(im, restants)
        d = self.sortie.distance(im) if not restants else min(
            self.vers(k, restants).distance(im) + self.reste(k, restants - {k}) for k in restants)
        # Sans sa monture, elle n'ira pas loin (sauf pour le dernier bond).
        return d + 800 if self.sortie.monture and d > 150 and not pres_de_la_monture(im) else d


class Duel(Interrupteurs):
    """Le combat du chapitre 6 : il faut toucher l'autre Madeline a chacune de ses places, dans l'ordre.

    A chaque fois elle repousse Madeline et file a la place suivante. La derniere est hors de la salle : en y
    allant, elle casse le mur qui bouchait la sortie.
    """

    def __init__(self, sortie):
        salle = sortie.salle
        adversaire = next(o for o in salle.objets if o["nom"] == "finalBoss")
        lieux = [(adversaire["x"], adversaire["y"])] + [(e["x"] + salle.x, e["y"] + salle.y) for e in adversaire["enfants"]]
        if adversaire.get("startHit"):
            lieux = lieux[1:]       # elle quitte sa premiere place des le debut
        self.sortie, self.boussoles, self.apres = sortie, {}, {}
        self.places = [(x, y, None) for x, y in lieux if salle.contient(x, y)]
        self.cases = [[case for case in sortie._cases(x - 14, y - 20, x + 14, y + 8) if sortie.libre(*case)]
                      for x, y, _ in self.places]
        self.catapulte = self.porteur = None

    def reste(self, dernier, restants):
        if (dernier, restants) not in self.apres:
            suivante = min(restants, default=None)
            self.apres[(dernier, restants)] = 40 + (
                self._mieux(self.sortie, self.cases[dernier]) if suivante is None else
                self._mieux(self.vers(suivante, restants), self.cases[dernier]) + self.reste(suivante, restants - {suivante}))
        return self.apres[(dernier, restants)]

    def toucher(self, im, restants):
        if restants and im["mode"] == "StAttract":      # elle est attiree contre elle : c'est touche
            k = min(restants)
            x, y = im.get("rivale") or self.places[k][:2]       # (deux de ses places peuvent etre voisines)
            if math.hypot(x - self.places[k][0], y - self.places[k][1]) < 30 and math.hypot(im["x"] - x, im["y"] - y) < 70:
                return restants - {k}
        return restants

    def distance(self, im, restants):
        if not restants:
            return self.sortie.distance(im)
        k = min(restants)
        return self.vers(k, restants).distance(im) + self.reste(k, restants - {k})


class Lancers(Interrupteurs):
    """Le chapitre 7 : l'autre Madeline la lance en l'air, puis file a sa place suivante. Il faut la rattraper a chacune,
    dans l'ordre ; de la derniere, elle l'envoie dans la salle d'apres."""

    def __init__(self, sortie):
        salle = sortie.salle
        lanceuse = next(o for o in salle.objets if o["nom"] == "badelineBoost")
        self.sortie, self.boussoles, self.apres = sortie, {}, {}
        self.places = [(x, y, None) for x, y in lieux_des_elans(salle, lanceuse)]
        self.cases = [[case for case in sortie._cases(x - 14, y - 12, x + 14, y + 14) if sortie.libre(*case)]
                      for x, y, _ in self.places]
        self.catapulte = self.porteur = None

    def vers(self, k, restants):
        if k not in self.boussoles:
            s = self.sortie
            boussole = Boussole(s.salle, self.cases[k], s.murs, s.reves, [*s.ouverts, "elan-1"])
            boussole.barres = s.barres
            boussole.affiner()
            self.boussoles[k] = boussole
        return self.boussoles[k]

    def reste(self, k, restants):
        """Le temps qu'il reste au moment ou elle est lancee de la place k."""
        if k not in self.apres:
            x, y, _ = self.places[k]
            lancee = {"x": x, "y": y, "vx": 0, "vy": -330, "mode": "StElan", "sol": False, "dash": True, "dashs": 1}
            self.apres[k] = 0 if k + 1 == len(self.places) else 20 + self.vers(k + 1, None).distance(lancee) + self.reste(k + 1, None)
        return self.apres[k]

    def toucher(self, im, restants):
        if im.get("lancers") is None:
            return restants
        return frozenset(range(len(self.places) - im["lancers"], len(self.places)))

    def distance(self, im, restants):
        if not restants:
            return 0
        k = min(restants)
        return self.vers(k, None).distance(im) + self.reste(k, None)


class Belier(Interrupteurs):
    """Kevin (le gros bloc a visage) : frappe d'un dash, il charge vers Madeline jusqu'au premier mur.

    Il sert de belier (il casse des murs qu'elle ne peut pas casser) et de radeau (elle s'accroche a lui).
    Un "coup" = (numero de Kevin, colonne, ligne, sens). On cherche la suite de coups la plus courte qui mene a la sortie.
    """
    LOIN = 1990

    def __init__(self, sortie, depart):
        self.sortie, self.boussoles, self.apres, self.portees = sortie, {}, {}, {}
        self.catapulte = self.porteur = None
        self.blocs = {o["id"]: o for o in sortie.salle.objets if o["nom"] == "crushBlock"}
        self.murs = {o["id"]: sortie._cases(o["x"], o["y"], o["x"] + o["width"], o["y"] + o["height"])
                     for o in sortie.salle.objets if o["nom"] == "dashBlock" and not o.get("canDash", True)
                     or o["nom"] == "fallingBlock" and self.blocs}
        # Les blocs suspendus arretent Kevin ; ils tombent des que Madeline s'y pose ou s'y accroche.
        self.suspendus = {o["id"]: o for o in sortie.salle.objets if o["nom"] == "fallingBlock"}
        self.coups, situation = self._plan_garde(depart)
        self.fin = self._vers(sortie.buts, situation)      # la sortie, une fois tous les coups donnes
        self.places = [(sortie.salle.x + 8 * g, sortie.salle.y + 8 * h, None) for _, g, h, *_ in self.coups]
        self.cases = [cases for *_, cases, _ in self.coups]

    def _vers(self, cases, situation):
        """La boussole vers ces cases. situation = (places des Kevin, murs encore debout, charge en cours)."""
        cle = frozenset(cases), situation
        if cle not in self.boussoles:
            s, (places, debout, charge) = self.sortie, situation
            boussole = Boussole(s.salle, cases, s.murs, s.reves, [
                *s.ouverts, *(f"mur{n}" for n in debout), *(f"kevin{n}:{g},{h}" for n, (g, h) in places),
                *("charge%d:%d,%d,%d,%d,%d" % c for c in charge)])
            boussole.barres = s.barres
            boussole.affiner()
            self.boussoles[cle] = boussole
        return self.boussoles[cle]

    def _course(self, numero, g, h, sx, sy, debout):
        """La course de ce Kevin, arretee par les blocs suspendus encore en place."""
        self.sortie.suspendus = {case for n in self.suspendus if n in debout for case in self.murs[n]}
        return self.sortie.course(self.blocs[numero], g, h, sx, sy)

    def rafraichir(self):
        """Un passage vient d'etre barre (la recherche y calait) : on refait les calculs des boussoles utiles."""
        for boussole in {id(b): b for b in [self.fin, *(self.vers(k, None) for k in range(len(self.coups)))]}.values():
            boussole.affiner()
        self.apres = {}

    def _plan_garde(self, depart):
        """Le plan, relu s'il a deja ete calcule pour la meme salle et le meme depart (c'est long)."""
        s = self.sortie
        cle = (s.salle.nom, int(s.salle.x), int(s.salle.y), int(depart["x"]) // 8, int(depart["y"]) // 8, sorted(map(list, s.buts)), sorted(s.murs),
               sorted(s.barres.items()), VIDES, sorted(s.ouverts), s.forcer, inspect.getsource(Belier), inspect.getsource(Boussole))
        chemin = os.path.join(DOSSIER, "essais", f"plan_{s.salle.nom}_{hashlib.md5(repr(cle).encode()).hexdigest()[:10]}.pickle")
        if os.path.exists(chemin):
            with open(chemin, "rb") as fichier:
                return pickle.load(fichier)
        plan = self._plan(depart)
        with open(chemin, "wb") as fichier:
            pickle.dump(plan, fichier)
        return plan

    def _plan(self, depart):
        """[(numero, colonne, ligne, sens, d'ou frapper, situation avant le coup), ...], situation a la fin"""
        s = self.sortie
        debut = (tuple((n, (int(k["x"] - s.salle.x) // 8, int(k["y"] - s.salle.y) // 8)) for n, k in self.blocs.items()),
                 frozenset(self.murs), ())
        sans = self._vers(s.buts, debut).distance(depart)       # il y a peut-etre un chemin sans rien frapper
        if s.forcer:            # (ce chemin-la, la recherche y a deja cale)
            sans = 1e9
        if sans < s.distance(depart) + 120:
            return [], debut
        file, compte = [(0, 0, debut, [])], 0
        mieux, limite, vues = (sans, [], debut), time.time() + 240, {debut: 0}
        while file and time.time() < limite:
            t, _, situation, coups = heapq.heappop(file)
            if t >= mieux[0]:
                break
            if t > vues[situation]:
                continue
            places, debout, _ = situation
            for numero, (g, h) in places:
                bloc = self.blocs[numero]
                large, haut = int(bloc["width"]) // 8, int(bloc["height"]) // 8
                for sx, sy in s.sens_de(bloc):
                    n = self._course(numero, g, h, sx, sy, debout)
                    if not n:
                        continue
                    if sx:
                        face = {(g + large if sx > 0 else g - 1, r) for r in range(h, h + haut)}
                    else:
                        face = {(c, r) for c in range(g, g + large) for r in ([h - 1] if sy < 0 else [h + haut, h + haut + 1])}
                    face = [case for case in face if s.salle.libre(*case)]
                    if not face:
                        continue
                    boussole = self._vers(face, situation)
                    d = boussole.distance(depart) if not coups else self._mieux(boussole, coups[-1][4])
                    if d >= self.LOIN or t + d + 60 >= mieux[0]:
                        continue
                    passage = {(g + sx * m + i, h + sy * m + j) for m in range(1, n + 1) for i in range(large) for j in range(haut)}
                    encore = frozenset(m for m in debout if not self.murs[m] & passage)
                    suite = [*coups, (numero, g, h, (sx, sy), face, situation)]
                    arrivee, emmenee = (g + sx * n, h + sy * n), ((numero, g, h, sx, sy, n),)
                    suites = [(0, arrivee, encore, emmenee)] + [(a, ou, encore, ()) for a, ou in s.au_retour(bloc, g, h, sx, sy, n)]
                    devant = {(g + sx * (n + 1) + i, h + sy * (n + 1) + j) for i in range(large) for j in range(haut)}
                    if any(k in encore and self.murs[k] & devant for k in self.suspendus):  # elle fera tomber ce qui l'arrete
                        suites.append((60, arrivee, frozenset(k for k in encore if k not in self.suspendus or not self.murs[k] & devant),
                                       emmenee))
                    for attente, ou, encore, charge in suites:
                        ensuite = tuple((k, ou if k == numero else o) for k, o in places), encore, charge
                        total = t + d + 60 + attente
                        fin = 1e9 if attente else self._mieux(self._vers(s.buts, ensuite), face)
                        if fin < self.LOIN and total + fin < mieux[0]:
                            mieux = total + fin, suite, ensuite
                        if len(suite) < (7 if len(self.blocs) == 1 else 4) and total < vues.get(ensuite, 1e9):
                            vues[ensuite] = total
                            compte += 1
                            heapq.heappush(file, (total, compte, ensuite, suite))
        if mieux[1]:
            print("  coups a donner a Kevin : " + ", ".join(
                f"en ({g}, {h}) pour qu'il parte {({(1, 0): 'a droite', (-1, 0): 'a gauche', (0, 1): 'en bas', (0, -1): 'en haut'})[sens]}"
                for _, g, h, sens, *_ in mieux[1]), flush=True)
        elif sans >= self.LOIN:
            print("  (aucun coup de Kevin n'ouvre la voie : je fais sans)", flush=True)
            return [], ((), frozenset(), ())
        return mieux[1:]

    def vers(self, k, restants):
        return self._vers(self.cases[k], self.coups[k][5])

    def reste(self, dernier, restants):
        if (dernier, restants) not in self.apres:
            suivant = min(restants, default=None)
            self.apres[(dernier, restants)] = 40 + (
                self._mieux(self.fin, self.cases[dernier]) if suivant is None else
                self._mieux(self.vers(suivant, restants), self.cases[dernier]) + self.reste(suivant, restants - {suivant}))
        return self.apres[(dernier, restants)]

    def toucher(self, im, restants):
        if not restants or not im.get("charge"):
            return restants
        numero, g, h, sens, _, situation = self.coups[min(restants)]
        # Un bloc suspendu l'arreterait : il doit deja etre tombe.
        for n, bloc in self.suspendus.items():
            if n not in situation[1] and any(nom == "FallingBlock" and abs(16 * px - bloc["x"]) < 24 and 16 * py < bloc["y"] + 40
                                             for nom, px, py in im["objets"]):
                return restants
        if im["charge"] == sens and any(self._ira_assez_loin(numero, g, h, sens, x, y) for x, y in im["kevins"]):
            return restants - {min(restants)}
        return restants

    def _ira_assez_loin(self, numero, g, h, sens, x, y):
        """Frappe ici, un peu a cote de la place prevue, Kevin ira-t-il a peu pres aussi loin ?"""
        x, y = (x - self.sortie.salle.x) / 8, (y - self.sortie.salle.y) / 8
        if abs(x - g) + abs(y - h) > 8:
            return False
        debout = self.coups[[c[:4] for c in self.coups].index((numero, g, h, sens))][5][1]
        cle = numero, sens, math.floor(x + 0.05), math.ceil(x - 0.05), math.floor(y + 0.05), math.ceil(y - 0.05)
        if cle not in self.portees:
            fin = [g * abs(sens[0]) + h * abs(sens[1]) + sum(sens) * self._course(numero, g, h, *sens, debout)]
            fin += [a * abs(sens[0]) + b * abs(sens[1]) + sum(sens) * self._course(numero, a, b, *sens, debout)
                    for a in {cle[2], cle[3]} for b in {cle[4], cle[5]}]
            self.portees[cle] = all(sum(sens) * (f - fin[0]) >= -2 for f in fin)
        return self.portees[cle]

    def distance(self, im, restants):
        if not restants:
            return self.fin.distance(im)
        k = min(restants)
        return self.vers(k, restants).distance(im) + self.reste(k, restants - {k})


def objectifs(boussole, depart=None, suite=False):
    """Ce qu'il faut faire dans la salle avant de sortir."""
    objets = boussole.salle.objets
    if any(o["nom"] == "finalBoss" for o in objets):
        return Duel(boussole)
    if (any(o["nom"] == "badelineBoost" for o in objets) and boussole.elan is None and boussole.fins is not None
            and not getattr(boussole, "sans_lancer", False)):
        return Lancers(boussole)
    if depart and any(o["nom"] == "crushBlock" for o in objets):
        ici, barres = (int(depart["x"]) // 8, int(depart["y"]) // 8), sum(boussole.barres.values())
        avant = getattr(boussole, "belier", (None, 0, None))
        if avant[2] is None or (avant[0] != ici and not suite):     # (suite : on repart d'un relais, meme plan)
            boussole.belier = ici, barres, Belier(boussole, depart)     # (un peu long a preparer : on le garde)
        elif avant[1] != barres:
            avant[2].rafraichir()
            boussole.belier = avant[0], barres, avant[2]
        return boussole.belier[2]
    return Interrupteurs(boussole)


class Doubles:
    """Les doubles malefiques refont le chemin de Madeline, avec 1,55 s de retard (puis +0,4 s chacun).

    Pendant l'exploration ils ne lui font rien : on calcule nous-memes ou ils seraient.
    """
    RETARD, ECART, MARGE = 93, 24, 1

    def __init__(self, salle, actifs):
        self.nombre = sum(o["nom"] == "darkChaser" for o in salle.objets) if actifs else 0

    def touche(self, trace):
        x, y = trace[-1]
        for k in range(self.nombre):
            n = len(trace) - 1 - self.RETARD - self.ECART * k
            if n < 0:
                return False
            px, py = trace[n]
            if (abs(px - x) < 7 + self.MARGE and py - 7 - self.MARGE < y - 2 and py - 1 + self.MARGE > y - 11):
                return True
        return False


# ---------- La recherche ----------

def duree(mouvements):
    return sum(image for image, _ in mouvements)


def couper(mouvements, n):
    """Garde seulement les n premieres images."""
    garde = []
    for image, touches in mouvements:
        if n <= 0:
            break
        garde.append((min(image, n), touches))
        n -= image
    return garde


def touches_changees(action):
    """[(image, touche, enfoncee ?), ...] : les moments ou une touche change."""
    liste, image, avant = [], 0, set()
    for combien, touches in action:
        liste += [(image, t, True) for t in touches if t not in avant] + [(image, t, False) for t in avant - set(touches)]
        avant, image = set(touches), image + combien
    return liste


def adapter(action, dernieres):
    """Change J en K (ou X en C) si la touche etait deja enfoncee juste avant."""
    echange = {t: JUMELLES[t] for t in action[0][1] if t in JUMELLES and t in dernieres}
    return [(image, [echange.get(t, t) for t in touches]) for image, touches in action]


def resume(im):
    """Deux situations presque identiques ont le meme resume : une seule suffit."""
    return (int(im["x"] // 8), int(im["y"] // 8), round(im["vx"] / 120), round(im["vy"] / 120),
            im["dash"], im["dashs"], im["lancers"], im["mode"], im["vol"] // 20, im["objets"], im.get("noyau"), im["restants"], im.get("monstres"), im.get("sonne"), im.get("ondes"), im.get("charge"), im.get("allumes"),
            im.get("theo") and (int(im["theo"][0] // 8), int(im["theo"][1] // 8), porte_theo(im)))


def porte_theo(im):
    """Porte-t-elle Theo ? Il est alors juste au-dessus d'elle."""
    return bool(im.get("theo")) and abs(im["theo"][0] - im["x"]) < 1.5 and 6 < im["y"] - im["theo"][1] < 20


def note(chemin, im, distance):
    """Plus la note est basse, plus la situation est prometteuse."""
    return duree(chemin) + 1.6 * distance


class Reserve:
    """Les situations a developper. On en sort trois sortes, a tour de role :

    1. la plus prometteuse ;
    2. une situation prise dans l'endroit le moins explore ;
    3. pareil, mais en comptant aussi l'etat des plateformes (les faire bouger ouvre des chemins).

    Et une fois sur quatre, la suite d'un trajet sur un bloc volant : lent, il passerait sinon apres tout.
    """

    def __init__(self):
        self.meilleures, self.faites, self.tour = [], set(), 0
        self.endroits = ({}, {})    # endroit -> ses situations, sans puis avec les plateformes
        self.tirages = ({}, {})     # endroit -> combien de fois on y est deja alle
        self.montures, self.trajets = {}, {}    # pareil autour du bloc volant : debout, accrochee ou en l'air

    def ajouter(self, note, numero, chemin, im):
        element = (note, numero, chemin, im)
        heapq.heappush(self.meilleures, element)
        lieu = (int(im["x"] // 32), int(im["y"] // 32), im["dashs"], im["mode"], im["restants"])
        for sorte, cle in enumerate((lieu, (lieu, im["objets"], im["bouge"]))):
            heapq.heappush(self.endroits[sorte].setdefault(cle, []), element)
            self.tirages[sorte].setdefault(cle, 0)
        bloc = bloc_proche(im)
        if bloc:
            place = (bloc, im["mode"], im["sol"])
            heapq.heappush(self.montures.setdefault(place, []), element)
            self.trajets.setdefault(place, 0)

    def en_attente(self):
        return [e for e in self.meilleures if e[1] not in self.faites]

    def _sortir(self, tas):
        while tas:
            element = heapq.heappop(tas)
            if element[1] not in self.faites:
                self.faites.add(element[1])
                return element
        return None

    def sortir(self):
        self.tour += 1
        if self.montures and self.tour % 4 == 0:
            place = min(self.montures, key=lambda c: (self.trajets[c], self.montures[c][0][0]))
            element = self._sortir(self.montures[place])
            if not self.montures[place]:
                del self.montures[place]
            if element:
                self.trajets[place] += 1
                return element
        if self.tour % 3 == 0:
            return self._sortir(self.meilleures)
        endroits, tirages = self.endroits[self.tour % 3 - 1], self.tirages[self.tour % 3 - 1]
        while endroits:
            cle = min(endroits, key=lambda c: (tirages[c], endroits[c][0][0]))
            element = self._sortir(endroits[cle])
            if not endroits[cle]:
                del endroits[cle]
            if element:
                tirages[cle] += 1
                return element
        return self._sortir(self.meilleures)


def le_long(equipe, debut, avant, chemin, depart, boussole, interrupteurs, tout, suivis):
    """La situation a chaque image de ce chemin (avec les interrupteurs qu'il reste a faire), ou None."""
    trajet = equipe.jeux[0].explorer(debut, avant, depart["salle"], [(chemin, [[(1, [])]])], tout,
                                     boussole.murs, suivis)[0][0]
    if trajet is None:
        return None
    trace, restants, precedente = list(depart["trace"]), depart["restants"], depart
    situations = []
    for im in trajet:
        if im["temps"] != precedente["temps"]:
            trace.append((im["x"], im["y"]))
        restants = interrupteurs.toucher(im, restants)
        situations.append({**im, "restants": restants, "trace": list(trace)})
        precedente = im
    return situations


def point_d_appui(equipe, debut, avant, chemin, depart, boussole, interrupteurs, tout, suivis):
    """Dans une grande salle : ou s'arreter le long d'un bon chemin pour repartir de la.

    On revient un peu avant le bout (elle pourrait y etre condamnee), a un moment ou elle est libre
    de ses mouvements. Renvoie (chemin raccourci, situation) ou None.
    """
    situations = le_long(equipe, debut, avant, chemin, depart, boussole, interrupteurs, tout, suivis)
    if situations is None:
        return None
    bon, fin = None, 0
    for n, (duree_coup, _) in enumerate(chemin):
        fin += duree_coup
        if fin > len(situations) - 80:
            break
        if situations[fin - 1]["mode"] == "StNormal" and situations[fin - 1]["temps"] != situations[fin - 2]["temps"]:
            bon = chemin[:n + 1], situations[fin - 1]
    return bon


def continuer_l_amorce(equipe, debut, avant, chemin, depart, boussole, gagne, **options):
    """Le debut de la salle a ete ecrit a la main : la recherche ne fait que la suite."""
    depart = {**depart, "objets": (), "trace": list(options.pop("trace", ()))}
    interrupteurs = objectifs(boussole, depart)
    depart["restants"] = frozenset(range(len(interrupteurs.places)))
    situations = le_long(equipe, debut, avant, chemin, depart, boussole, interrupteurs, True, [])
    if situations is None:
        print("  l'amorce ne marche pas ici", flush=True)
        return None
    vue = situations[-1]
    print(f"  amorce de {duree(chemin)} images : je continue de x={vue['x']:.0f}, y={vue['y']:.0f}", flush=True)
    suite = chercher(equipe, debut, avant + chemin, vue, boussole, gagne, trace=vue["trace"], **options)
    return suite and chemin + suite


def garder_le_relais(salle, mouvements, vue):
    """Note chaque relais dans un fichier : si on relance le bot, il repartira du dernier."""
    with open(os.path.join(DOSSIER, "essais", f"relais_{salle}.json"), "w") as fichier:
        json.dump([mouvements, {**vue, "restants": sorted(vue["restants"])}], fichier, default=list)


def dernier_relais(salle, avant):
    """(la suite des mouvements apres `avant`, la situation), si un relais prolonge bien ce trajet."""
    chemin = os.path.join(DOSSIER, "essais", f"relais_{salle}.json")
    if not os.path.exists(chemin):
        return None
    with open(chemin) as fichier:
        mouvements, vue = json.load(fichier)
    mouvements = [(n, touches) for n, touches in mouvements]
    if [(n, list(t)) for n, t in avant] != [(n, list(t)) for n, t in mouvements[:len(avant)]]:
        return None
    vue["objets"] = tuple(tuple(o) for o in vue["objets"])
    return mouvements[len(avant):], {**vue, "restants": frozenset(vue["restants"])}


def chercher(equipe, debut, avant, depart, boussole, gagne, verifier=None, trace=(), doubles=False, secondes=300, paliers=5):
    """Developpe toujours les situations les plus prometteuses, jusqu'a gagner.

    trace : les positions de Madeline depuis son entree dans la salle (pour les doubles).
    secondes : combien de temps continuer sans se rapprocher de la sortie.
    paliers : quand la recherche cale, repartir d'une plateforme atteinte (et ainsi de suite, `paliers` fois).
    """
    reserve = Reserve()
    interrupteurs = objectifs(boussole, {"objets": (), **depart}, "restants" in depart)
    poursuivants = Doubles(boussole.salle, doubles)
    # Un interrupteur au sol s'enfonce en dashant vers le bas.
    au_sol = any(o["nom"] == "dashSwitchV" and not o.get("ceiling") for o in boussole.salle.objets)
    portee = any(o["nom"] == "badelineBoost" for o in boussole.salle.objets)    # l'autre Madeline la lance en l'air
    frappes = isinstance(interrupteurs, Belier)     # (dasher vers le bas, debout sur Kevin, le fait monter)
    # Pareil pour un plancher a casser.
    planchers = any(o["nom"] == "dashBlock" and o.get("canDash", True) and o["width"] > o["height"] for o in boussole.salle.objets)
    actions = ACTIONS + (PLONGER if boussole.reves or frappes or planchers or (au_sol and getattr(boussole, "boutons", ())) else [])
    cassables = {(int(o["x"]), int(o["y"])) for o in boussole.salle.objets if o["nom"] == "dashBlock" and o.get("canDash", True)}
    blocs_volants = any(o["nom"] == "moveBlock" and o.get("canSteer") for o in boussole.salle.objets)
    monture = boussole.monture
    # A peine entree, elle touche encore la porte : on lui laisse le temps de s'en eloigner.
    colle = "x" in depart and boussole.contre_un_mur(depart)
    d_depart = interrupteurs.distance({"objets": (), **depart}, depart.get("restants", frozenset(range(len(interrupteurs.places)))))
    depart = {**depart, "objets": (), "bouge": False, "trace": list(trace),
              "restants": depart.get("restants", frozenset(range(len(interrupteurs.places))))}
    reserve.ajouter(0, 0, [], depart)
    vus, essais, record, t0 = {(resume(depart), 0)}, 0, 1e9, time.time()
    progres, meilleur, places_du_bloc = t0, [], set()
    posees, essayees, pause = {}, set(), t0     # les plateformes ou elle s'est posee, avec son dash
    niveau, touches_a, touchees = len(depart["restants"]), 0, []    # interrupteurs restants ; ceux qu'on vient de faire
    belier, reprises = isinstance(interrupteurs, Belier), {}
    # Poursuivie par Oshiro, la meme place n'a pas la meme valeur une demi-seconde plus tard.
    # (contre l'autre Madeline non plus : ses tirs et ses rayons vont et viennent)
    rythme = 30 if any(o["nom"] in ("friendlyGhost", "finalBoss") for o in boussole.salle.objets) else 0
    recul = 150 if rythme else 250
    # Les boules de feu tournent sans arret : la meme place n'est pas la meme situation un peu plus tard.
    if any(o["nom"] == "fireBall" for o in boussole.salle.objets):
        rythme = rythme or 20
    # Les blocs musicaux changent toutes les 80 images : ce qui compte est l'endroit ou l'on en est de la mesure.
    mesure = any(o["nom"] == "cassetteBlock" for o in boussole.salle.objets)
    # Les araignees qui tournent autour d'un pilier font un tour en 108 images.
    tour = any(o["nom"] == "rotateSpinner" for o in boussole.salle.objets)
    appui_des = interrupteurs.distance(depart, depart["restants"]) - recul
    a_refaire, dernier, attendu, derives, echecs = [], time.time(), {}, 0, 0
    tout = any(objet["nom"] in MOBILES for objet in boussole.salle.objets)
    suivis = sorted({SUIVIS[o["nom"]] for o in boussole.salle.objets if o["nom"] in SUIVIS})
    if suivis and any(o["nom"].startswith("spikes") for o in boussole.salle.objets):
        suivis.append("Spikes")
    if any(o["nom"] == "dreamBlock" and o["enfants"] for o in boussole.salle.objets):
        suivis.append("DreamBlock")
    secondes *= lenteur(equipe)
    while time.time() - progres < secondes:
        # Un interrupteur de plus est fait : dix secondes pour trouver la meilleure facon, puis on repart de la.
        if touchees and time.time() - touches_a > 10:
            _, _, base, vue = min(touchees, key=lambda x: x[:2])
            touchees = []
            reprises[niveau] = reprises.get(niveau, 0) + 1
            print(f"  interrupteur fait : je repars de x={vue['x']:.0f}, y={vue['y']:.0f}, apres {duree(base)} images"
                  f" (encore {niveau} a faire)", flush=True)
            with open(os.path.join(DOSSIER, "essais", f"interrupteurs_{boussole.salle.nom}_{niveau}.json"), "w") as fichier:
                json.dump([debut, avant + base], fichier)       # pour verifier apres coup
            suite = chercher(equipe, debut, avant + base, vue, boussole, gagne, verifier,
                             vue["trace"], doubles, 90, paliers)
            if suite:
                return base + suite
            progres = time.time()
        # Grande salle, et on a bien avance : on repart de la, avec cette recherche en secours.
        if record < appui_des and duree(meilleur) > recul:
            appui_des = record - 150
            base = point_d_appui(equipe, debut, avant, meilleur, depart, boussole, interrupteurs, tout, suivis)
            if base:
                print(f"  point d'appui apres {duree(base[0])} images (x={base[1]['x']:.0f}, y={base[1]['y']:.0f})", flush=True)
                suite = chercher(equipe, debut, avant + base[0], base[1], boussole, gagne, verifier,
                                 base[1]["trace"], doubles, 90, paliers - 1)
                if suite:
                    return base[0] + suite
                progres = time.time()
        # Sur sa monture : des qu'elle a avance debout sur le bloc, on repart de la. C'est une course de relais.
        if monture and time.time() - pause > 8:
            libres = [cle for cle in posees if cle not in essayees and posees[cle][0] < d_depart - 50]
            if libres and paliers and len(essayees) < 5:
                cle = min(libres, key=lambda k: (len(k[2]), posees[k][0]))
                essayees.add(cle)
                d, base, vue = posees[cle]
                print(f"  relais : bloc en {cle[0] * 64 - boussole.salle.x:.0f}, x={vue['x'] - boussole.salle.x:.0f}, "
                      f"y={vue['y'] - boussole.salle.y:.0f}, encore ~{d:.0f} images, {len(vue['restants'])} interrupteur(s)", flush=True)
                garder_le_relais(boussole.salle.nom, avant + base, vue)
                suite = chercher(equipe, debut, avant + base, vue, boussole, gagne, verifier,
                                 vue["trace"], doubles, 25, paliers - 1)
                if suite:
                    return base + suite
                progres = max(progres, time.time() - 12)
            pause = time.time()
        # On cale : on repart de la plateforme la plus proche de la sortie qu'on n'a pas encore essayee.
        if paliers and not monture and time.time() - max(progres, pause) > 25:
            libres = [cle for cle in posees if cle not in essayees]
            if libres:
                cle = min(libres, key=lambda k: (len(k[2]), posees[k][0]))
                essayees.add(cle)
                _, base, vue = posees[cle]
                print(f"  je cale : je repars de x={vue['x']:.0f}, y={vue['y']:.0f}, apres {duree(base)} images", flush=True)
                with open(os.path.join(DOSSIER, "essais", f"relais_{boussole.salle.nom}_{vue['x']:.0f}_{vue['y']:.0f}.json"), "w") as fichier:
                    json.dump([debut, avant + base], fichier)       # pour regarder apres coup
                suite = chercher(equipe, debut, avant + base, vue, boussole, gagne, verifier,
                                 vue["trace"], doubles, 40, paliers - 1)
                if suite:
                    return base + suite
                if len(essayees) < (6 if secondes > 100 else 3):
                    progres += time.time() - pause
            pause = time.time()
        # Chaque fenetre recoit quelques situations a developper.
        groupes, a_refaire = a_refaire, []
        while len(groupes) < 4 * len(equipe.jeux):
            element = reserve.sortir()
            if element is None:
                break
            _, _, chemin, im = element
            # Sans dash, inutile de dasher ; loin de tout, inutile de sauter ou de s'accrocher.
            appui = boussole.pres_d_un_appui(im)
            possibles = [action for action in actions if (im["dash"] or "X" not in action[0][1])
                         and (appui or not {"J", "G"} & set(action[0][1]))]
            if appui and not im["sol"]:
                possibles += SAUTS_NEUTRES
            if im["sol"] and im["dash"]:
                possibles += SAUTS_GLISSES + (SAUTS_RETOURNES if boussole.salle.titre in SURVOLS else [])
            if blocs_volants and bloc_proche(im) and (im["sol"] or im["mode"] == "StClimb"):
                possibles = possibles + CONDUIRE.get(im["mode"], [])
            if im["mode"] == "StClimb" and boussole.traines:
                possibles = possibles + [[(30, ["G"])]]
            if im["mode"] == "StSwim":
                # (dans l'eau, le dash revient tout seul ; les sauts ne servent qu'a la surface)
                possibles = [a for a in possibles if a not in PLONGER] + EN_VOL + PLONGER * im["dash"]
            if im["mode"] == "StDreamDash":
                possibles = DANS_UN_REVE
            if im["mode"] == "StBoost":
                possibles = DANS_UNE_BULLE
            if im["mode"] == "StStarFly":
                possibles = SE_TRANSFORMER if im["transforme"] else EN_VOL + SORTIR_DU_VOL + (AU_BORD * appui)
            if im["mode"] == "StRedDash":
                possibles = DANS_UNE_ROUGE
            if im["mode"] == "StAttract":
                possibles = ATTIREE
            if im["mode"] == "StElan":          # l'autre Madeline la tient : rien a faire qu'attendre le depart
                possibles = [[(24, [])], [(24, ["R"])], [(24, ["L"])]]
            if im.get("theo"):
                if porte_theo(im):
                    possibles = AVEC_THEO
                elif abs(im["theo"][0] - im["x"]) < 40 and abs(im["theo"][1] - im["y"]) < 40:
                    possibles = possibles + PRENDRE_THEO
            possibles = possibles + getattr(boussole, "conseils", lambda im: [])(im)     # (les gestes d'un trace connu)
            suites = [adapter(action, (chemin or avant)[-1][1]) for action in possibles]
            groupes.append((chemin, suites))
            attendu[id(chemin)] = im
        if not groupes:
            break
        paquets = [groupes[k::len(equipe.jeux)] for k in range(len(equipe.jeux))]
        paquets = [p for p in paquets if p]
        gagnants = []
        for paquet, resultats in zip(paquets, equipe.explorer(debut, avant, depart["salle"], paquets, tout,
                                                              boussole.murs, suivis)):
            for (chemin, suites), (trajet, *listes) in zip(paquet, resultats):
                rates = [suite for suite, images in zip(suites, listes) if images is None]
                if rates:
                    a_refaire.append((chemin, rates))
                if trajet is None and chemin:
                    continue
                # Le trajet rejoue doit retomber exactement la ou il etait arrive la premiere fois.
                prevu = attendu[id(chemin)]
                if trajet and abs(trajet[-1]["x"] - prevu["x"]) + abs(trajet[-1]["y"] - prevu["y"]) > 0.01:
                    derives += 1
                    if derives == 1:        # de quoi comprendre apres coup
                        with open(os.path.join(DOSSIER, "essais", f"derive_{boussole.salle.nom}.json"), "w") as fichier:
                            json.dump([debut, avant, chemin, {k: prevu[k] for k in ("x", "y", "mode", "temps", "objets")},
                                       [(im["x"], im["y"], im["mode"], im["temps"], im["objets"]) for im in trajet]], fichier)
                    continue
                for suite, images in zip(suites, listes):
                    if images is None:
                        continue
                    essais += 1
                    precedente, passe = prevu, prevu["trace"]
                    trace, restants = list(passe), prevu["restants"]
                    for n, vue in enumerate(images, 1):
                        if vue["temps"] != precedente["temps"]:
                            trace.append((vue["x"], vue["y"]))
                        restants = interrupteurs.toucher(vue, restants)
                        vue["elan"] = precedente["vy"]
                        # Une scene l'arrete en chemin : il faudra la voir pour passer, on y va.
                        if vue["mode"] == "StDummy":
                            # (sauf si c'est elle qui a lance une conversation : meme touche que le dash,
                            # et le jeu garde l'appui en memoire quelques images)
                            if portee or not any(0 <= n - i <= 8 for i, t, bas in touches_changees(suite) if bas and t in "XC"):
                                gagnants.append(chemin + couper(suite, n))
                            break
                        # Theo a touche l'oeil geant : en vrai, la scene de fin commence.
                        if (-1, -1) in vue.get("allumes", ()):
                            gagnants.append(chemin + couper(suite, n) + [(20, [])])   # (le jeu se fige un instant avant)
                            break
                        if gagne(vue) and not restants:
                            gagnants.append(chemin + couper(suite, n))
                            break
                        if vue["salle"] != depart["salle"] or poursuivants.touche(trace):
                            break
                        if boussole.mortel(vue, colle and duree(chemin) + n <= 30 and abs(vue["x"] - depart["x"]) < 12
                                           and vue["vx"] * (vue["x"] - depart["x"]) >= 0):
                            break
                        if boussole.ecrasee(vue):
                            break
                        # Sortie d'un bloc de reve droit dans un mur : invincible, elle rebondit ; en vrai, elle meurt.
                        if (vue["mode"] == precedente["mode"] == "StDreamDash"
                                and vue["vx"] * precedente["vx"] + vue["vy"] * precedente["vy"] < 0):
                            break
                        precedente = vue
                        if (n % 5 and n != len(images)) or vue["mode"] not in ("StNormal", "StClimb", "StDreamDash", "StSwim", "StBoost", "StRedDash", "StPickup", "StStarFly", "StLaunch", "StAttract", "StElan"):
                            continue
                        vue["restants"], vue["trace"] = restants, list(trace)
                        bloc = blocs_volants and bloc_proche(vue)
                        if bloc and bloc not in places_du_bloc:     # le bloc va plus loin : c'est un progres
                            places_du_bloc.add(bloc)
                            progres = time.time()
                        cle = resume(vue), (rythme and (duree(chemin) + n) // rythme) or (mesure and (duree(chemin) + n) % 160 // 20) or (tour and (duree(chemin) + n) % 108 // 18)
                        if cle in vus:
                            continue
                        vus.add(cle)
                        # (casser un bloc la fait rebondir en arriere : c'est quand meme un progres)
                        d = interrupteurs.distance(vue, restants) - 45 * len(cassables & vue.get("allumes", frozenset()))
                        nouveau = chemin + couper(suite, n)
                        if vue["sol"] and vue["dash"] and vue["mode"] == "StNormal" and duree(nouveau) > 60:
                            cle = int(vue["x"] // 64), int(vue["y"] // 32), restants
                            if monture:     # seulement debout sur le bloc
                                sous = sur_la_monture(vue)
                                cle = sous and (sous[0] // 64, sous[1] // 16, restants)
                            if cle and (cle not in posees or d < posees[cle][0]):
                                posees[cle] = d, nouveau, vue
                        if len(restants) < niveau:
                            niveau, record, touches_a, touchees = len(restants), 1e9, time.time(), []
                        # Avec Kevin, on ne repart que d'un moment ou il s'est arrete, et ou elle est posee ou accrochee.
                        sauve = not belier or (not vue["charge"] and (vue["sol"] or vue["mode"] in ("StClimb", "StSwim")))
                        if belier and sauve and not touchees and len(restants) == niveau and reprises.get(niveau, 0) < 4:
                            touches_a = time.time() * bool(touches_a)
                        if touches_a and len(restants) == niveau and time.time() - touches_a < 10 and sauve:
                            touchees.append((d + duree(nouveau), essais * 100 + n, nouveau, vue))
                        if d < record - 20 and len(restants) == niveau:
                            record, progres, meilleur = d, time.time(), nouveau
                            boussole.cale_en = vue["x"], vue["y"]
                            print(f"  essai {essais} : encore ~{d:.0f} images (x={vue['x']:.0f}, y={vue['y']:.0f})", flush=True)
                            with open(os.path.join(DOSSIER, "essais", f"mieux_{boussole.salle.nom}.json"), "w") as fichier:
                                json.dump([debut, avant + nouveau], fichier)
                        reserve.ajouter(note(nouveau, vue, d), essais * 100 + n, nouveau, vue)
        if time.time() - dernier > 30:
            dernier = time.time()
            print(f"  ... {essais} essais, {len(vus)} situations vues"
                  + (f", {derives} trajets ecartes (mal rembobines)" if derives else ""), flush=True)
            # De quoi regarder apres coup ce que le bot a explore.
            with open(os.path.join(DOSSIER, "essais", f"exploration_{equipe.jeux[0].port}.json"), "w") as fichier:
                json.dump([(e[2], {**e[3], "restants": sorted(e[3]["restants"]), "trace": []})
                           for e in reserve.en_attente()], fichier, default=list)
        # Un gagnant n'est valide que s'il marche aussi en vrai, sans protection.
        candidats = sorted(gagnants, key=duree)[:len(equipe.jeux)]
        if verifier:    # elle butait contre la porte muree : en vrai, elle continue sur sa lancee
            candidats = [essai + [(12, essai[-1][1])] for essai in candidats]
        # Une cle au milieu des piquants : il faut lui survivre le temps d'ouvrir le menu.
        sursis = 8 if getattr(boussole, "sursis", False) else 0
        # Un passage qui met un moment a s'ouvrir une fois les interrupteurs faits : attendre devant.
        attente = getattr(boussole, "attente", 0)
        if attente:
            candidats = [essai + [(attente, [])] for essai in candidats]
        for trouve, vrai in zip(candidats, equipe.bras.map(
                lambda essai: equipe.essayer(debut, avant, essai + [(sursis, [])] * bool(sursis)), candidats)):
            passe = next((n for n, im in enumerate(vrai, 1) if im["mode"] == "StDummy" or (not attente and (verifier or gagne)(im))), None)
            if passe and not any(im["mort"] for im in (vrai if sursis else vrai[:passe])):
                if verifier or attente:
                    trouve = couper(trouve, passe)
                print(f"  trouve : {duree(trouve)} images, {essais} essais, "
                      f"{time.time() - t0:.0f} s", flush=True)
                return trouve
            if echecs < 12:     # dire pourquoi un essai gagnant ne marche pas en vrai
                echecs += 1
                n = next((n for n, im in enumerate(vrai) if im["mort"]), None)
                im = vrai[-1 if n is None else n]
                print(f"  faux gagnant ({duree(trouve)} images) : {'finit' if n is None else f'meurt a l image {n}'} "
                      f"en ({im['x'] - boussole.salle.x:.0f}, {im['y'] - boussole.salle.y:.0f}) "
                      f"{im['mode']} v=({im['vx']:.0f}, {im['vy']:.0f})", flush=True)
                with open(os.path.join(DOSSIER, "essais", f"faux_{boussole.salle.nom}_{echecs}.json"), "w") as fichier:
                    json.dump([debut, avant, trouve], fichier)
    print(f"  rien trouve en {essais} essais, {time.time() - t0:.0f} s", flush=True)
    return None


def lenteur(equipe):
    """Avec une seule copie du jeu, on cherche moins vite : tous les delais s'allongent."""
    return max(1, 3 / len(equipe.jeux))


def contourner(equipe, debut, avant, depart, boussole, gagne, **options):
    """Comme chercher, mais quand on cale quelque part, on essaie d'abord les autres chemins de la salle."""
    situation = {"objets": (), "restants": frozenset(), **depart}
    tous = frozenset(range(len(objectifs(boussole, situation).places)))
    patience = 27
    for tour in range(4):
        trouve = chercher(equipe, debut, avant, depart, boussole, gagne, **{**options, "secondes": patience, "paliers": 0})
        if trouve or boussole.cale_en is None:
            return trouve
        belier = getattr(boussole, "belier", None)
        if belier and not belier[2].coups and not boussole.forcer:      # sans Kevin on cale : et avec lui ?
            boussole.forcer, boussole.belier = True, (None, 0, None)
            if objectifs(boussole, situation).coups:
                tous = frozenset(range(len(objectifs(boussole, situation).places)))
                situation["restants"] = tous
                continue
            boussole.forcer = False
        avant_barrage = objectifs(boussole, situation).distance(situation, tous)
        x, y = boussole.cale_en
        boussole.barrer(x, y, 4 + 2 * tour)
        detour = objectifs(boussole, situation).distance(situation, tous) - avant_barrage
        if detour > 250:        # aucun autre chemin : c'est bien par la qu'il faut passer
            break
        print(f"  je cale en x={x:.0f}, y={y:.0f} : j'essaie un autre chemin (detour de {detour:.0f} images)", flush=True)
    boussole.barres.clear()
    boussole.affiner()
    return chercher(equipe, debut, avant, depart, boussole, gagne, **options)


# ---------- L'itineraire ----------

class Itineraire:
    """Par quelles portes passer pour aller le plus vite a la fin du chapitre.

    On part du but et on remonte : pour chaque porte, le temps qu'il reste une fois passee.
    """

    def __init__(self, salles, derniere, buts, reves=False, ouverts=(), closes=(), interdits=()):
        self.salles, self.boussoles, self.reves, self.ouverts = salles, {}, reves, ouverts
        self.derniere, self.buts = derniere, tuple(sorted(buts))
        self.closes = closes        # les salles dont l'interrupteur est du mauvais cote de la porte
        # interdits = (de, vers) ou (de, vers, rang d'une case) quand une seule des portes ne mene a rien
        self.portes = {a: [(b, porte) for b in salles if b != a and (a, b) not in interdits for porte in salles[a].portes(salles[b])
                           if not any((a, b, r) in interdits for _, r in porte)] for a in salles}
        self._reste = None

    @property
    def reste(self):
        """(salle, porte) -> temps jusqu'au but. Calcule seulement si le but n'est pas dans la salle meme."""
        if self._reste is None:
            self._reste = {}
            self._remonter()
        return self._reste

    def _remonter(self):
        salles, derniere = self.salles, self.derniere
        # Ce calcul prend une demi-minute sur les grandes cartes : on le garde d'une fois sur l'autre.
        recette = inspect.getsource(Boussole) + repr((derniere, self.buts, self.reves, sorted(self.ouverts), *self.closes, self.portes, sorted(APPUIS),
                                                      FERMETURES, DASHS_HAUTS, PEAGES, [(s.nom, s.objets, s.reglages, s.route, s.avare) for s in salles.values()]))
        garde = os.path.join(DOSSIER, "essais", f"itineraire_{hashlib.md5(recette.encode()).hexdigest()}.pickle")
        if os.path.exists(garde):
            with open(garde, "rb") as fichier:
                self._reste = pickle.load(fichier)
            return
        file = [(0, 0, derniere, None, self.buts)]
        numero = 0
        while file:
            temps, _, nom, sortie, cases = heapq.heappop(file)
            if (nom, sortie) in self.reste:
                continue
            self.reste[(nom, sortie)] = temps
            boussole = self.boussole(nom, cases)
            # toutes les portes par lesquelles on peut entrer dans cette salle
            for avant in salles:
                for b, porte in self.portes[avant]:
                    if b != nom or (avant, porte) in self.reste:
                        continue
                    arrivee = salles[avant].en_face(porte, salles[nom])
                    ici = min((boussole.temps.get((c, r, boussole.plein), 1e9) for c, r in arrivee), default=1e9)
                    if ici < 1e9:
                        numero += 1
                        heapq.heappush(file, (temps + ici + 10, numero, avant, porte, porte))
        os.makedirs(os.path.dirname(garde), exist_ok=True)
        with open(garde, "wb") as fichier:
            pickle.dump(self.reste, fichier)

    def boussole(self, nom, cases):
        if (nom, cases) not in self.boussoles:
            # Pour choisir la route, on voit large : des dashs en plus. Dans la salle, la recherche compte les vrais.
            salle = self.salles[nom]
            salle.dashs, vrais = getattr(salle, "route", salle.dashs), salle.dashs
            self.boussoles[(nom, cases)] = Boussole(self.salles[nom], cases, reves=self.reves, ouverts=[*self.ouverts, "fissures", *([] if nom in self.closes else ["boutons"]),
                                                                                                  *self.salles[nom].reglages])
            salle.dashs = vrais
        return self.boussoles[(nom, cases)]

    def choix(self, im, apres_scene=False, venue=None):
        """Les sorties possibles depuis cette situation, la meilleure d'abord : (temps, salle, porte)."""
        nom = im["salle"]
        trouve = []
        if nom == self.derniere:
            directe = self.boussole(nom, self.buts)
            if directe.atteignable(im):
                return [(directe.distance(im), None, self.buts)]
            # Le but est dans cette salle, mais il faut y revenir par une autre porte.
        for suivante, porte in self.portes[nom]:
            if (nom, porte) in self.reste:
                ici = self.boussole(nom, porte).distance(im)
                if ici < 2000 and self.boussole(nom, porte).atteignable(im):
                    # Une porte toute proche est celle par ou on vient d'entrer : en dernier recours.
                    # (Sauf apres une scene : elle est deja dans la salle depuis un moment.)
                    # Plus loin, revenir sur ses pas doit vraiment valoir le coup, sinon elle va et vient entre deux salles.
                    retour = 1000 if ici < 40 and not apres_scene and venue in (None, suivante) else 60 if suivante == venue else 0
                    trouve.append((self.reste[(nom, porte)] + ici + retour, suivante, porte))
        return sorted(trouve)


# ---------- Enchainer les salles ----------

def passer_la_scene(equipe, debut, avant, ensuite=None):
    """Une scene parlee vient de commencer : on la passe avec le menu pause.

    ensuite = (attente, fichier) : un passage special a jouer juste apres, prepare a part.
    """
    images = equipe.essayer(debut, avant, [(120, [])])
    n = next(k for k, im in enumerate(images) if im["mode"] == "StDummy")
    avant = avant + [(n + 15, [])] + PASSER
    if ensuite:
        with open(os.path.join(SOLUTIONS, ensuite[1])) as fichier:
            avant += [(ensuite[0], [])] + [(n, touches) for n, touches in json.load(fichier)]
    images = equipe.essayer(debut, avant, [(600, [])])
    libre = next(k for k, im in enumerate(images) if im["mode"] == "StNormal" and not im["bloque"])
    # Le jeu reste fige un moment apres la scene : on attend qu'elle reponde vraiment aux touches.
    images = equipe.essayer(debut, avant + [(libre + 1, [])], [(200, ["R"])])
    reponse = next(k for k, im in enumerate(images) if abs(im["x"] - images[0]["x"]) > 0.5)
    print(f"  scene passee, Madeline est libre dans la salle {images[0]['salle']}", flush=True)
    return avant + [(libre + reponse + 6, [])]


def se_poser(equipe, debut, avant):
    """Attend la fin du changement de salle, puis que Madeline soit posee.

    Renvoie (mouvements avec l'attente, situation, posee ?, positions depuis l'entree dans la salle).
    posee vaut None si une scene parlee a commence toute seule.
    """
    lectures = []
    while True:     # deux lectures doivent donner exactement la meme chose
        images = equipe.essayer(debut, avant, [(110, [])])
        ou = [(im["x"], im["y"], im["vx"], im["vy"], im["salle"]) for im in images]
        if ou in lectures:
            break
        lectures.append(ou)
        if len(lectures) > 1:
            print("  deux lectures du meme trajet different : je relis", flush=True)
        if len(lectures) > 3:
            raise RuntimeError("Le meme trajet donne a chaque fois un resultat different")
    salle = images[0]["salle"]
    libre = next((n for n, im in enumerate(images, 1) if not im["bloque"] and im["mode"] in ("StNormal", "StSwim")), None)
    scene = next((n for n, im in enumerate(images, 1) if im["mode"] == "StDummy"), None)
    fin, pose = libre, False
    for n, im in enumerate(images[libre:] if libre else [], (libre or 0) + 1):
        if im["mort"] or im["salle"] != salle or im["mode"] == "StDummy":
            break
        if (im["sol"] or im["mode"] == "StSwim") and im["vx"] == 0 and im["vy"] == 0:
            fin, pose = n, True
            break
    if scene:       # une scene demarre toute seule : elle peut etre le but, ou une scene a passer
        return avant + [(scene, [])], images[scene - 1], None, []
    trace = [(a["x"], a["y"]) for a, b in zip(images[:fin], images[1:]) if a["temps"] != b["temps"] and not a["bloque"]]
    return avant + [(fin, [])], images[fin - 1], pose, trace


def renaitre(equipe, debut, avant):
    """Recommence la salle par le menu pause, et attend que Madeline soit de nouveau debout et libre."""
    for patience in (90, 400, 1200):        # (apres certaines scenes, elle met longtemps a se relever)
        images = equipe.essayer(debut, avant, [(patience, [])])
        libre = next((n for n, im in enumerate(images) if not im["bloque"] and im["mode"] != "StDummy"), None)
        if libre is not None:
            break
    else:
        raise StopIteration("elle n'est jamais libre")
    if any(im["mode"] == "StDummy" for im in images[libre:]):       # une scene demarre des l'arrivee
        return renaitre(equipe, debut, passer_la_scene(equipe, debut, avant))
    for pause in (3, 150, 400):        # juste apres une scene, le menu pause peut etre bloque un moment
        essai = avant + [(libre + pause, [])] + RENAITRE
        images = equipe.essayer(debut, essai, [(260, [])])
        retour = next((n for n, im in enumerate(images) if im["mode"] == "StIntroRespawn"), None)
        if retour is not None:
            break
    debout = next(n for n, im in enumerate(images) if n > retour and (im["mode"] == "StSwim" or im["mode"] == "StNormal" and im["sol"]))
    # Une porte de pierre qui se referme derriere elle la pousse : attendre que ce soit fini.
    if abs(images[-1]["x"] - images[debout]["x"]) > 4 and len({(round(im["x"]), round(im["y"])) for im in images[-20:]}) == 1:
        debout = next(n for n in range(debout, len(images)) if all(abs(im["x"] - images[-1]["x"]) + abs(im["y"] - images[-1]["y"]) < 0.5 for im in images[n:]))
    # Pendant le rechargement le jeu ne dit rien : on compte les images depuis la fin.
    return essai + [(260 - (len(images) - debout) + 10, [])]


# Au chapitre 2 les blocs de reve dorment jusqu'au miroir : charger une salle seule doit aussi les reveiller.
REVEILLER = ("\n1\n30\nEvalLua local s=require('#TAS.EverestInterop.Lua.LuaHelpers').GetLevel().Session "
             "local i=s.Inventory i.DreamDash=true s.Inventory=i")


def meme_depart(equipe, chapitre, depart, salle, ouverts, reves=False):
    """(chargement direct de la salle, mouvements) qui mene a la meme situation, ou None."""
    direct = f"{ouvrir(chapitre)} {depart['x']} {depart['y']}"
    # Une serrure deja ouverte par le trajet doit l'etre aussi quand on charge la salle toute seule.
    verrou = next((o for o in salle.objets if o["nom"] == "lockBlock"), None)
    if verrou and cle_de(verrou, salle) in ouverts:
        direct += ("\n1\n30\nEvalLua require('#TAS.EverestInterop.Lua.LuaHelpers').GetLevel().Session.DoNotLoad"
                   f":Add(require('#Celeste.EntityID')('{salle.nom}',{verrou['id']}))")
    if reves and CHAPITRES[chapitre].get("chapitre", chapitre) == 2:
        direct += REVEILLER
    vides = [n for n, couleur in enumerate(("red", "green", "yellow")) if couleur + "Blocks" in ouverts]
    if vides or set(BAZARS) & set(ouverts):      # Oshiro a deja ouvert les portes du bazar, et des tas ont deja disparu
        drapeaux = ["oshiro_resort_talked_3", "oshiro_clutter_door_open", *(f"oshiro_clutter_cleared_{n}" for n in vides)]
        direct += ("\n1\n30\nEvalLua local s=require('#TAS.EverestInterop.Lua.LuaHelpers').GetLevel().Session "
                   + " ".join(f"s:SetFlag('{d}',true)" for d in drapeaux))
    try:
        avant = renaitre(equipe, direct, [(60, [])])
    except StopIteration:       # une scene demarre au chargement : on la passe, puis on recommence la salle
        try:
            avant = renaitre(equipe, direct, passer_la_scene(equipe, direct, [(60, [])]))
        except StopIteration:
            return None
    ici = equipe.essayer(direct, avant, [(1, [])])[-1]
    pareil = ici["salle"] == depart["salle"] and abs(ici["x"] - depart["x"]) + abs(ici["y"] - depart["y"]) < 0.01
    return (direct, avant) if pareil else None


def contre_la_sortie(salle, porte):
    """La porte de sortie est muree elle aussi : on a gagne quand Madeline bute contre ce mur.

    Si elle passait vraiment, la photo serait perdue et il faudrait rejouer tout le chapitre.
    """
    def test(im):
        x, y = round(im["x"]), round(im["y"])
        c, r = (x - salle.x) // 8, (y - 6 - salle.y) // 8
        lignes, colonnes = {r - 1, r, r + 1}, {c - 1, c, c + 1}
        if x + 4 >= salle.x + salle.w:
            return any(pc == salle.larg - 1 and pr in lignes for pc, pr in porte)
        if x - 4 <= salle.x:
            return any(pc == 0 and pr in lignes for pc, pr in porte)
        if y >= salle.y + salle.h:
            return any(pr == salle.long - 1 and pc in colonnes for pc, pr in porte)
        if y - 11 <= salle.y:       # par le haut, il faut assez d'elan pour passer
            return im["elan"] < -80 and any(pr == 0 and pc in colonnes for pc, pr in porte)
        return False
    return test


def boussoles_utiles(salle, porte, murs, itineraire, depart, reglages=()):
    """Les boussoles vers cette porte, a essayer dans l'ordre : le moins possible d'interrupteurs d'abord."""
    paires = portes_a_bouton(salle)
    numeros = sorted({n for n, _ in paires})
    tactiles = ["sans portail", ""] if any(o["nom"] == "touchSwitch" for o in salle.objets) and not salle.portail else [""]
    trouvees = []
    # Avec Theo dans les bras, on cherche d'abord un trajet sans aucun rebond contre un mur.
    # Et on ne compte sur le monstre pour casser les blocs fissures que s'il n'y a pas d'autre chemin.
    fissures = any(o["nom"] == "templeCrackedBlock" for o in salle.objets)
    situation = {"objets": (), **depart}
    for casse, rebonds, combien in itertools.product((False, True) if fissures else (False,), (False, True) if depart.get("theo") else (False,),
                                                     range(len(numeros) + 1)):
        for choisis in itertools.combinations(numeros, combien):
            ouvertes = [f"{salle.nom}/porte{p['id']}" for n, p in paires if n in choisis]
            for tactile in tactiles:
                boussole = Boussole(salle, porte, murs, itineraire.reves, [*itineraire.ouverts, *ouvertes, tactile, *reglages, *["fissures"] * casse])
                boussole.boutons, boussole.rebonds = choisis, rebonds
                boussole.plan = f"{len(choisis)} interrupteur(s) a enfoncer" + (
                    ", et tous les tactiles" if len(tactiles) > 1 and tactile == "" else "") + ", en cassant les blocs" * casse
                if fissures and not casse and tactile == "" and len(tactiles) > 1:
                    boussole.affiner()
                    interrupteurs = Interrupteurs(boussole)     # tous les interrupteurs sont-ils a portee ?
                    if interrupteurs.distance(situation, frozenset(range(len(interrupteurs.places)))) > 1900:
                        continue
                if boussole.atteignable(depart) and (not depart.get("theo") or Porteur(boussole).possible(depart)):
                    trouvees.append(boussole)
        # Une fois une route trouvee, inutile d'enfoncer un interrupteur de plus.
        if trouvees:
            break
    # Un passage qui existe sur la carte peut etre trop etroit en vrai : on garde l'autre plan en reserve.
    return trouvees[:2] or [boussole]


def au_rythme(equipe, debut, avant, solution, gagne):
    """Les blocs des cassettes battent la mesure depuis l'entree dans la salle : attendre le bon temps avant de partir.

    La mesure dure 160 images. On garde l'attente la plus a l'abri d'une image de decalage.
    """
    def essai(attente):
        images = equipe.essayer(debut, avant, [(attente, []), *solution] if attente else solution)
        return any(gagne(im) for im in images) and not any(im["mort"] for im in images)

    if essai(0) and essai(40) and essai(80):        # le rythme des blocs n'y change rien
        return solution
    bonnes = {a for a, reussi in zip(range(0, 160, 4), equipe.bras.map(essai, range(0, 160, 4))) if reussi}
    if not bonnes:
        bonnes = {a for a, reussi in zip(range(160), equipe.bras.map(essai, range(160))) if reussi}
    if not bonnes:
        return None
    if all(a % 4 == 0 for a in bonnes):     # essayees de 4 en 4 : on affine autour, pour viser le vrai milieu
        voisines = sorted({(a + k) % 160 for a in bonnes for k in range(-3, 4)} - bonnes)
        bonnes |= {a for a, reussi in zip(voisines, equipe.bras.map(essai, voisines)) if reussi}
    pas = 1
    attente = max(bonnes, key=lambda a: next((k for k in range(80) if not {(a - k * pas) % 160, (a + k * pas) % 160} <= bonnes), 80 - a / 160))
    print(f"  en mesure : {len(bonnes)} departs possibles sur 160, j'attends {attente} images", flush=True)
    return [(attente, []), *solution] if attente else solution


def carnet(chapitre, nom, suivante, depart):
    """Le fichier ou l'on note comment traverser cette salle, en partant de cet endroit precis."""
    return os.path.join(DOSSIER, "essais", f"ch{chapitre}_{nom}_{suivante or 'but'}_{depart['x']:.0f}_{depart['y']:.0f}.json")


def par_la_porte(images, salle, porte):
    """Madeline a-t-elle quitte la salle par cette porte-la ? (a trois cases pres)"""
    dedans = [im for im in images if im["salle"] == salle.nom]
    if not dedans:
        return True
    c, r = (dedans[-1]["x"] - salle.x) / 8, (dedans[-1]["y"] - 6 - salle.y) / 8
    return min(max(abs(c - x), abs(r - y)) for x, y in porte) <= 3


def noter_la_salle(chapitre, nom, suivante, depart, trouve):
    with open(carnet(chapitre, nom, suivante, depart), "w") as fichier:
        json.dump(trouve, fichier)


def finir_salle(equipe, chapitre, debut, avant, itineraire, etape, doubles, venue=None):
    """Trouve la suite de mouvements qui mene a la salle suivante de l'itineraire."""
    apres_scene = [list(m) for m in avant[-len(PASSER) - 1:-1]] == [list(m) for m in PASSER]
    # Juste apres "Recommencer", elle est deja debout. N'attendre surtout pas davantage : les monstres, eux,
    # bougent deja, et la solution de la salle ne marcherait plus.
    vient_de_renaitre = [list(m) for m in avant[-len(RENAITRE) - 1:-1]] == [list(m) for m in RENAITRE]
    pret = avant
    avant, depart, pose, trace = se_poser(equipe, debut, avant)
    if pose is None:
        return avant
    if pose and vient_de_renaitre:
        avant = pret
    nom = depart["salle"]
    salle = itineraire.salles[nom]
    choix = itineraire.choix(depart, apres_scene, venue)[:3]
    chemin = etape.get("chemin", {})
    if nom in chemin:
        vers, case = chemin[nom]
        choix = [(0, autre, p) for autre, p in itineraire.portes[nom] if autre == vers and case in p]
    for temps, suivante, porte in choix:
        print(f"Salle {nom} -> {suivante or 'fin de l etape'} : x={depart['x']:.0f} y={depart['y']:.0f}"
              f"{'' if pose else ' (en vol)'}, fin de l'etape dans ~{temps:.0f} images", flush=True)
        # Toutes les autres portes sont murees pendant la recherche.
        murs = [mur for autre, p in itineraire.portes[nom] if (autre, p) != (suivante, porte)
                for mur in salle.barrieres(p)]
        murs += [mur for autre, s in itineraire.salles.items() if autre != nom
                 for mur in salle.barrieres(salle.fuites(s) - set(porte))]
        reglages = [mot for cle, mot in (("stricte", "chute stricte"), ("monture", "monture"))
                    if nom in CHAPITRES[chapitre].get(cle, ())]
        plans = boussoles_utiles(salle, porte, murs, itineraire, depart, reglages)
        if nom in CHAPITRES[chapitre].get("tactiles", ()):
            plans = plans[-1:]
        if suivante is None and "boutons" in etape:     # il faut les avoir enfonces avant d'aller au but
            plans = plans[:1]
            plans[0].boutons = tuple(etape["boutons"])

        def gagne(im):
            if suivante is not None:
                return im["salle"] == suivante
            if "scene" in etape:
                return im["mode"] == "StDummy"
            # Fin de l'etape : la scene ne se declenche qu'une fois, donc pendant la recherche
            # on regarde seulement si Madeline touche une case du but.
            c, r = int((im["x"] - salle.x) // 8), int((im["y"] - 6 - salle.y) // 8)
            if verbe_de(etape) in ("coeur", "cristal"):     # sans elan, elle rebondirait dessus
                coeur = next(o for o in salle.objets if o["nom"] == CIBLES[verbe_de(etape)])
                return im["attaque"] and abs(im["x"] - coeur["x"]) < 9 and -5 < im["y"] - coeur["y"] < 17
            if "cassette" in etape:     # la frôler suffit
                cassette = next(o for o in salle.objets if o["nom"] == CIBLES["cassette"])
                return abs(im["x"] - cassette["x"]) < 11 and -7 < im["y"] - cassette["y"] < 18
            if "fraise" in etape:       # la aussi, il suffit de la froler
                fraise = next(o for o in salle.objets if o["nom"] == CIBLES["fraise"] and o["id"] == etape["numero"])
                if abs(im["x"] - fraise["x"]) < 10 and -6 < im["y"] - fraise["y"] < 17 and not fraise.get("winged"):
                    return True
            # Pour parler ou ecraser un bouton, il faut etre posee.
            return (c, r) in porte and (im["sol"] or not {"parler", "bouton", "drapeau"} & set(etape))

        # Chaque salle repart toujours du meme etat : si on l'a deja resolue, on essaie d'abord cette solution.
        page = suivante or (f"fraise{etape['numero']}" if "fraise" in etape else None)
        note_de_la_salle = carnet(chapitre, nom, page, depart)
        if sum(autre == suivante for autre, _ in itineraire.portes[nom]) > 1:      # deux portes vers la meme salle
            precise = f"{suivante}.{min(porte)[0]}.{min(porte)[1]}"
            if not os.path.exists(note_de_la_salle) or os.path.exists(carnet(chapitre, nom, precise, depart)):
                page = precise
            note_de_la_salle = carnet(chapitre, nom, page, depart)
        if pose and CHAPITRES[chapitre].get("par_salles") and os.path.exists(note_de_la_salle):
            with open(note_de_la_salle) as fichier:
                connue = [(n, touches) for n, touches in json.load(fichier)]
            if any(o["nom"] == "cassetteBlock" for o in salle.objets):
                connue = au_rythme(equipe, debut, avant, connue, gagne)
            images = equipe.essayer(debut, avant, connue) if connue else []
            if images and suivante and not par_la_porte(images, salle, porte):
                print("  la solution notee sort par une autre porte", flush=True)
                page, images = f"{suivante}.{min(porte)[0]}.{min(porte)[1]}", []
            if any(gagne(im) for im in images) and not any(im["mort"] for im in images):
                print(f"  deja resolue : {duree(connue)} images", flush=True)
                equipe.seule = meme_depart(equipe, chapitre, depart, salle, itineraire.ouverts, etape.get("reves")) if "fraise" in etape else None
                if equipe.seule:
                    equipe.seule = equipe.seule[0], equipe.seule[1] + connue
                return avant + connue

        for boussole in plans:
            options = {"trace": trace, "doubles": doubles}
            boussole.affiner()
            # Dans les salles geantes du sommet, on vise d'abord un drapeau, pas l'autre Madeline qui la lance.
            boussole.sans_lancer = suivante is None and ("drapeau" in etape or "evenement" in etape)
            boussole.sursis = suivante is None and "cle" in etape
            boussole.attente = 180 if suivante is None and "boutons" in etape else 0
            if len(plans) > 1:
                print(f"  plan : {boussole.plan}", flush=True)
                if boussole is not plans[-1]:
                    options.update(secondes=90, paliers=2)
            if suivante is not None:
                boussole.murs = fusionner(murs + salle.barrieres(porte))
                options["verifier"] = gagne
            contre = gagne if suivante is None else contre_la_sortie(salle, porte)
            # Quand c'est possible, on charge directement la salle : c'est bien plus rapide.
            raccourci = None
            if pose and etape.get("direct"):
                raccourci = f"{ouvrir(chapitre)} {depart['x']} {depart['y']}", [(36, [])]
            elif pose and CHAPITRES[chapitre].get("par_salles") and (suivante is not None or "verrou" not in etape):
                raccourci = meme_depart(equipe, chapitre, depart, salle, itineraire.ouverts, etape.get("reves"))
            if raccourci:
                amorce = os.path.join(os.path.dirname(note_de_la_salle), "amorce_" + os.path.basename(note_de_la_salle))
                trouve = None
                if os.path.exists(amorce):
                    with open(amorce) as fichier:
                        chemin = [(n, touches) for n, touches in json.load(fichier)]
                    trouve = continuer_l_amorce(equipe, *raccourci, chemin, depart, boussole, contre, **options)
                if trouve is None:
                    trouve = contourner(equipe, *raccourci, depart, boussole, contre, **options)
                if trouve is None:
                    continue
                noter_la_salle(chapitre, nom, page, depart, trouve)
                if any(o["nom"] == "cassetteBlock" for o in salle.objets):
                    trouve = au_rythme(equipe, debut, avant, trouve, gagne) or trouve
                if any(gagne(im) for im in equipe.essayer(debut, avant, trouve)):
                    equipe.seule = raccourci[0], raccourci[1] + trouve
                    return avant + trouve
                print("  le trajet complet differe : je cherche depuis le debut", flush=True)
            if boussole.monture:
                options["paliers"] = 20
                relais = dernier_relais(nom, avant)
                if relais:
                    print("  je repars du dernier relais", flush=True)
                    suite = chercher(equipe, debut, avant + relais[0], relais[1], boussole, contre_la_sortie(salle, porte),
                                     gagne, relais[1]["trace"], doubles, 40, 20)
                    if suite:
                        return avant + relais[0] + suite
            chemin = contourner if pose and CHAPITRES[chapitre].get("par_salles") else chercher
            trouve = chemin(equipe, debut, avant, depart, boussole, contre, **options)
            if trouve is not None:
                return avant + trouve
    return None


def charger(chapitre):
    """(mouvements, numero de l'etape en cours, salle d'ou elle vient, salle ou elle est)"""
    chemin = os.path.join(SOLUTIONS, f"chapitre{chapitre}.json")
    if os.path.exists(chemin):
        with open(chemin) as fichier:
            solution = json.load(fichier)
        return [(image, touches) for image, touches in solution["mouvements"]], solution.get("etape", 0), solution.get("venue"), solution.get("salle_atteinte")
    return [(CHAPITRES[chapitre]["intro"], [])], 0, None, None


def enregistrer(chapitre, debut, mouvements, salle, etape, venue=None):
    os.makedirs(SOLUTIONS, exist_ok=True)
    base = os.path.join(SOLUTIONS, f"chapitre{chapitre}")
    with open(base + ".json", "w") as fichier:
        json.dump({"salle_atteinte": salle, "venue": venue, "etape": etape, "images": duree(mouvements),
                   "mouvements": mouvements}, fichier)
    with open(base + ".tas", "w") as fichier:
        fichier.write(debut + "\n1\n\n#Start\n")
        fichier.writelines(ligne(image, touches) + "\n" for image, touches in mouvements)


def ouvrir(chapitre):
    """La commande qui ouvre ce chapitre, sur sa face A, B ou C."""
    face = {"b": "hard", "c": "rmx2"}.get(CHAPITRES[chapitre].get("face"), "load")
    # (le Core a des portes a coeurs : les copies n'en ont aucun, la vraie partie en a 14 ; sur les copies on les prete)
    coeurs = "console hearts 15\n" if CHAPITRES[chapitre].get("chapitre", chapitre) in (9, "9") else ""
    return coeurs + f"console {face} {CHAPITRES[chapitre].get('chapitre', chapitre)}"


def chargement(chapitre):
    """La ligne qui ouvre le chapitre, a son debut ou a son point de passage."""
    return " ".join([ouvrir(chapitre), *(str(mot) for mot in CHAPITRES[chapitre].get("depart", ()))])


def lire_chapitre(mot):
    """6 -> le chapitre 6 ; 1-cassette -> ce trajet du chapitre 1."""
    return int(mot) if mot.isdigit() else mot


def salles_de(chapitre):
    """Les salles de la carte, avec les objets que le jeu n'ajoute qu'apres une scene."""
    salles = cartes.lire_carte(CHAPITRES[chapitre]["carte"])
    for salle in salles.values():
        salle.dashs = CHAPITRES[chapitre].get("dashs", 1)
        salle.route = CHAPITRES[chapitre].get("route", salle.dashs)
        salle.avare = CHAPITRES[chapitre]["carte"].endswith("Core")
        salle.titre = f"{chapitre}/{salle.nom}"     # (deux chapitres peuvent avoir une salle du meme nom)
        salle.reglages = ["monture"] if salle.nom in CHAPITRES[chapitre].get("monture", ()) else []
        salle.portail = salle.nom in CHAPITRES[chapitre].get("portail", ())     # (on passe forcement par les interrupteurs)
    for nom, objets in CHAPITRES[chapitre].get("ajouts", {}).items():
        salles[nom].objets += [{"enfants": [], "id": -1, **objet} for objet in objets]
    return salles


# Les faces B : le coeur est a la fin, et le toucher termine le chapitre.
for numero, carte, dashs in ((1, "ForsakenCity", 1), (2, "OldSite", 1), (3, "CelestialResort", 1), (4, "GoldenRidge", 1), (5, "MirrorTemple", 1),
                             (6, "Reflection", 1), (7, "Summit", 2), (9, "Core", 2)):
    CHAPITRES[f"{numero}b"] = {"succes": f"BSIDE{min(numero, 8)}", "carte": f"{numero}H-{carte}", "face": "b", "chapitre": numero, "intro": 200,
                               "par_salles": True, "dashs": dashs, "route": {6: 2, 9: 3}.get(numero, dashs),
                               "etapes": [{"coeur": {5: "d-05", 6: "d-05", 7: "g-03", 9: "space"}.get(numero, "end"), "reves": True}]}


# (la derniere salle de 6b toute seule)
CHAPITRES["6b-fin"] = {**CHAPITRES["6b"], "depart": (15760, 5416), "intro": 60}
# (les salles qu'on traverse debout sur un bloc volant)
CHAPITRES["4b"]["monture"] = ["b-02", "c-03"]
# (par le haut, le saut est trop long : il faut les cinq interrupteurs et la plateforme)
CHAPITRES["4b"]["tactiles"] = ["d-02"]
# (sans l'interrupteur, le raccourci a travers le reve sort un demi-carreau trop bas)
CHAPITRES["2b"]["portail"] = ["11"]
# (le grand miroir du temple, comme sur la face A : deux interrupteurs, puis on passe de l'autre cote)
CHAPITRES["5b"]["etapes"].insert(0, {"scene": "b-09", "vers": (160, 88), "boutons": [0, 1]})
# (deux portes ne s'ouvrent que de l'interieur : il faut faire le tour par la droite)
# (et le couloir de piquants de b-01 ne se passe qu'en bulle : une cle, la porte de gauche, puis la grande bulle rouge
# tout au fond de b-06, qui la ramene d'une traite par le carrefour et b-01 jusque dans b-07)
CHAPITRES["5b"]["interdits"] = [("b-02", "b-08"), ("b-02", "b-03"), ("b-01", "b-07")]
CHAPITRES["5b"]["etapes"][:0] = [{"cle": "b-02", "numero": 219}, {"verrou": "b-00"}, {"scene": "b-06", "vers": (32, 96), "vol": "b-07"}]
# (le bloc qui tombe boucherait la fraise du dessous : on le compte comme un mur, elle passe par le bloc de reve)
CHAPITRES["2-fraises2"]["ajouts"] = {"10": [{"nom": "lockBlock", "x": 1160, "y": -1144, "width": 32, "height": 32}]}
# (la grille de b-20 reste fermee de ce cote : on redescend par b-01 et on remonte par l'autre puits)
CHAPITRES["5-fraises2"]["ajouts"] = {"b-20": [{"nom": "lockBlock", "x": 3104, "y": -416, "width": 8, "height": 32}]}


def verbe_de(etape):
    return next((verbe for verbe in ("cle", "verrou", "parler", "bouton", "scene", "drapeau", "coeur", "cristal", "fraise", "cassette") if verbe in etape), None)


def salle_de(etape):
    return etape.get("salle") or etape[verbe_de(etape)]


def ce_qui_est_ouvert(etapes, salles):
    """Les fermetures deja ouvertes, une fois toutes ces etapes finies."""
    ouverts = set()
    prises = {f"{etape['fraise']}:{etape['numero']}" for etape in etapes if "fraise" in etape}
    for salle in salles.values():
        for porte in salle.objets:
            # (celles qui ont un noeud s'ouvrent devant elle quand elle arrive par la, et se referment derriere)
            if porte["nom"] == "ridgeGate" and (porte["enfants"] or not {f for f in porte.get("strawberries", "").split(",") if f} <= prises):
                ouverts.add(cle_de(porte, salle))
    for etape in etapes:
        ouverts |= set(etape.get("ouvre", ()))
        if "verrou" in etape:
            ouverts.add(etape["verrou"] + "/lockBlock")
        if "bouton" in etape:
            bouton = next(o for o in salles[etape["bouton"]].objets if o["nom"] == "colorSwitch")
            ouverts = {o for o in ouverts if not o.startswith("clutterDoor")} | {bouton["type"].lower() + "Blocks"}
    return frozenset(ouverts)


def cases_du_but(salle, etape):
    """Les cases de la salle qui terminent l'etape."""
    verbe = verbe_de(etape)
    if verbe == "verrou":
        # Le verrou s'ouvre a moins de 60 pixels de Madeline, s'il n'y a pas de mur entre eux.
        verrou = next(o for o in salle.objets if o["nom"] == "lockBlock")
        vx, vy = verrou["x"] - salle.x + 16, verrou["y"] - salle.y + 16
        def en_vue(c, r):
            x, y = c * 8 + 4, r * 8 + 4
            pas = [(x + (vx - x) * k / 12, y + (vy - y) * k / 12) for k in range(13)]
            return ((x - vx) ** 2 + (y - vy) ** 2 < 50 ** 2
                    and not any((px // 8, py // 8) in salle.mur for px, py in pas))
        return [(c, r) for c in range(salle.larg) for r in range(salle.long) if salle.libre(c, r) and en_vue(c, r)]
    if verbe == "scene":
        x, y = salle.x + etape["vers"][0], salle.y + etape["vers"][1]
        gauche, haut, droite, bas = x - 12, y - 12, x + 12, y + 12
    elif verbe:
        cible = next(o for o in salle.objets if o["nom"] == CIBLES[verbe]
                     and etape.get("numero") in (None, o["number" if verbe == "drapeau" else "id"]))
        x, y = cible["x"], cible["y"]
        if etape.get("place"):      # le personnage a bouge depuis la derniere fois
            suite = cible["enfants"][etape["place"] - 1]
            x, y = suite["x"] + salle.x, suite["y"] + salle.y
        gauche, haut, droite, bas = {"cle": (x - 8, y - 8, x + 8, y + 8), "parler": (x - 16, y - 16, x + 16, y),
                                     "bouton": (x, y - 16, x + 32, y + 8), "drapeau": (x - 16, y - 8, x + 16, y + 24),
                                     "coeur": (x - 16, y - 16, x + 16, y + 16), "cristal": (x - 16, y - 16, x + 16, y + 16), "fraise": (x - 8, y - 8, x + 8, y + 8), "cassette": (x - 8, y - 8, x + 8, y + 8)}[verbe]
    elif "zone" in etape:
        gauche, haut, droite, bas = etape["zone"]
    else:
        zone = next(z for z in salle.zones if z["nom"] == "eventTrigger" and z["event"] == etape["evenement"])
        gauche, haut, droite, bas = zone["x"], zone["y"], zone["x"] + zone["width"], zone["y"] + zone["height"]
    cases = [(c, r) for c in range(salle.larg) for r in range(salle.long) if salle.libre(c, r)
             and gauche <= salle.x + c * 8 < droite and haut <= salle.y + r * 8 < bas]
    if verbe == "drapeau":      # elle doit y poser le pied : passer sous la planche ne sert a rien
        planches = {(int(o["x"] - salle.x) // 8 + n, int(o["y"] - salle.y) // 8) for o in salle.objets
                    if o["nom"] == "jumpThru" for n in range(int(o["width"]) // 8)}
        cases = [(c, r) for c, r in cases if (c, r + 1) in salle.mur or (c, r + 1) in planches] or cases
    return cases


def ramasser(equipe, chapitre, debut, mouvements, etape, itineraire):
    """Ramasse la fraise en chargeant directement sa salle (rejouer tout le chapitre a chaque essai est tres long),
    puis verifie avec le trajet complet."""
    seule, equipe.seule = equipe.seule, None
    if seule:
        la, ici = equipe.essayer(debut, mouvements, [(1, [])])[0], equipe.essayer(*seule, [(1, [])])[0]
        if (la["salle"], la["x"], la["y"]) == (ici["salle"], ici["x"], ici["y"]):
            trouve = gagner_la_fraise(equipe, chapitre, *seule, etape, itineraire)
            if trouve:
                suite = trouve[len(seule[1]):]
                images = equipe.essayer(debut, mouvements, suite)
                if images[-1]["sol"] and images[-1]["fraises"] < la["fraises"] and not any(im["mort"] for im in images):
                    return mouvements + suite
                # Son ombre peut la rattraper pendant qu'elle attend au sol : on s'arrete des que la fraise est gagnee.
                gagnes = [k for k, im in enumerate(images) if im["sol"] and im["fraises"] < la["fraises"]]
                if gagnes and not any(im["mort"] for im in images[:gagnes[0] + 6]):
                    return mouvements + couper(suite, gagnes[0] + 6)
                print("  la suite trouvee ne marche pas avec le trajet complet", flush=True)
                with open(os.path.join(DOSSIER, "essais", f"echec_{etape['fraise']}_{etape['numero']}.json"), "w") as fichier:
                    json.dump([debut, mouvements, suite, seule], fichier)       # pour regarder apres coup
            else:       # inutile de tout recommencer en rejouant le chapitre entier a chaque essai
                return None
    return gagner_la_fraise(equipe, chapitre, debut, mouvements, etape, itineraire)


def gagner_la_fraise(equipe, chapitre, debut, mouvements, etape, itineraire):
    """Elle a touche la fraise, qui la suit : se poser sur un vrai sol sans mourir, jusqu'a ce qu'elle soit gagnee.

    D'abord quelques gestes simples, puis une vraie recherche vers un sol sur, et sinon vers la salle d'a cote
    (la fraise la suit d'une salle a l'autre).
    """
    fichier = os.path.join(DOSSIER, "essais", f"ch{chapitre}_{etape['fraise']}_fraise{etape['numero']}_gagnee.json")
    touche = equipe.essayer(debut, mouvements, [(1, [])])[0]
    arrivee = [(45, [])]
    sens = [[], ["L"], ["R"], ["L", "J"], ["R", "J"], ["J"], ["L", "U", "G"], ["R", "U", "G"]]
    elans = [["U"], ["U", "L"], ["U", "R"], ["L"], ["R"], ["D", "L"], ["D", "R"]]
    simples = [[(150, a)] for a in sens]
    simples += [[(n, a), (120, b)] for n in (12, 25, 45) for a in sens for b in sens[:5] if a != b]
    courts = simples[:]
    simples += [[(1, a), (14, [*e, "X"]), (120, b)] for a in sens[:3] for e in elans for b in sens[:3]]

    def gagnee(images):
        fin = images[-1]
        return fin["sol"] and fin["fraises"] < touche["fraises"] and not any(im["mort"] for im in images)

    def premier(avant, essais):
        """Le premier de ces essais qui gagne la fraise."""
        for k in range(0, len(essais), len(equipe.jeux)):
            lot = essais[k:k + len(equipe.jeux)]
            for essai, images in zip(lot, equipe.bras.map(lambda e: equipe.essayer(debut, avant, e + arrivee), lot)):
                if gagnee(images):
                    return essai
        return None

    def propositions():
        if os.path.exists(fichier):
            with open(fichier) as notes:
                yield premier(mouvements, [[(n, t) for n, t in json.load(notes)]])
        yield premier(mouvements, simples)
        nom = touche["salle"]
        salle = itineraire.salles[nom]
        murs = {autre: [m for a, p in itineraire.portes[nom] if a != autre for m in salle.barrieres(p)] for autre, _ in itineraire.portes[nom]}
        sols = tuple((c, r) for c in range(salle.larg) for r in range(salle.long - 1) if salle.libre(c, r) and (c, r + 1) in salle.mur)
        print("  fraise attrapee : je cherche ou me poser", flush=True)
        boussole = itineraire.boussole(nom, sols)
        boussole.murs = [m for liste in murs.values() for m in liste]
        def au_sol(im):
            return im["sol"] and im["salle"] == nom
        suite = chercher(equipe, debut, mouvements, touche, boussole, au_sol, secondes=20, paliers=0) if boussole.atteignable(touche) else None
        if suite:
            yield suite if premier(mouvements, [suite]) else None
        for autre, porte in itineraire.portes[nom]:
            boussole = itineraire.boussole(nom, porte)
            if not boussole.atteignable(touche):
                continue
            print(f"  fraise attrapee : je l'emmene dans la salle {autre}", flush=True)
            boussole.murs = fusionner(murs[autre] + salle.barrieres(porte))
            suite = chercher(equipe, debut, mouvements, touche, boussole, contre_la_sortie(salle, porte),
                             verifier=lambda im: im["salle"] == autre, secondes=60, paliers=2)
            if suite:
                fin = premier(mouvements + suite, courts)
                yield suite + fin if fin else None

    for essai in propositions():
        if essai:
            with open(fichier, "w") as notes:
                json.dump(essai, notes)
            print(f"  fraise {etape['numero']} de la salle {etape['fraise']} gagnee", flush=True)
            return mouvements + essai + arrivee
    return None


def conclure(equipe, debut, mouvements, etape):
    """Madeline est arrivee au but de l'etape : faire le geste qui la termine.

    Renvoie les mouvements jusqu'a ce qu'elle soit de nouveau libre, ou None si rien ne se passe.
    """
    verbe = verbe_de(etape)
    if verbe in ("cle", "verrou", "cristal"):       # la cle tourne et la porte disparait en 230 images : on attend la fin
        # (une cle touchee est gagnee : s'il y a des piquants juste a cote, on s'arrete tout de suite)
        for attente in (235,) if verbe == "verrou" else (10, 1):
            if not any(im["mort"] for im in equipe.essayer(debut, mouvements, [(attente, [])])):
                return mouvements + [(attente, [])]
        return None
    if verbe == "drapeau":              # elle a pose le pied a cote : c'est la qu'elle renaitra
        return mouvements + [(6, [])]
    if "vol" in etape:                  # une bulle rouge l'emporte, d'une salle a l'autre, jusqu'au premier mur
        depart = mouvements + [(40, ["R"])]
        images = equipe.essayer(debut, depart, [(900, [])])
        la = next((n for n, im in enumerate(images) if im["salle"] == etape["vol"] and im["mode"] == "StNormal" and im["sol"]), None)
        return depart + [(la + 10, [])] if la is not None and not any(im["mort"] for im in images[:la]) else None
    fins = [mouvements + etape.get("puis", [])]
    if verbe in ("bouton", "parler"):
        pose = se_poser(equipe, debut, mouvements)[0]
        geste = (15, ["D", "X"]) if verbe == "bouton" else (2, ["X"])
        # Le personnage fait les cent pas, le bouton est peut-etre a cote : plusieurs attentes, plusieurs places.
        fins = [pose + pas + [(attente, []), geste] for attente in (6, 60, 130)
                for pas in ([], [(8, ["R"])], [(8, ["L"])], [(14, ["R"])], [(14, ["L"])])]
    fin = None
    for k in range(0, len(fins), len(equipe.jeux)):
        lot = fins[k:k + len(equipe.jeux)]
        for essai, images in zip(lot, equipe.bras.map(lambda f: equipe.essayer(debut, f, [(60, [])]), lot)):
            if any(im["mode"] == "StDummy" for im in images) and not any(im["mort"] for im in images):
                fin = fin or essai
        if fin:
            break
    if fin is None:
        return None
    if etape.get("portee"):
        # L'autre Madeline l'envoie dans la zone suivante. En plein vol elles se parlent : on passe la conversation
        # (pas trop tot : le menu proposerait encore de recommencer la salle).
        images = equipe.essayer(debut, fin, [(500, [])])
        depart = next(n for n, im in enumerate(images) if im["mode"] == "StDummy")
        envol = next(n for n, im in enumerate(images) if n > depart and im["mode"] == "StSummitLaunch")
        if images[-1]["mode"] == "StDummy" and images[-1]["salle"] == images[envol]["salle"]:
            fin = fin + [(depart + 260, [])] + PASSER
        images = equipe.essayer(debut, fin, [(1500, [])])
        la = next(n for n, im in enumerate(images) if im["salle"] != images[0]["salle"] and im["mode"] == "StNormal" and im["sol"])
        return fin + [(la + 10, [])]
    if verbe != "bouton":
        return passer_la_scene(equipe, debut, fin, etape.get("ensuite"))
    # Les cartons s'envolent : impossible a passer, on attend qu'elle soit libre.
    images = equipe.essayer(debut, fin, [(400, [])])
    scene = next(n for n, im in enumerate(images) if im["mode"] == "StDummy")
    libre = next(n for n, im in enumerate(images) if n > scene and im["mode"] == "StNormal")
    return fin + [(libre + 10, [])]


def main():
    chapitre = lire_chapitre(sys.argv[1]) if len(sys.argv) > 1 else 1
    nombre = int(sys.argv[2]) if len(sys.argv) > 2 else 999
    etapes = CHAPITRES[chapitre]["etapes"]
    salles = salles_de(chapitre)
    debut = chargement(chapitre)
    mouvements, numero, venue, ici = charger(chapitre)
    equipe = Equipe()
    print(len(equipe.jeux), "fenetre(s) de jeu", flush=True)
    itineraire, prepare = None, None
    passages = {}       # combien de fois on arrive dans chaque salle, pendant une meme etape
    for _ in range(nombre):
        if numero == len(etapes):
            print(f"CHAPITRE {chapitre} TERMINE en {duree(mouvements)} images !")
            return
        etape = etapes[numero]
        but = salle_de(etape)
        if prepare != numero:
            itineraire = Itineraire(salles, but, cases_du_but(salles[but], etape), etape.get("reves", False),
                                    ce_qui_est_ouvert(etapes[:numero], salles), etape.get("closes", ()),
                                    CHAPITRES[chapitre].get("interdits", ()))
            prepare = numero
        # Le double n'apparait qu'une fois les blocs de reve actifs.
        mouvements = finir_salle(equipe, chapitre, debut, mouvements, itineraire, etape, etape.get("reves", False), venue)
        if mouvements is None:
            sys.exit("Au but, mais aucun chemin n'y mene depuis ici." if ici == but else "TERMINE sans succes : aucun chemin depuis cette salle.")
        arrivee = equipe.essayer(debut, mouvements, [(1, [])])[-1]
        if ici not in (None, arrivee["salle"]):
            venue = ici
        scene = arrivee["mode"] == "StDummy"
        if scene and not (arrivee["salle"] == but and {"scene", "evenement"} & set(etape)):
            mouvements = passer_la_scene(equipe, debut, mouvements)     # une scene en chemin
            arrivee = equipe.essayer(debut, mouvements, [(1, [])])[-1]
        elif arrivee["salle"] == but and (scene or itineraire.boussole(but, itineraire.buts).distance(arrivee) < 10):
            if "coeur" in etape:                # quand elle l'attrape, le jeu ralentit puis se fige sur un poeme
                fige = equipe.essayer(debut, mouvements, [(240, []), (20, ["L"]), (20, ["R"])])[240:]
                pris = len({im["x"] for im in fige}) == 1 and not fige[-1]["mort"]
                suite = mouvements + LIRE_LE_POEME if pris else None
            elif "fraise" in etape:
                suite = ramasser(equipe, chapitre, debut, mouvements, etape, itineraire)
            elif numero + 1 == len(etapes):     # la scene de fin : le chapitre est gagne
                suite = mouvements + etape.get("puis", []) + [(60, [])]
                if not any(im["mode"] in (etape.get("fin", "StDummy"), "StElan") for im in equipe.essayer(debut, suite[:-1], suite[-1:])):
                    suite = None
            else:
                suite = conclure(equipe, debut, mouvements, etape)
            if suite is None:
                with open(os.path.join(DOSSIER, "essais", "presque.json"), "w") as fichier:
                    json.dump(mouvements, fichier)
                sys.exit("Au but, mais rien ne se passe.")
            mouvements, numero = suite, numero + 1
            print(f"ETAPE {numero} sur {len(etapes)} finie", flush=True)
            if numero < len(etapes):
                arrivee = equipe.essayer(debut, mouvements, [(1, [])])[-1]
        if CHAPITRES[chapitre].get("par_salles") and numero < len(etapes) and arrivee["mode"] != "StDummy":
            mouvements = renaitre(equipe, debut, mouvements)
        enregistrer(chapitre, debut, mouvements, arrivee["salle"], numero, venue)
        ici = arrivee["salle"]
        passages[(numero, ici)] = passages.get((numero, ici), 0) + 1
        if passages[(numero, ici)] > 8:
            sys.exit(f"Je tourne en rond : deja {passages[(numero, ici)]} fois dans la salle {ici}. TERMINE sans succes.")


if __name__ == "__main__":
    main()
