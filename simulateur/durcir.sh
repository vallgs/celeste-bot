#!/bin/bash
# durcir.sh <monde> <solution> <secondes> [fin] : 3 renforcements en parallele, on garde le meilleur
for s in 1 2 3; do cp "$2" "$2.$s"; ./simulateur/chercher "$1" - $s $3 "$2.$s" ${4:--1} > "$2.$s.log" & done; wait
m=$(for s in 1 2 3; do echo "$(sed 's/.*-> \([0-9.]*\),.*/\1/' "$2.$s.log") $s"; done | sort -rn | head -1); cp "$2.${m#* }" "$2"; echo "$1 : $(cat "$2.${m#* }.log")"; rm -f "$2".[123] "$2".[123].log
