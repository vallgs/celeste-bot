def ligne(image, touches):
    texte = ",".join(touches)
    if not touches:
        return f"{image}"
    return f"{image},{texte}"


print(ligne(20, ["R", "J"]))
print(ligne(10, ["R"]))
print(ligne(60, []))