#!/bin/bash
# pause.sh stop|cont : met en pause / relance les recherches du simulateur pendant que le vrai jeu joue
[ "$1" = stop ] && pkill -STOP -x chercher || pkill -CONT -x chercher
pgrep -x chercher | wc -l
