#!/bin/bash
# compiler.sh : chercher (rapide), chercher_g (tres longues salles) et rejouer
cd "$(dirname "$0")"; for x in "chercher c3" "chercher_g c4 -DMB=34 -DMR=48 -DMLU=24" "suivre s4 -DMB=34 -DMR=48 -DMLU=24" "chercher_x c6 -DMB=34 -DMR=48 -DMLU=70 -DMME=8" "suivre_x s6 -DMB=34 -DMR=48 -DMLU=70 -DMME=8" "raccord s5 -DMB=34 -DMR=48 -DMLU=24" "chercher_d c5 -DCHASSE" "rejouer r3 -DCHASSE -DMB=34 -DMR=48 -DMLU=70 -DMME=8"; do set -- $x; clang -O3 -mcpu=apple-m1 -D_Thread_local= $3 $4 $5 $6 $7 -o $2 madeline.c $(echo $1|sed 's/_[gdx]$//').c -lm 2>&1 | grep error; mv $2 $1; done
