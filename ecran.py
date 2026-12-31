"""Regarde la fenetre de Celeste : filme, et lit le chrono du jeu en haut a gauche.

Le chrono avance de 17 millisemes a chaque image : le lire, c'est connaitre le numero de l'image.
"""
import os
import threading
import time

import AppKit
import CoreMedia
import numpy as np
import objc
import Quartz
import ScreenCaptureKit as SCK
from Foundation import NSObject

AppKit.NSApplication.sharedApplication()
DOSSIER = os.path.dirname(os.path.abspath(__file__))
# Taille de la fenetre pour laquelle les positions ci-dessous sont justes (WindowScale 2).
TAILLE = (960, 568)
LIGNES, COLONNES = (59, 73), (86, 100, 113)      # les trois petits chiffres du chrono
DECALAGE = 21
HEURE = 46          # au bout d'une heure, "1:" s'ajoute devant
BANDE = 142      # la ou s'arrete la bande noire du chrono
MODELES = np.load(os.path.join(DOSSIER, "chiffres.npy")).astype(np.float32)
AUTOUR = np.pad(MODELES > 60, ((0, 0), (1, 1), (1, 1)))       # chaque chiffre et son lisere noir, sans le decor
AUTOUR = np.any([AUTOUR[:, 1 + dy:15 + dy, 1 + dx:13 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)], axis=0)
IMAGE_DE = {17 * n % 1000: n for n in range(1000)}   # "...924" -> image 172 (modulo 1000)


BLANC = float(np.mean([np.percentile(modele, 96) for modele in MODELES]))      # la couleur ordinaire des chiffres


def lire_chrono(photo):
    """Numero de l'image du jeu (modulo 1000), ou None si le chrono n'est pas lisible.

    Apres dix minutes, un chiffre de plus pousse les autres vers la droite."""
    numero = _lire_a(photo, 0)
    if numero is None:
        numero = _lire_a(photo, DECALAGE)
    return _lire_heure(photo) if numero is None else numero


def _lire_heure(photo):
    """Au-dela d'une heure, les trois petits chiffres sont hors de la bande noire, en plein decor.

    Les grands chiffres donnent leur couleur ; on ne compare ensuite que chaque chiffre et son lisere."""
    zone = photo[LIGNES[0] - 4:LIGNES[1], :176, 2].astype(np.float32)      # le rouge : le decor de Farewell est bleu
    clair = 0.8 * float(np.percentile(zone[:, 20:123], 96))
    if clair < 40 or zone[4:12, :18].mean() > 25:      # pas de bande noire : pas de chrono
        return None
    zone = np.minimum(zone[4:] / clair, 1.1)
    millisemes = 0
    for colonne in COLONNES:
        notes = []
        for modele, autour in zip(MODELES, AUTOUR):
            masque, trait = autour[:, 1:11], modele[:, 1:11] / BLANC
            notes.append(min(((zone[:, x + 1:x + 11] - trait)[masque] ** 2).mean()
                             for x in range(colonne + HEURE - 2, colonne + HEURE + 3)))
        ordre = np.argsort(notes)
        if notes[ordre[0]] > 0.13 or notes[ordre[1]] < 1.18 * notes[ordre[0]]:
            return None
        millisemes = millisemes * 10 + int(ordre[0])
    return IMAGE_DE.get(millisemes)


def _lire_a(photo, decalage):
    zone = photo[LIGNES[0]:LIGNES[1], :176, :3].astype(np.float32).mean(-1)
    # Partie d'un point de passage, la course ne compte pas : le jeu ecrit alors son chrono en gris. On le ramene au blanc.
    gris = np.percentile(zone[:, COLONNES[0] + decalage:COLONNES[1] + decalage + 11], 96)
    if 60 < gris < 0.8 * BLANC:
        zone = zone * (BLANC / gris)
    millisemes = 0
    for colonne in COLONNES:
        x0 = colonne + decalage
        cases = [zone[:, x + 1:x + 11] for x in range(x0 - 2, x0 + 3)]
        notes = [min(((case - modele[:, 1:11]) ** 2).mean() for case in cases) for modele in MODELES]
        ordre = np.argsort(notes)
        if notes[ordre[0]] > 900 or notes[ordre[1]] < 2 * notes[ordre[0]]:
            if colonne + decalage < 120:
                return None
            # Le dernier chiffre deborde de la bande noire : on ne compare que lui, sans ce qui l'entoure.
            notes = [min(((case - modele[:, 1:11])[autour[:, 1:11]] ** 2).mean() for case in cases)
                     for modele, autour in zip(MODELES, AUTOUR)]
            ordre = np.argsort(notes)
            if notes[ordre[0]] > 2500 or notes[ordre[1]] < 1.3 * notes[ordre[0]]:
                # Sur un fond clair, son lisere se perd aussi : hors de la bande, on ne garde que le trait du chiffre.
                notes = [min(((np.minimum(case, BLANC) - modele[:, 1:11])[trait[:, 1:11] | (autour[:, 1:11] & (np.arange(x + 1, x + 11) < BANDE))] ** 2).mean()
                             for case, x in zip(cases, range(x0 - 2, x0 + 3))) for modele, autour, trait in zip(MODELES, AUTOUR, MODELES > 60)]
                ordre = np.argsort(notes)
                if notes[ordre[0]] > 2500 or notes[ordre[1]] < 1.3 * notes[ordre[0]]:
                    return None
        millisemes = millisemes * 10 + int(ordre[0])
    return IMAGE_DE[millisemes]


