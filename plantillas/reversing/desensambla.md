---
description: Desensambla una función y la explica con pseudocódigo en C
argument-hint: "<binario> [función]"
---
Desensambla la función ${2:-main} de $1 con radare2 (r2 -qc 'aaa; pdf @ ${2:-main}' $1). Explícala paso a paso y reconstruye un pseudocódigo en C. Escribe el resultado en un .md con el nombre de la función.
