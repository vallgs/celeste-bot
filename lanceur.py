"""lanceur.py <programme> [arguments] : demarre un jeu comme le Finder le ferait, avec le statut d'application.

Lance depuis un script, Celeste n'est qu'un programme parmi d'autres : des que le Mac est charge, macOS l'interrompt
jusqu'a 10 ms (mesure le 29 decembre), et une touche tombe sur la mauvaise image. Avec ce statut, plus d'interruption.
"""
import ctypes
import os
import sys

APPLICATION, INTERFACE, REMPLACER = 0x100, 2, 0x40      # les memes reglages que "taskpolicy -a" ; REMPLACER : prend la place de ce script

systeme = ctypes.CDLL("/usr/lib/libSystem.dylib", use_errno=True)
programme = os.path.abspath(sys.argv[1])
arguments = (ctypes.c_char_p * (len(sys.argv)))(*[a.encode() for a in [programme, *sys.argv[2:]]], None)
if os.path.exists(os.environ.get("PRIORITE", "")):       # outils_mac/priorite.c, s'il est compile : le fil principal reste en priorite "interface"
    os.environ["DYLD_INSERT_LIBRARIES"] = os.environ["PRIORITE"]
milieu = [f"{nom}={valeur}".encode() for nom, valeur in os.environ.items()]
milieu = (ctypes.c_char_p * (len(milieu) + 1))(*milieu, None)
reglages, pid = ctypes.c_void_p(), ctypes.c_int()
systeme.posix_spawnattr_init(ctypes.byref(reglages))
erreur = systeme.posix_spawnattr_setprocesstype_np(ctypes.byref(reglages), APPLICATION)
erreur = erreur or systeme.posix_spawnattr_set_darwin_role_np(ctypes.byref(reglages), INTERFACE)
systeme.posix_spawnattr_setflags(ctypes.byref(reglages), ctypes.c_short(REMPLACER))
erreur = erreur or systeme.posix_spawn(ctypes.byref(pid), programme.encode(), None, ctypes.byref(reglages), arguments, milieu)
sys.exit(f"Impossible de demarrer {programme} : erreur {erreur}")