def fenetre_devant():
    """Le programme (pid) dont la fenetre est au premier plan."""
    for f in Quartz.CGWindowListCopyWindowInfo(17, 0):
        if f["kCGWindowLayer"] == 0:
            return int(f["kCGWindowOwnerPID"])
    return None


def mettre_devant(pid):
    AppKit.NSRunningApplication.runningApplicationWithProcessIdentifier_(pid).activateWithOptions_(3)
    limite = time.time() + 5
    while fenetre_devant() != pid and time.time() < limite:
        time.sleep(0.1)
    return fenetre_devant() == pid


class Recepteur(NSObject):
    """Recoit les images envoyees par macOS."""

    def stream_didOutputSampleBuffer_ofType_(self, flux, tampon, sorte):
        image = CoreMedia.CMSampleBufferGetImageBuffer(tampon)
        if image is None:
            return
        Quartz.CVPixelBufferLockBaseAddress(image, 1)
        try:
            hauteur, largeur = Quartz.CVPixelBufferGetHeight(image), Quartz.CVPixelBufferGetWidth(image)
            pas = Quartz.CVPixelBufferGetBytesPerRow(image)
            adresse = Quartz.CVPixelBufferGetBaseAddress(image)
            octets = np.frombuffer(objc.varlist.as_buffer(adresse, hauteur * pas), np.uint8)
            photo = octets.reshape(hauteur, pas)[:, :largeur * 4].reshape(hauteur, largeur, 4)
            self.photos.append((time.perf_counter(), self.garder(photo).copy()))
        finally:
            Quartz.CVPixelBufferUnlockBaseAddress(image, 1)


class Film:
    """with Film(pid) as film: ...   ->   film.photos = [(instant, pixels), ...]

    garder : ce qu'on conserve de chaque image (toute la fenetre prendrait trop de memoire).
    """

    def __init__(self, pid, par_seconde=120, garder=lambda photo: photo):
        contenu = {}
        self._attendre(lambda fini: SCK.SCShareableContent.
                       getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(
                           True, True, lambda c, e: self._noter(contenu, c, e, fini)))
        if not contenu.get("c"):
            raise SystemExit("macOS refuse la capture d'ecran : " + str(contenu.get("e")))
        fenetres = [f for f in contenu["c"].windows()
                    if f.owningApplication() and f.owningApplication().processID() == pid]
        fenetre = max(fenetres, key=lambda f: f.frame().size.width * f.frame().size.height)
        self.taille = (int(fenetre.frame().size.width), int(fenetre.frame().size.height))
        reglages = SCK.SCStreamConfiguration.alloc().init()
        reglages.setWidth_(self.taille[0])
        reglages.setHeight_(self.taille[1])
        reglages.setShowsCursor_(False)
        reglages.setMinimumFrameInterval_(CoreMedia.CMTimeMake(1, par_seconde))
        reglages.setQueueDepth_(8)
        reglages.setPixelFormat_(Quartz.kCVPixelFormatType_32BGRA)
        self.recepteur = Recepteur.alloc().init()
        self.photos = self.recepteur.photos = []
        self.recepteur.garder = garder
        filtre = SCK.SCContentFilter.alloc().initWithDesktopIndependentWindow_(fenetre)
        self.flux = SCK.SCStream.alloc().initWithFilter_configuration_delegate_(filtre, reglages, None)
        self.flux.addStreamOutput_type_sampleHandlerQueue_error_(self.recepteur, 0, None, None)

    @staticmethod
    def _noter(contenu, c, e, fini):
        contenu["c"], contenu["e"] = c, e
        fini.set()

    @staticmethod
    def _attendre(action):
        fini = threading.Event()
        action(fini)
        fini.wait(6)

    @staticmethod
    def _signaler(erreur, fini):
        if erreur:
            print("capture d'ecran :", erreur)
        fini.set()

    def __enter__(self):
        self._attendre(lambda fini: self.flux.startCaptureWithCompletionHandler_(
            lambda e: self._signaler(e, fini)))
        return self

    def __exit__(self, *_):
        self._attendre(lambda fini: self.flux.stopCaptureWithCompletionHandler_(
            lambda e: self._signaler(e, fini)))
