#!/usr/bin/env bash
# Matriz de refutaciones R1-02. Siembra un defecto en un arbol aislado y exige que la suite
# correspondiente se ponga ROJA. Un test que no se pone rojo ante su propio defecto no prueba
# nada (SPEC §13.2: las refutaciones se ejecutan fuera del repo).
#
# OJO con el import: el repo esta instalado editable y su .pth inyecta su `src` en sys.path.
# PYTHONPATH debe apuntar al `src` del arbol sembrado (no a la raiz) y ademas se excluye el
# arbol del repo. Cada ejecucion imprime desde donde cargo el modulo: si no es el arbol
# sembrado, la refutacion NO CUENTA.
set -u
# REPO parametrizable: o worktree é efémero e a ruta non é portable. Por defecto, o
# directorio do propio proxecto (o script vive dentro del). A sonda **non** se copia ao
# repo: cada siembra monta unha copia en /tmp (SPEC §13.2).
REPO="${REPO:-$(cd "$(dirname "$0")/../../.." && pwd)}"
cd "$REPO" || exit 1
tar czf /tmp/base-r1-02.tgz --exclude=.git --exclude=__pycache__ --exclude=.pytest_cache \
    --exclude='*.egg-info' src tests scripts config pyproject.toml

refuta() { # $1 nombre  $2 ruta-rel  $3 viejo  $4 nuevo  $5 suite
  d=/tmp/rz-$1; rm -rf "$d"; mkdir -p "$d"
  tar xzf /tmp/base-r1-02.tgz -C "$d"
  python3 - "$d/$2" "$3" "$4" <<'PY'
import sys
from pathlib import Path
f, viejo, nuevo = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
s = f.read_text(encoding="utf-8")
if s.count(viejo) < 1:
    sys.exit(3)
f.write_text(s.replace(viejo, nuevo, 1), encoding="utf-8")
PY
  if [ $? -eq 3 ]; then printf 'R-%-20s -> SEMBRADO NO ENCONTRADO\n' "$1"; return; fi
  out=$(cd "$d" && PYTHONPATH="$d/src" python -m pytest -q -p no:cacheprovider "tests/test_$5.py" 2>&1)
  cargo=$(cd "$d" && PYTHONPATH="$d/src" python -c "import dm_agent.esquemas.aventura as m;print(m.__file__)" 2>&1 | tail -1)
  if [[ "$cargo" != "$d/"* ]]; then printf 'R-%-20s -> HARNESS ROTO (cargo %s)\n' "$1" "$cargo"; return; fi
  if grep -qE "^[0-9]+ failed" <<<"$out"; then
    printf 'R-%-20s [%-9s] -> REFUTADA  (%s)\n' "$1" "$5" "$(tail -1 <<<"$out")"
  else
    printf 'R-%-20s [%-9s] -> *** NO MATA *** (%s)\n' "$1" "$5" "$(tail -1 <<<"$out")"
  fi
  rm -rf "$d"
}

refuta aristas src/dm_agent/esquemas/aventura.py \
  'AventuraEstado.COMPLETADA: frozenset({AventuraEstado.ARCHIVADA}),' \
  'AventuraEstado.COMPLETADA: frozenset(),' aventura_esquema

refuta matriz_invertida src/dm_agent/esquemas/aventura.py \
  '    return hasta in TRANSICIONES_DE_AVENTURA[desde]' \
  '    return desde in TRANSICIONES_DE_AVENTURA[hasta]' aventura_esquema

# -- paso 2b: proporcionalidad del bloqueo (T-16 lo que bloquea, T-17 lo que no) --
refuta paso_2b_sin_bloqueo src/dm_agent/estado/transicion.py \
  '            if sospechosas:' '            if False and sospechosas:' aventura_transicion

refuta exclusor_str src/dm_agent/estado/transicion.py \
  'if r != propia]' 'if str(r) != propia]' aventura_transicion

