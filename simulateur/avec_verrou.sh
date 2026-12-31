#!/bin/bash
# avec_verrou.sh <commande...> : attend que la copie soit libre
.venv/bin/python - "$@" <<'P'
import fcntl,subprocess,sys; v=open('/tmp/copie1.verrou','w'); fcntl.flock(v,fcntl.LOCK_EX); sys.exit(subprocess.run(sys.argv[1:]).returncode)
P
