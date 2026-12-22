def ligne(image, touches):
    texte = ",".join(touches)
    if not touches:
        return f"{image}"
    return f"{image},{texte}"

debut = """RecordCount: 1

console load 1
   1

#Start
"""

mouvements = [
    (88, []),
    (10, ["R"]),
    (20, ["R", "J"]),
    (20, ["R"]),
    (60, [])
]

with open("salle1.tas", "w") as fichier:
    fichier.write(debut)
    for image, touches in mouvements:
        fichier.write(ligne(image, touches) + "\n")
