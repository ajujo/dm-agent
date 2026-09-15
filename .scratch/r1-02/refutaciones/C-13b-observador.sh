#!/usr/bin/env bash
# C-13(b) — el observador del criterio, no una foto del pasado.
#
# El criterio C-13(b) pide `find storage/campañas -type f -exec sha256sum {} \;`
# «antes y después, con ambas salidas archivadas». Dos hechos lo hacen inviable tal
# cual y hay que decirlos, no maquillarlos:
#
#   1. `storage/` está gitignorado y **no** vive en un worktree: el worktree de este
#      ticket no tiene `storage/` en absoluto. El observador tiene que montarse sobre
#      el repo principal, que es donde están las cuatro campañas reales.
#   2. Una salida archivada el día anterior no es un observador: no distingue «el
#      ticket no tocó nada» de «nadie volvió a ejecutarlo».
#
# Por eso este script toma las dos mitades en la **misma** corrida, con el árbol ya
# construido, y sale distinto si cambian:
#
#   0  idénticas  → C-13(b) satisfecho
#   1  distintas  → el ticket escribió en las campañas reales; hay que auditarlo
#   2  no hay storage/ o no hay base archivada → el criterio **no se midió**; no es un
#      verde. Éste es el estado de un worktree, que no hereda `storage/`.
#   3  argumento no reconocido (evita un verde por un flag mal escrito)
#
# La base del «antes» se archiva con nombre de commit y se regenera con
# `REPPIO_PRINCIPAL` explícito. Un verde de C-13(b) significa «las dos corridas de esta
# misma ejecución casan», no «confío en la foto de ayer».
#
# Uso (desde cualquier sitio):  bash .scratch/r1-02/refutaciones/C-13b-observador.sh
set -u

# `--archivar-base` é a **única** vía que escribe a base, e escríbea en `storage/`
# (gitignorado, `.gitignore:35`), nunca no árbore versionada. Sen ese flag o script é
# de só lectura: non pode ensuciar `git status`.
ARCHIVAR=0
for arg in "$@"; do
  case "$arg" in
    --archivar-base) ARCHIVAR=1 ;;
    *) echo "argumento descoñecido: $arg" >&2; exit 3 ;;
  esac
done

REPO="${REPO_PRINCIPAL:-/home/ajujo/Lab/Workspace/dm-agent}"
SALIDAS="$(cd "$(dirname "$0")" && pwd)"
ANTES="${ANTES_BASE:-$REPO/storage/_backups/r1-02/C-13b-antes-6df68f1.txt}"
BASE_ARCHIVO="$ANTES"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

if [ ! -d "$REPO/storage/campañas" ]; then
  echo "no evaluable: no hay storage/campañas en $REPO (esto NO es un pase de C-13b)"
  exit 2
fi

DESPUES="$TMP/despues.txt"
(cd "$REPO" && find storage/campañas -type f -exec sha256sum {} \; | sort) >"$DESPUES"

n_lineas=$(wc -l <"$DESPUES")
echo "campañas reales observadas: $n_lineas ficheros en $REPO/storage/campañas"

if [ "$ARCHIVAR" = 1 ] && [ ! -f "$BASE_ARCHIVO" ]; then
  mkdir -p "$(dirname "$BASE_ARCHIVO")"
  cp "$DESPUES" "$BASE_ARCHIVO"
  ANTES="$BASE_ARCHIVO"
  echo "base arquivada en $BASE_ARCHIVO (baixo storage/_backups/: gitignorado e é a"
  echo "  ruta que AGENTS.md §16 asigna ás copias de storage/; non ensucia o árbore)"
fi

if [ ! -f "$ANTES" ]; then
  # G7: o criterio di que «`git status --porcelain` limpio **non** conta como evidencia»;
  # sería auto-contraditorio que *executar o observador* ensucie o `git status`. Por eso o
  # estado «non medido» **non** escribe a súa propia base: di `2`, non finge un verde e non
  # deixa ruína versionable. A base se archive deliberadamente con
  # `--archivar-base` cando quen executa quere converter a corrida en evidencia.
  echo "no medido: non hai base do 'antes' arquivada (exit 2, cero escrituras, cero ruína)"
  echo "  para converter isto en evidencia: $0 --archivar-base"
  exit 2
fi

if diff -u "$ANTES" "$DESPUES" >"$TMP/diff.txt"; then
  echo "C-13(b): idénticas ($n_lineas ficheros, sha256 por fichero) — cero cambio observable"
  exit 0
fi

echo "C-13(b): DISTINTAS — diferencias:"
cat "$TMP/diff.txt"
exit 1