refuta peek_no_distingue src/dm_agent/estado/gestor.py \
  'return valor if isinstance(valor, str) else None' \
  'return valor if isinstance(valor, str) and valor != "archivada" else None' aventura_transicion

refuta peek_bloquea_todo src/dm_agent/estado/gestor.py \
  'return valor if isinstance(valor, str) else None' 'return None' aventura_transicion

# -- el ciclo como unica guarda del mutador --
refuta ciclo_sin_consulta src/dm_agent/estado/transicion.py \
  'if not es_transicion_legal(previo.estado, estado_nuevo):' \
  'if False and not es_transicion_legal(previo.estado, estado_nuevo):' aventura_transicion

refuta nace_ya_jugado src/dm_agent/estado/transicion.py \
  '        if aventura.estado is not AventuraEstado.BORRADOR:' \
  '        if False and aventura.estado is not AventuraEstado.BORRADOR:' aventura_transicion

# `if destino.exists():` aparece dos veces (crear y la entidad); se desambigua con el raise.
refuta meta_preexistente src/dm_agent/estado/transicion.py \
  '        if destino.exists():
            raise TransicionInterrumpida(
                f"la aventura {aventura.id!r} ya existe' \
  '        if False:
            raise TransicionInterrumpida(
                f"la aventura {aventura.id!r} ya existe' aventura_transicion

# el exclusor de la propia aventura, con el defecto medido F2-1/F3-8 (comparar str contra Path)
refuta exclusor_str src/dm_agent/estado/transicion.py \
  'if r != propia]' 'if str(r) != propia]' aventura_transicion

# N-13: la exención ampliada a `completada` (la decisión de §7.2 es que sea solo `archivada`)
refuta exencion_ampliada src/dm_agent/estado/transicion.py \
  'if self.gestor.estado_en_crudo_aventura(r) != AventuraEstado.ARCHIVADA.value' \
  'if self.gestor.estado_en_crudo_aventura(r) not in {AventuraEstado.ARCHIVADA.value, AventuraEstado.COMPLETADA.value}' aventura_transicion

# N-14: el peek deja de traducir `activa` (un fichero ilegible que afirma `activa` desaparecería
# del universo sospechoso y el bloqueo sería inofensivo)
refuta peek_sin_activa src/dm_agent/estado/gestor.py \
  'return valor if isinstance(valor, str) else None' \
  'return valor if isinstance(valor, str) and valor != "activa" else None' aventura_transicion

# N-15: `_preparar` (≥1 evento) después de abrir el pendiente en lugar de antes
refuta preparar_tarde src/dm_agent/estado/transicion.py \
  '        eventos_lista = self._preparar(campaña_id, eventos)

        if not es_transicion_legal' \
  '        if not es_transicion_legal' aventura_transicion

# N-16: T-3 sin la mitad de disco (la guarda de pre-existencia puede escribir pendiente)
refuta t3_sin_pendiente tests/test_aventura_transicion.py \
  '    assert not _ruta_pendiente(tmp_path).exists()
    assert len(registro_eventos.listar(CAMP)) == 1' \
  '    assert len(registro_eventos.listar(CAMP)) == 1' aventura_transicion

refuta dos_activas src/dm_agent/estado/transicion.py \
  '            if activas:' '            if False and activas:' aventura_transicion

# -- el universo derivado del sistema de ficheros --
refuta universo_vacio src/dm_agent/estado/gestor.py \
  'return sorted(directorio.glob(f"*/{_FICHERO_META}"))' 'return []' aventura_gestor

refuta denuncia_muda src/dm_agent/estado/gestor.py \
  '        ilegibles: list[Path] = []' \
  '        ilegibles: list[Path] = []
        return ilegibles' aventura_gestor

# -- el escritor crudo invisible a la guarda de escritores sin evento --
refuta escritor_silencioso src/dm_agent/estado/gestor.py \
  '    def escribir_meta_aventura_por_texto(' \
  '    def escribir_meta_aventura_sin_evento(' auditoria_rutas_mutacion
