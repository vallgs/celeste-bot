"""comparer.py <salle> : ma copie et le vrai mini-jeu, image par image ; s'arrete a la premiere difference."""
import subprocess, sys
from verifier import *
n = int(sys.argv[1])
attente, suite = trajet(n)
elans = "2" if n > 21 else "1"
r = subprocess.run([os.path.join(ICI, "classique"), os.path.join(ICI, "carte.txt"), str(n), elans, "rejouer"],
                   stdin=open(os.path.join(ICI, "trajets", f"{n}.txt")), capture_output=True, text=True).stdout.splitlines()
vrai = essayer(n, 0, [(2 * attente + 2, [])] + [(2 * i, noms(t)) for i, t in suite], apres=6)[2 * attente + 2:]
dernieres = []
for i, l in enumerate(r):
    m = l.split()
    v = vrai[2 * i].split()
    v = v[v.index("player") + 2:][:4] if "player" in v else None
    pareil = v and abs(float(v[0]) - float(m[2])) < .5 and abs(float(v[1]) - float(m[3])) < .5
    dernieres.append(("  " if pareil else "! ") + l + "   | vrai " + " ".join(v or [vrai[2 * i][-60:]]))
    if not pareil:
        break
print("\n".join(dernieres[-14:]))
