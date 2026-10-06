# VERIFICACION-W2 — Evidencia de ejecución de la Wave 2 (R3)

- **Base:** `3faa9b587a350daff346e5248fb2fd83b28d9e60`.
- **Worktree:** `~/Lab/Workspace/dm-agent-r3-w2` · rama `r3-w2`.
- **Entorno:** conda `rpg`, Python 3.11.14, pytest 9.1.0.
- **Import provenance:** todas las corridas con `PYTHONPATH=src`; `dm_agent.__file__` =
  `.../dm-agent-r3-w2/src/dm_agent/__init__.py`.
- **Modo:** sin commit, sin staging.

## 1. Adquisición de fuente (sin memoria)

Descargados **fuera del repo** (`/tmp`), desde la página oficial `dndbeyond.com/srd`:

| Artefacto | URL | sha256 |
|---|---|---|
| SRD 5.2.1 ES PDF | `.../srd/5.2/SP_SRD_CC_v5.2.1.pdf` | `9ecc1b98…88b5` |
| SRD 5.2.1 EN PDF (cross-check) | `.../srd/5.2/SRD_CC_v5.2.1.pdf` | `8974902d…3d87` |

Texto extraído con `pdftotext` (ES `-layout` y flujo). El PDF **no** se versiona. Cada
dato materializado queda mapeado en `.scratch/r3-impl/w2/SOURCE-MAP.md`.

## 2. Ciclo TDD

| Paso | Comando | Resultado |
|---|---|---|
| RED | `PYTHONPATH=src pytest -q tests/test_catalogo_contenido.py` | **15 failed** (catálogo ausente) |
| GREEN | idem | **15 passed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-2/{red-contenido,verde-contenido}.txt`.
Tras un arreglo de lint en el helper del test (getattr→acceso directo, B009) se re-ejecutó
GREEN y la suite completa sobre los bytes finales.

## 3. Contenido materializado (`catalogo-ids.txt`)

```
fuente: srd_5.2.1 / 5.2.1 / CC-BY-4.0 / es
clases:    [fighter, rogue, cleric, wizard]
especies:  [human, dwarf, elf, halfling]
trasfondos:[acolyte, criminal, sage, soldier]
fighter  dado_golpe=10 es_lanzador=False ca=(16,0,0) sug=(15,14,13,8,10,12)
rogue    dado_golpe=8  es_lanzador=False ca=(11,10,0) sug=(12,15,13,14,10,8)
cleric   dado_golpe=8  es_lanzador=True  ca=(13,2,2) sug=(14,8,13,10,15,12)
wizard   dado_golpe=6  es_lanzador=True  ca=(10,10,0) sug=(8,12,13,15,14,10)
```

## 4. Corridas

| Suite | Comando | Resultado |
|---|---|---|
| W2 focal | `PYTHONPATH=src pytest -q tests/test_catalogo_contenido.py` | **15 passed** |
| Regresión W0 | `… tests/test_catalogo_licencia.py` | **3 passed** |
| Regresión W1 | `… tests/test_catalogo_esquema.py tests/test_catalogo_loader.py` | **38 passed** |
| Regresión R2 | `… tests/test_guion_esquema.py tests/test_guion_loader.py tests/test_guion_validadores.py` | **64 passed** |
| Suite completa | `PYTHONPATH=src pytest -q` | **3752 passed** (0:04:51) |

Base integrada: 3737. 3737 + 15 W2 = 3752.

## 5. Calidad

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ (tras corregir B009 en el test) |
| `ruff format --check src tests scripts` | ✅ 331 files |
| `mypy src/dm_agent` | ✅ 102 files |
| `python scripts/check_perfil.py` | ✅ |
| `python scripts/check_linea_base.py` | ✅ |

## 6. Sensibilidad (copias aisladas `/tmp/w2-sens`, fuera del repo)

Control `src-base`: **15 passed**. Cada mutante altera un dato y debe tumbar el test que lo
cubre:

| Mutante | Cambio | Resultado |
|---|---|---|
| m1 | quitar `cleric` | **7 failed** (set exacto + derivados) |
| m2 | añadir `paladin` | **2 failed** (set exacto + negativo) |
| m3 | `fighter.dado_golpe` 10→12 | **1 failed** (`test_dado_golpe_source_backed`) |
| m4 | `rogue` daga 2→1 | **1 failed** (`test_equipo_inicial_source_backed`) |
| m5 | `fuente` por entrada (species) | **15 failed** (schema `extra="forbid"`) |
| m6 | `competencias` por entrada (class) | **15 failed** (schema `extra="forbid"`) |
| m7 | `fuente.version` 5.2.1→5.2.0 | **1 failed** (`test_fuente_exacta…`) |
| m8 | `cleric.ca_base_equipo` 13→12 | **1 failed** (`test_paquete_ca_source_backed`) |

m3/m4/m8 demuestran que un valor **válido por esquema pero factualmente incorrecto** se
detecta: no se prueban solo formas, se fijan hechos derivados de la fuente.

## 7. Límites verificados

- `src/` diff vs base = **0**.
- W0 (`LICENSE`, `ATTRIBUTION.md`, `srd_5.2.1/README.md`) **byte-idéntico**.
- `compendio/srd_5.2.1/` = `clases.json`, `especies.json`, `trasfondos.json`, `README.md`.
- Sin metadata de fuente por entrada; sin duplicación en especies/trasfondos.
- Sin claves de mecánica R4 (competencias/hechizos/progresión/economía).
- Sin import nuevo de R2 por W2; `Ficha` sin cambios; sin tools.
- **0 staged**.

## 8. Decisiones y notas

- **Opción de equipo A** (la B es moneda, no representable en R3). Documentado.
- **`tope_destreza = 10`** codifica «sin tope» (Des ≤ 30 ⇒ mod ≤ +10). Codificación, no
  hecho fuente.
- **`sage`** mantiene el ID congelado; display oficial ES «Erudito».
- **`descripcion`** = texto de presentación del proyecto, conciso, no reglamentario.
- **`sugerencia_atributos`** = tabla «Conjunto estándar por clase» del SRD 5.2.1.
- LOWs de waves previas (W0/W1) no tocados.
- Efecto de entorno: la instalación editable del entorno `rpg` puede apuntar a otro
  worktree; por eso todo se corrió con `PYTHONPATH=src`.

## 9. Veredicto

R3-W2 COMPLETE, PENDING SOL REVIEW. Cierra el tramo **contenido/materialización H2** de G1.
Sin contenido no-H2, sin duplicación de fuente, sin cambios de `Ficha` ni de `src/`.
