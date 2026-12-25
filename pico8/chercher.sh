#!/bin/sh
# chercher.sh : cherche le chemin de chaque salle, une a la fois. Le grand coffre (salle 21) donne le deuxieme elan.
cd "$(dirname "$0")"
mkdir -p trajets
for s in $(seq 0 30); do
  [ -s trajets/$s.txt ] && continue
  e=1; [ $s -gt 21 ] && e=2
  for k in 60 300 1500; do nice -n 15 ./classique carte.txt $s $e 3 $k > trajets/$s.txt 2>> trajets/journal.txt && break; rm -f trajets/$s.txt; done
done
echo FINI >> trajets/journal.txt
