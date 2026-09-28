# ADJUDICACIÓN — Microcorrección post micro-closure (R1-05 W8b)

> Revisión que la motiva: `VERIFICACION-SOL-MICRO-CLOSURE-FINAL-W8b.md`
> (GPT-5.6 Sol, RED: 0 Critical / 1 Moderate / 3 Minor).
> Cerrados y congelados que **no** se reabren: C-W8B-01, C-W8B-02, M-W8B-01, Minor-01.
> HEAD `a9588b1…` sin commit. NO commit. NO W9.

## 0. Resultado

`pytest -q` → **2930 passed** (pre-microcorrección 2929; +1 test nuevo).
`ruff check src tests scripts` → PASS · `ruff format --check` → 263 ok · `mypy src/dm_agent`
→ PASS (85) · `check_linea_base`/`check_perfil` → OK.

## 1. C-W8B-03 residual (MODERATE) → CLOSED

**Root cause empty.** `aventura_ligada_a`/`sesion_ligada_a` tenían `if not id: return _ok()`:
un id vacío se trataba como sentinel implícito de «sin aventura/sesión», y
`aventura_ligada_a("A","",root)` devolvía `ok=True`. Además
`validar_binding_de_despacho` saltaba la comprobación con `if isinstance(x, str) and x`.

**Root cause backslash POSIX.** `_es_nombre_simple` delega en `_nombre_simple_segmento`,
que usa `Path.parts`: en POSIX `a\b` es un nombre literal y pasaba como «simple».

**Fix (solo binding, sin tocar el helper global).** Nueva `_es_id_canonico(campo, valor)`:
rechaza no-`str`/vacío, rechaza `"/"` y `"\\"`, y delega en `_nombre_simple_segmento` para
el resto (`.`/`..`/otros). `sesion_ligada_a`/`aventura_ligada_a` la usan y se retiran los
early-return de id vacío. `validar_binding_de_despacho` valida la clave **presente**
(`x is not None`), no solo si es no-vacía: `aventura_id=""`/`sesion_id=""` ahora se
rechazan. Se conserva intacta la defensa física (`resolve()`/`relative_to`).

**Antes → después.**
- `aventura_ligada_a("A","",root)`: `ok=True` → `ok=False`.
- `aventura_ligada_a("A","a\\b",root)` con `campañas/A/aventuras/a\b/meta.json` existente:
  `ok=True` → `ok=False` (la capa canónica lo rechaza aunque el path literal exista).
- `sesion_ligada_a("A","",dir)` y `sesion_ligada_a("A","a\\b",dir)`: → `ok=False`.
- Canónico `av-b`: sigue `ok=True`. Traversal/absoluto/symlink: siguen rechazando.

**Tests.** `test_binding_campana.py::test_aventura_traversal_absoluta_y_separadores`
(añade `""`, `a\b`, `..\av-a`), `::test_sesion_traversal_rechazado` (añade `""`, `a\b`,
`..\s-a`), `::test_id_no_canonico_rechaza_aunque_el_path_literal_exista` (fixture con el
directorio literal `a\b` creado), `::test_aventura_ligada` y
`::test_sesion_ausente_o_sin_vinculo_rechaza` (empty → False).

**Sensibilidad.** Reintroducir `if not aventura_id: return _ok()` ⇒ 1 failed. Quitar el
reject de `\` ⇒ 1 failed. Hashes restaurados.

## 2. Minor-02 → CLOSED

Los oráculos zero-write de `tests/test_capacidad_internal.py` y
`tests/test_binding_campana.py` interceptan ahora también `os.link` y `os.symlink` (además
de `open`/`write_text`/`write_bytes`/`mkdir`/`unlink`/`os.replace`/`os.rename`).
**Sensibilidad:** mutar `_rechazo` para llamar `Path(...).symlink_to(...)` ⇒
`test_binding_no_usa_primitivas_de_escritura` falla (1 failed). Hashes restaurados.

## 3. Minor-03 → CLOSED

Cobertura independiente de las dos capas: la canónica se prueba con un path literal
existente (`test_id_no_canonico_rechaza_aunque_el_path_literal_exista`) y el containment con
el symlink (`test_aventura_symlink_escape_rechazado`). Se eliminó la afirmación incorrecta de
que el id vacío es válido.

## 4. N-W8B-01 → CLOSED

`src/dm_agent/herramientas/turno.py` (docstring de módulo y de `TurnoConfirmar`) ya no dice
que el registro productivo llega en W9: dice que **W8b registra** y **W9 usa/rutea**. Sin
cambio funcional.

## 5. Probes P1–P12 (salida real)

```
P1  empty aventura_id rechaza ...................... PASS
P2  backslash rechaza (dir literal existe) ......... PASS
P3  slash rechaza .................................. PASS
P4  canonico av-b acepta ........................... PASS
P5  ../../ traversal rechaza ....................... PASS
P6  symlink escape rechaza ......................... PASS
P7  EXTERNAL+capacidad=INTERNAL no escala .......... PASS
P8  autoridad ausente fail-closed .................. PASS
P9  turno.confirmar product registry INTERNAL ...... PASS
P10 external schemas sin turno_confirmar ........... PASS
P11 external dispatch rechaza ...................... PASS
P12 rejects 0 execute / 0 write .................... PASS
```

## 6. Freeze / no regresión

- `validacion_schema.py` byte-idéntico a W8a (sha256
  `059c012f61ff232db62baa89b7bfad30de54068c6286806f65c592c2d3a48994`).
- W7/W6/W5/W4 (`planificacion.py`, `planificadores.py`, `commit.py`, `reconciliacion.py`,
  `transicion.py`, `atribucion.py`, producers W6): diff vacío.
- `agente.py`: sin cambios. `bucle.py`: +10 líneas (registro `TurnoConfirmar` + autoridad de
  runtime), sin routing/ctx.tx/JOIN/parse/startup.
- C-W8B-01/C-W8B-02/M-W8B-01 y Minor-01 **no** reabiertos; smoke P7/P8/P9–P11 verdes.

## 7. Gates

| selección | resultado |
|---|---|
| W8b focal (capacidad + binding + turno) | **59 passed** |
| W8a | 51 passed |
| W7 | 51 passed |
| W6 | 85 passed |
| W5 | 85 passed |
| W4 | 82 passed |
| W3 | 47 passed |
| W2 | 66 passed |
| W1 | 102 passed |
| W0b | 15 passed |
| audit | 144 passed |
| baseline | 2 passed |
| **suite completa** | **2930 passed** |

`ruff check` PASS · `ruff format --check` 263 ok · `mypy src/dm_agent` PASS ·
`check_linea_base` PASS · `check_perfil` PASS.

## 8. Declaración

NO commit. NO W9. Pendiente última micro-closure de GPT-5.6 Sol con contexto fresco.
