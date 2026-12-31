# celeste-bot

Un bot qui joue à [Celeste](https://www.celestegame.com/) sur Mac et qui a débloqué les **32 succès Steam sur 32** le 30 décembre 2026.

Il cherche les mouvements tout seul, puis les joue dans le vrai jeu avec de vraies touches de clavier, à l'image près (il y en a 60 par seconde). C'est mon premier projet perso en dehors de l'école.

Les passages les plus durs viennent de la communauté TAS de Celeste : le tableau et les [crédits](#crédits) disent lesquels.

## Qui a trouvé quoi

| Succès | D'où viennent les mouvements |
| --- | --- |
| Chapitres 1 à 7, cassettes, cœurs 1 à 6, faces B 1 à 4 et 6, première médaille des fraises, mini-jeu caché PICO-8 (21 succès) | Trouvés par le bot, avec quelques salles réglées à la main |
| Faces B 5 et 7, cœur 7, deuxième médaille des fraises, « Gain de 1 ! » (5 succès) | TAS de la communauté, adaptés pour être joués au clavier |
| Cœur 8, face B 8, faces C | Surtout notre simulateur, guidé par les TAS de la communauté ; la face C 8 rejoue un de ces TAS |
| 175 fraises | Un mélange des trois |
| Farewell | Notre simulateur, guidé par les TAS de la communauté et, pour les deux dernières grandes salles, par des vidéos de joueurs |
| Fraise de lune | Pareil jusqu'à la dernière salle, qui rejoue un TAS de la communauté |

Un TAS (« tool-assisted speedrun ») est une partie préparée image par image avec des outils.

## Comment ça marche

1. **Chercher.** Le mod CelesteTAS fait tourner des copies du jeu, chacune avec son propre dossier de sauvegarde. `bot.py` y essaie des milliers de mouvements, garde les meilleurs et avance salle par salle.
2. **Simuler.** Pour les salles trop dures, `simulateur/madeline.c` recopie les règles du jeu en C : la course, les sauts, les dashs, les blocs, les méduses, le vent. Il essaie des millions d'images par minute. Chaque trajet trouvé est ensuite vérifié dans une copie du jeu.
3. **Jouer.** `partie.py` ouvre le jeu **sans** le mod TAS, avec une partie réservée au bot. Le programme filme la fenêtre, lit le chrono du jeu pour savoir à quelle image il en est, et envoie chaque touche au milieu de la bonne image.
4. **Recommencer.** Si Madeline quitte le trajet, il le voit au chrono, recommence la salle et réessaie.

### Les règles du jeu

- Pas de mode assisté, pas de sauvegarde modifiée, pas de succès débloqué directement.
- CelesteTAS bloque les succès quand il joue, et ce blocage n'a pas été contourné : le mod sert à chercher, jamais à jouer la vraie partie.
- Une exception, par erreur : le succès du chapitre 3 s'est d'abord débloqué pendant une répétition au clavier sur une copie du jeu. Le chapitre a ensuite été fini normalement dans la vraie partie.

## Les fichiers

| Fichier | Rôle |
| --- | --- |
| `tas.py`, `game.py` | Les premiers pas : écrire un script de mouvements, le lancer, lire la position de Madeline |
| `bot.py` | La recherche des mouvements, chapitre par chapitre |
| `copies.py` | Les copies du jeu utilisées pour les essais |
| `cartes.py` | La lecture des cartes du jeu |
| `ecran.py` | La capture de la fenêtre et la lecture du chrono |
| `clavier.py`, `frappe.py`, `frappe_longue.py` | L'envoi des touches au bon moment |
| `partie.py`, `lanceur.py` | L'ouverture du vrai jeu, sans le mod TAS |
| `salles.py` | Jouer un chapitre salle par salle, en reprenant celle qui rate |
| `communaute.py` | Jouer au clavier un trajet venu de la communauté ou du simulateur |
| `monstre.py` | Le passage du chapitre 5 où l'on joue le monstre |
| `succes.py` | La liste des succès déjà obtenus (lecture seule) |
| `simulateur/` | La copie des règles du jeu en C, et les recherches qui s'en servent |
| `outils_mac/` | Un réglage de priorité pour que le jeu ne saute pas d'images |
| `pico8/` | Le mini-jeu caché, recopié en C, et le chemin de chacune de ses salles |
| `solutions/` | Les trajets trouvés par le bot |

## L'essayer

Testé sur un seul Mac (MacBook Air M1), avec Celeste 1.4.0.0 de Steam et Python 3.12.

Il faut :

- Celeste sur Steam, avec le prologue terminé dans la première sauvegarde ;
- [Everest](https://everestapi.github.io/) et le mod [CelesteTAS](https://github.com/EverestAPI/CelesteTAS-EverestInterop) ;
- les outils de développement d'Apple (`clang`) pour le simulateur ;
- l'autorisation d'enregistrer l'écran et de contrôler le Mac (Réglages > Confidentialité et sécurité) pour l'application qui lance Python.

Le simulateur s'attend à trouver le projet dans `~/Developer/celeste-bot`.

```bash
git clone https://github.com/vallgs/celeste-bot.git ~/Developer/celeste-bot
cd ~/Developer/celeste-bot
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
bash simulateur/compiler.sh
clang -O2 -arch x86_64 -dynamiclib -o outils_mac/priorite.dylib outils_mac/priorite.c
```

La dernière ligne est facultative : elle évite que macOS interrompe le jeu quand le Mac est chargé.

Chercher le chapitre 1 avec trois copies du jeu :

```bash
.venv/bin/python copies.py 3
.venv/bin/python bot.py 1
.venv/bin/python copies.py stop
```

Le jouer dans le vrai jeu (ouvrir le jeu, aller au début du chapitre, puis lancer le bot) :

```bash
.venv/bin/python partie.py
.venv/bin/python clavier.py 1
.venv/bin/python partie.py stop
```

À partir du chapitre 5, `salles.py 5` remplace `clavier.py` : une salle ratée se rejoue sans tout recommencer.

### Ce qui n'est pas dans le dépôt

- Les fichiers de la communauté et les trajets qui en sont tirés : leur dépôt n'a pas de licence, ils ne sont donc pas recopiés ici. `communaute.py` ne marche pas sans eux.
- Les salles extraites du jeu, les sauvegardes et une partie des petits outils de mise au point. Certains scripts de `simulateur/` en ont besoin : ils sont là pour être lus plus que pour être relancés tels quels.

## Crédits

**Les TAS de la communauté.** Merci aux auteurs de [VampireFlower/CelesteTAS](https://github.com/VampireFlower/CelesteTAS), sans qui les 32 succès n'auraient pas été atteints : VampireFlower, UltraMarlin, EuniverseCat, ShootMe, Ayalyyn, clementgallet, artiwr, fishmcmuffins, Kataiser, Lmjacks, chillypepper et [tous les autres](https://github.com/VampireFlower/CelesteTAS/graphs/contributors).

**Les vidéos** qui ont montré le chemin dans les dernières salles de Farewell :

- [celeste farewell final room clear](https://www.youtube.com/watch?v=jQUw0iaL3d0), de silverwoodwitch ;
- [Celeste | Farewell Full Clear (Last rooms)](https://www.youtube.com/watch?v=9a1GTHmS5bQ), de Nooby Fat O, avec le chemin de la fraise de lune ;
- [Celeste - Chapter 9 Farewell Walkthrough Part 5](https://www.youtube.com/watch?v=2LmXydG0878), de Minimal Game Guides.

**Les outils** : [Everest](https://github.com/EverestAPI/Everest) et [CelesteTAS-EverestInterop](https://github.com/EverestAPI/CelesteTAS-EverestInterop), par l'équipe EverestAPI et leurs contributeurs.

**Le jeu** : Celeste, de Maddy Thorson, Noel Berry et toute l'équipe d'Extremely OK Games. Ce projet n'est pas lié à eux.

**Le code** : par [vallgs](https://github.com/vallgs), avec l'aide de Claude (Anthropic), qui a écrit la plus grande partie du bot et du simulateur.

## Licence

Le code est sous [licence MIT](LICENSE) : tu peux l'utiliser, le modifier et le partager, à condition de garder la mention de l'auteur.

- `pico8/classique.c` recopie en C le mini-jeu caché, dont [le code](https://github.com/NoelFB/Celeste/tree/master/Source/PICO-8) a été publié par Noel Berry, lui aussi sous [licence MIT](pico8/LICENSE).
- `simulateur/` refait en C les règles du jeu. [Le code de Madeline](https://github.com/NoelFB/Celeste/tree/master/Source/Player) a été publié de la même façon.
- Le jeu Celeste, son nom et ses images ne sont pas couverts par cette licence, y compris les petites captures d'écran rangées dans `solutions/`.
