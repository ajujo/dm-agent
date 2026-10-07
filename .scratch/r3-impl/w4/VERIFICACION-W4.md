# VERIFICACION-W4 — Evidencia de ejecución de la Wave 4 (R3)

- **Base:** `17fe15b339d3ed1b345cebb57740dedff7cb55f0`.
- **Worktree:** `~/Lab/Workspace/dm-agent-r3-w4` · rama `r3-w4`.
- **Entorno:** conda `rpg`, Python 3.11, pytest.
- **Import provenance:** todas las corridas con `PYTHONPATH=src`; `dm_agent.__file__` =
  `.../dm-agent-r3-w4/src/dm_agent/__init__.py`.
- **Modo:** sin commit, sin staging.

## 1. Ciclo TDD

| Paso | Comando | Resultado |
|---|---|---|
| RED (Task 6/7) | `pytest -q tests/test_personaje_creacion.py` | error de colección: `No module named 'dm_agent.esquemas.personaje'` |
| GREEN borrador | `... -k "personaje_id or borrador"` | **14 passed** |
| GREEN focal | `pytest -q tests/test_personaje_creacion.py` | **38 passed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-4/{red-borrador,verde-borrador,red-creacion,verde-creacion}.txt`.

## 2. Corridas

| Suite | Comando | Resultado |
|---|---|---|
| W4 focal | `tests/test_personaje_creacion.py` | **38 passed** |
| R3 W0–W2 catálogo | `test_catalogo_{licencia,esquema,loader,contenido}.py` | **56 passed** |
| R3 W3 identidad | `test_esquemas_f3.py test_tools_ficha.py test_personaje_identidad.py` | **62 passed** |
| R2 guion | `test_guion_esquema.py test_guion_loader.py test_guion_validadores.py test_render_guion.py` | **88 passed** |
| Suite completa | `PYTHONPATH=src pytest -q` | **3862 passed** (3824 base + 38) |

Evidencia: `.scratch/r3-plan/evidencia/wave-4/full.txt`.

## 3. Calidad

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ All checks passed |
| `ruff format --check src tests scripts` | ✅ 342 files already formatted |
| `mypy src/dm_agent` | ✅ 107 source files |
| `python scripts/check_perfil.py` | ✅ |
| `python scripts/check_linea_base.py` | ✅ |

## 4. Sensibilidad (copias aisladas `/tmp/w4-sens`, fuera del repo)

Control `base`: **38 passed**. Cada mutante altera una sola cosa y corre el focal:

| Mutante | Cambio | Resultado |
|---|---|---|
| m1 | dado de golpe `+1` | **4 failed** |
| m2 | `bonificador_competencia = 3` | **4 failed** |
| m3 | display `clase` no derivado (hardcode) | **6 failed** |
| m4 | pesada usa `min(mod, tope)` (sin el caso 0) | **1 failed** |
| m5 | medio recorta el negativo (`max(0, min(mod, tope))`) | **2 failed** |
| m6 | `procedencia=None` en la `Ficha` | **1 failed** |
| m7 | sugerencia rápida sustituida por atributos fijos | **1 failed** |
| m8 | el servicio escribe (`open(...)`) | **1 failed** |

Sin residuo: control final **38 passed**. Evidencia:
`.scratch/r3-plan/evidencia/wave-4/sensibilidad.txt`.

## 5. Límites verificados

- **0 escritura**: `personaje/creacion.py` sin primitivos de escritura ni persistencia
  (guarda de pureza textual en test dedicado). Sin `Ficha` escrita, sin eventos, sin COMMIT.
- **H2 intacto**: `git diff <base> -- compendio/` vacío; 4+4+4 exactos.
- **R2 coupling 0**: sin ficheros `guion`/`render`/R2 en el diff.
- **Sin R4 leak**: `competencias` (R4-01), hechizos (R4/H3), daño, economía y progresión
  ausentes; solo menciones en docstrings de frontera. Sin motor de equipo/reglas.
- **Identidad canónica**: `construir_ficha` produce `validar_identidad_canonica == []`.
- **Legacy**: no se toca Tyr ni se migra ninguna `Ficha`.
- **Caster**: wizard/cleric se crean como identidad; `Ficha` no tiene campos de conjuro.

## 6. Cierre de la LOW R3-W2 — armadura pesada

- Fighter (cota de malla, base 16, `tope_destreza=0`): Des 8 (mod −1) → **CA 16**; Des 20
  (mod +5) → **CA 16**. La contribución de Destreza es 0 para positivo, cero y negativo.
- Medio (cleric, base 13, tope 2, escudo 2): Des 8 → **CA 14** (negativo se aplica), Des 20
  → **CA 17** (positivo recortado a +2).
- Sin tope (tope 10): Des 8 → rogue **10**, wizard **9**.
- No se generaliza motor de armaduras; R4-04 generaliza.

## 7. Veredicto

**R3-W4 COMPLETE — PENDING SOL REVIEW.** Servicio puro de creación con valores iniciales
respaldados por fuente, identidad canónica desde el catálogo, cierre del caso de armadura
pesada de W2 y frontera R3/R4 intacta. 0 escritura, 0 tools, 0 eventos. Sin commit.
