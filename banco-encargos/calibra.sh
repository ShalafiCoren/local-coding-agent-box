#!/bin/bash
# Pasa la vara de un encargo sobre la referencia (o sobre una carpeta). Uso: calibra.sh gastos [carpeta de Windows]
# Desde Git Bash. CAJA_WSLC y CAJA_IMAGEN cambian el wslc y la imagen.
export MSYS_NO_PATHCONV=1
AQUI="$(cd "$(dirname "$0")" && pwd -W | sed 's#/#\\#g')"
D="${2:-$AQUI\\referencia\\$1}"
W="${CAJA_WSLC:-$(command -v wslc || echo '/c/Program Files/WSL/wslc.exe')}"
"$W" run --rm -v "$D:/ref:ro" -v "$AQUI\\varas:/vara:ro" "${CAJA_IMAGEN:-agentes-locales:2}" sh -c "cp -r /ref/. /work/ && python3 /vara/vara_$1.py" 2>&1
