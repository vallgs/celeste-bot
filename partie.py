"""Ouvre un Celeste normal pour le bot : sans le mod TAS, dans un dossier de sauvegarde a part.

La premiere fois, il copie la sauvegarde du joueur (prologue deja fini). Ensuite le bot avance
dans sa propre partie, partie/Saves/0.celeste : celle du joueur n'est jamais ouverte.

    .venv/bin/python partie.py         ouvre le jeu
    .venv/bin/python partie.py stop    le ferme
"""
import os
import re
import shutil
import signal
import subprocess
import sys
import time

from copies import RESSOURCES, SAUVEGARDES

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "partie")
PID = os.path.join(DOSSIER, "pid")

REGLAGES = {
    "settings.celeste": {
        r"<WindowScale>\d+": "<WindowScale>2", r"<Fullscreen>\w+": "<Fullscreen>false",
        r"<LaunchInDebugMode>\w+": "<LaunchInDebugMode>false",     # une partie normale
        # sans synchro verticale, le jeu calcule ses images a l'heure au lieu d'attendre l'ecran : les touches tombent juste
        r"<VSync>\w+": "<VSync>false",
        r"<SpeedrunClock>\w+": "<SpeedrunClock>true",       # le chrono du chapitre, pour se caler
        r"(<Jump>\s*<Keyboard>\s*<Keys>C</Keys>)": r"\1\n      <Keys>K</Keys>",
        r"(<Dash>\s*<Keyboard>\s*<Keys>X</Keys>)": r"\1\n      <Keys>S</Keys>\n      <Keys>N</Keys>",
        # (X sert aussi a "parler" : pres de jumelles, le jeu prendrait le dash pour une demande de regarder. N ne fait que dasher.)
        # le demi-dash (dash accroupi) n'a pas de touche au depart : les trajets de communaute.py s'en servent
        r"(<DemoDash>\s*)<Keyboard />": r"\1<Keyboard>\n      <Keys>F</Keys>\n      <Keys>B</Keys>\n    </Keyboard>"},
    "modsettings-Everest.celeste": {
        r"DebugModeInEverest: \w+": "DebugModeInEverest: false",
        r"LaunchWithoutIntro: \w+": "LaunchWithoutIntro: true"},
}


def pid_du_jeu():
    """Le programme qui possede la fenetre (Everest se relance lui-meme une fois)."""
    if not os.path.exists(PID):
        return None
    with open(PID) as fichier:
        pere = fichier.read().strip()
    enfants = subprocess.run(["pgrep", "-P", pere], capture_output=True, text=True).stdout.split()
    if enfants:
        return int(enfants[0])
    vivant = subprocess.run(["ps", "-o", "comm=", "-p", pere], capture_output=True, text=True).stdout
    return int(pere) if "Celeste" in vivant else None


def ouvrir():
    saves = os.path.join(DOSSIER, "Saves")
    os.makedirs(saves, exist_ok=True)
    if not os.path.exists(os.path.join(saves, "0.celeste")):
        shutil.copy2(os.path.join(SAUVEGARDES, "0.celeste"), saves)
    for nom, changements in REGLAGES.items():
        with open(os.path.join(SAUVEGARDES, nom)) as fichier:
            texte = fichier.read()
        for avant, apres in changements.items():
            texte, combien = re.subn(avant, apres, texte)
            if not combien:
                raise SystemExit(f"Reglage introuvable dans {nom} : {avant}")
        with open(os.path.join(saves, nom), "w") as fichier:
            fichier.write(texte)
    sans_tas = os.path.join(DOSSIER, "sans-tas.txt")
    with open(sans_tas, "w") as fichier:
        fichier.write("CelesteTAS.zip\n")
    milieu = dict(os.environ, EVEREST_SAVEPATH=DOSSIER, EVEREST_LOG_FILENAME="log-partie.txt",
                  SteamAppId="504230", SteamGameId="504230",
                  PRIORITE=os.path.join(os.path.dirname(DOSSIER), "outils_mac", "priorite.dylib"),
                  DYLD_LIBRARY_PATH=os.path.join(RESSOURCES, "lib64-osx") + ":")      # Everest se relancerait pour l'ajouter
    with open(os.path.join(DOSSIER, "sortie.txt"), "w") as sortie:
        # (voir lanceur.py : sans le statut d'application, macOS interrompt le jeu des que le Mac est charge)
        jeu = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(DOSSIER), "lanceur.py"), "./Celeste", "--disable-splash", "--blacklist", sans_tas], cwd=RESSOURCES,
                               env=milieu, stdout=sortie, stderr=sortie, start_new_session=True)
    with open(PID, "w") as fichier:
        fichier.write(str(jeu.pid))
    limite = time.time() + 60
    while time.time() < limite:
        with open(os.path.join(DOSSIER, "sortie.txt")) as fichier:
            if "DONE LOADING" in fichier.read():
                return pid_du_jeu()
        time.sleep(0.5)
    raise SystemExit("Le jeu ne s'est pas ouvert.")


def fermer():
    if os.path.exists(PID):
        with open(PID) as fichier:
            try:
                os.killpg(int(fichier.read()), signal.SIGTERM)
            except ProcessLookupError:
                pass
        os.remove(PID)


if __name__ == "__main__":
    if sys.argv[1:] == ["stop"]:
        fermer()
    elif sys.argv[1:]:
        raise SystemExit("Usage : python3 partie.py        (ouvrir)\n        python3 partie.py stop   (fermer)")
    elif os.path.exists(PID):       # deux jeux sur la meme sauvegarde se marcheraient dessus
        raise SystemExit("La partie du bot est deja ouverte : python3 partie.py stop pour la fermer.")
    else:
        print("Celeste est ouvert, programme", ouvrir())
