"""Lance des copies du jeu, muettes et isolees, pour faire plusieurs essais a la fois.

Chaque copie a son propre dossier de sauvegarde : la vraie partie n'est jamais touchee.
Usage : python3 copies.py 3      (en lancer 3)
        python3 copies.py stop   (les fermer)
"""
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request

RESSOURCES = os.path.expanduser(
    "~/Library/Application Support/Steam/steamapps/common/Celeste/Celeste.app/Contents/Resources")
SAUVEGARDES = os.path.expanduser("~/Library/Application Support/Celeste/Saves")
DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "copies")
PORT = 32280

REGLAGES = {
    "settings.celeste": {r"<WindowScale>\d+": "<WindowScale>1", r"<MusicVolume>\d+": "<MusicVolume>0",
                         r"<SFXVolume>\d+": "<SFXVolume>0", r"<Fullscreen>\w+": "<Fullscreen>false",
                         # sans VSync, les copies tournent meme quand l'ecran est en veille
                         r"<VSync>\w+": "<VSync>false"},
    "modsettings-Everest.celeste": {r"LaunchWithoutIntro: \w+": "LaunchWithoutIntro: true",
                                    r"DiscordRichPresence: \w+": "DiscordRichPresence: false",
                                    r"OpenErrorLogOnCrash: \w+": "OpenErrorLogOnCrash: false",
                                    # ne charger une image que quand on la voit : beaucoup moins de memoire
                                    r"(LazyLoading\w*): \w+": r"\1: true"},
    "modsettings-CelesteTAS.celeste": {r"LaunchStudioAtBoot: \w+": "LaunchStudioAtBoot: false",
                                       r"AttemptConnectStudio: \w+": "AttemptConnectStudio: false",
                                       # ce que le bot veut lire en plus a chaque image : combien de temps elle peut
                                       # encore voler avec une plume, et si elle est en train de se transformer
                                       r"(?m)^InfoCustomTemplate:.*\n(?:[ \t]+.*\n|\n)*":
                                       "InfoCustomTemplate: 'Vol: {Player.starFlyTimer} {Player.starFlyTransforming} Kevin: {CrushBlock.crushDir} Dashs: {Player.Dashes} Elan: {BadelineBoost.nodeIndex}/{BadelineBoost.nodes.Length} Noyau: {Level.CoreMode}" + os.environ.get("INFO_PLUS", "") + "'\n"},
}


def repond(port):
    try:
        urllib.request.urlopen(f"http://localhost:{port}/tas/info", timeout=2).read()
        return True
    except OSError:
        return False


def actives():
    """Les ports des copies qui repondent."""
    return [PORT + n for n in range(1, 9) if repond(PORT + n)]


def ouverte(n):
    """La copie n tourne-t-elle deja ? (meme en pause, quand elle ne repond plus)"""
    try:
        with open(os.path.join(DOSSIER, str(n), "pid")) as fichier:
            os.killpg(int(fichier.read()), 0)
        return True
    except (OSError, ValueError):
        return False


def lancer(n):
    dossier = os.path.join(DOSSIER, str(n))
    os.makedirs(os.path.join(dossier, "Saves"), exist_ok=True)
    for nom, changements in REGLAGES.items():
        with open(os.path.join(SAUVEGARDES, nom)) as fichier:
            texte = fichier.read()
        for avant, apres in changements.items():
            texte = re.sub(avant, apres, texte)
        texte = re.sub(r"DebugRCPort: \d+", f"DebugRCPort: {PORT + n}", texte)
        with open(os.path.join(dossier, "Saves", nom), "w") as fichier:
            fichier.write(texte)
    milieu = dict(os.environ, EVEREST_SAVEPATH=dossier, EVEREST_LOG_FILENAME=f"log-copie{n}.txt",
                  EVEREST_SKIP_REQUEST_FOCUS_AFTER_SPLASH="1", SteamAppId="504230", SteamGameId="504230")
    with open(os.path.join(dossier, "sortie.txt"), "w") as sortie:
        copie = subprocess.Popen(["./Celeste", "--disable-splash"], cwd=RESSOURCES, env=milieu,
                                 stdout=sortie, stderr=sortie, start_new_session=True)
    with open(os.path.join(dossier, "pid"), "w") as fichier:
        fichier.write(str(copie.pid))


def arreter(numeros=None):
    """Ferme les copies lancees par ce programme (toutes, ou seulement celles demandees)."""
    if not os.path.isdir(DOSSIER):
        return
    for n in map(str, numeros) if numeros else os.listdir(DOSSIER):
        pid = os.path.join(DOSSIER, n, "pid")
        if os.path.exists(pid):
            with open(pid) as fichier:
                try:
                    os.killpg(int(fichier.read()), signal.SIGKILL)
                except ProcessLookupError:
                    pass
            os.remove(pid)


def memoire(port):
    """La memoire que prend une copie, en Mo (y compris ce que le Mac a mis de cote sur le disque)."""
    try:
        with open(os.path.join(DOSSIER, str(port - PORT), "pid")) as fichier:
            groupe = fichier.read().strip()
    except OSError:
        return 0
    total = 0
    for pid in subprocess.run(["pgrep", "-g", groupe], capture_output=True, text=True).stdout.split():
        sortie = subprocess.run(["top", "-l", "1", "-pid", pid, "-stats", "mem"], capture_output=True, text=True).stdout
        nombre = re.match(r"(\d+)([KMG])", sortie.split()[-1]) if sortie.split() else None
        if nombre:
            total += int(nombre[1]) * {"K": 1 / 1024, "M": 1, "G": 1024}[nombre[2]]
    return round(total)


def age(port):
    """Depuis combien de secondes cette copie est-elle ouverte ?"""
    try:
        return time.time() - os.path.getmtime(os.path.join(DOSSIER, str(port - PORT), "pid"))
    except OSError:
        return 0


def relancer(port):
    arreter([port - PORT])
    time.sleep(1)
    lancer(port - PORT)
    limite = time.time() + 90
    while not repond(port) and time.time() < limite:
        time.sleep(1)
    time.sleep(2)


if __name__ == "__main__":
    if sys.argv[1:] == ["stop"]:
        arreter()
    else:
        voulu = int(sys.argv[1]) if len(sys.argv) > 1 else 3
        for n in range(1, voulu + 1):
            if not ouverte(n):
                lancer(n)
        limite = time.time() + 60
        while len(actives()) < voulu and time.time() < limite:
            time.sleep(1)
        print("Copies pretes :", actives())
