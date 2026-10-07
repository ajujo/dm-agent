# VERIFICACION-SOL-W2-CLOSURE — R2 W2 closure review (W2-01)

> **REVIEW ONLY.** No modifica producto/tests/evidencia, no stagea, no commitea. Crea
> únicamente este documento.
> Rol: REVIEWER ADVERSARIAL DE CIERRE (Sol, contexto fresco, sin fallback).
> **BASE:** `3faa9b587a350daff346e5248fb2fd83b28d9e60`. **WORKTREE:**
> `~/Lab/Workspace/dm-agent-r2-w2`, branch `r2-w2`.

---

## 0 — Import provenance / preflight

```
PYTHONPATH=src python -c "import dm_agent; print(dm_agent.__file__)"
  -> ~/Lab/Workspace/dm-agent-r2-w2/src/dm_agent/__init__.py   OK
HEAD    -> 3faa9b587a350daff346e5248fb2fd83b28d9e60            OK
branch  -> r2-w2                                                OK
staged  -> vacío (0 staged)                                     OK
```

---

## 1 — Veredicto

**R2-W2 SOL CLOSURE: APPROVED. 0 Critical, 0 Moderate.**

`W2-01` queda **cerrado por implementación**. El renderer de jugador es ahora local y
conservador: emite solo contenido demostrable `JUGADOR` desde la `Escena` sola y omite toda
referencia interna que no pueda probar. Reproducciones con tokens únicos confirman 0 fugas, y
el render de autoría sigue completo. No hay scope creep a W4, cambios de esquema ni consumidores
runtime.

## 2 — Qué se revisó

- `src/dm_agent/render/guion_md.py` (helpers `_objeto_jugador`/`_acceso_jugador`,
  `_escena_jugador`, `render_escena_jugador_md`).
- `tests/test_render_guion.py` (24 tests, incluidos los 4 negativos anidados).
- `W2-CONTRACT.md`, `VERIFICACION-W2.md`, `CORRECCION-W2-01.md` y el
  `VERIFICACION-SOL-W2.md` original (REJECT). TEST-MAP-R2 G9/G12 y AS-8.

## 3 — Corrección de W2-01

| camino | antes | después |
|---|---|---|
| `Acceso.requisito` → objeto `OCULTO` | id + texto del requisito en render jugador | **omitido** |
| `Acceso.cerradura.requisito` → objeto `DM` | id + texto | **omitido** |
| `Acceso.destino_escena_id` | emitido | **omitido** |
| `Acceso.alias` | emitido | **omitido** |
| `Acceso.id` / `ObjetoEscena.id` / `visibilidad` / `bidireccional` | emitidos | **omitidos** |
| etiqueta humana de entidad `JUGADOR` (`nombre`, `tipo`, `descripcion`) | emitida | **preservada** |

`render_guion_md`/`_escena_dm`/`_objeto`/`_acceso` **no cambiaron**: la proyección de autoría
sigue conteniendo ids, refs, requisitos, cerraduras, alias y secretos.

## 4 — Probes (read-only, fixture W1-válido)

Guion con `validar_guion(...) == []`; `Escena` `JUGADOR` con acceso visible que:
exige `obj:SECRET_OBJECT_TOKEN` (`OCULTO`), tiene `cerradura` sobre `obj:DM_LOCK_TOKEN` (`DM`),
destino `fut_scene_token`, alias `PRIVATE_ALIAS_TOKEN`; más un objeto visible `Cáliz visible`.

```
player render:
  ## Sala / Una sala. / ### Objetos / - Cáliz visible … / ### Accesos / - Puerta (tipo: puerta)

tokens: SECRET_OBJECT_TOKEN=False  DM_LOCK_TOKEN=False  fut_scene_token=False
        PRIVATE_ALIAS_TOKEN=False  'obj:'=False  'acc:'=False
positive: Puerta=True  Cáliz visible=True
authoring render keeps all refs: True
```

- **OCULTO requirement leak:** NONE.
- **DM lock leak:** NONE.
- **Destination id leak:** NONE.
- **Alias leak:** NONE.
- **Other internal ids** (`obj:`/`acc:`/NPC/encuentro/tesoro/hito/final/escena/capítulo):
  NONE — el render de jugador solo emite `titulo`/`descripcion`/`opciones`/`riesgos`/
  `iluminacion` y etiquetas `nombre`+`tipo` de objetos/accesos `JUGADOR`.
- **Positive player content:** PRESERVED (no degenera en vacío).
- **Authoring render:** PRESERVED (no se sanea).

## 5 — Sensitividad

Mutante en copia aislada (`/tmp/w2close`, restaurada y borrada): restaurar el render anidado
crudo (`_objeto`/`_acceso` en `_escena_jugador`) ⇒ **4/4** negativos anidados **RED**
(`..._omite_requisito_a_objeto_oculto`, `..._omite_cerradura_a_objeto_dm`,
`..._omite_destino_escena`, `..._omite_alias`). `diff -q` idéntico tras restaurar.

## 6 — Frontera W2/W4

- **R2-W2-A1 = W2-LEGAL:** `render_escena_jugador_md` recibe una `Escena`; no decide capítulo
  actual, escena permitida, conjunto futuro, reachability ni estado de `M`; no hay
  `ContextoJugador`/`ContextoDM`/lookup en `GuionAventura`/grafo para seguridad de jugador.
- **W4 OWNERSHIP:** UNCHANGED; la divulgación progresiva sigue siendo W4 (`proyectar`).
- **SCHEMA CHANGES:** 0 (W0 intacto).
- **RUNTIME MD CONSUMERS:** 0; `ESCENAS` autoritativo hasta W5.

## 7 — Contrato W2 original (reconfirmado)

- Canónico = estructurado; Markdown = derivado/regenerable; sin parser, sin MD→modelo, sin
  writer de fichero (el opcional no se implementó), sin consumidor runtime.
- Determinismo (S1/S2 RED bajo mutante), `iluminacion=None` no fabricada, `efectos_de_entrada`
  `False` explícito, opciones sin rotación md5, requisitos/alias solo display en autoría.

## 8 — Gates (con `PYTHONPATH=src`)

W0 **34**, W1 **30**, W2 **24**, R3 smoke **41**, full **3761** (288.52 s), ruff check/format
GREEN, mypy 104 files, check_perfil/check_linea_base ✓, staged 0.

---

## 9 — Closure table

| campo | valor |
|---|---|
| IMPORT SOURCE | `~/Lab/Workspace/dm-agent-r2-w2/src` (con `PYTHONPATH=src`) |
| BASE | PASS |
| W2-01 | **CLOSED** |
| VALID FIXTURE | YES (`validar_guion == []`) |
| OCULTO REQUIREMENT LEAK | NONE |
| DM LOCK LEAK | NONE |
| DESTINATION ID LEAK | NONE |
| ALIAS LEAK | NONE |
| OTHER INTERNAL ID LEAK | NONE |
| POSITIVE PLAYER CONTENT | PRESERVED |
| AUTHORING RENDER | PRESERVED |
| R2-W2-A1 | W2-LEGAL |
| W4 OWNERSHIP | UNCHANGED |
| CONTEXT LOOKUP | NONE |
| SCHEMA CHANGES | 0 |
| RUNTIME MD CONSUMERS | 0 |
| G9 W2 HALF | CLOSED |
| G12 W2 | CLOSED |
| W0 | 34 |
| W1 | 30 |
| W2 | 24 |
| FULL | 3761 |
| QUALITY | GREEN |
| STAGED | 0 |

---

## 10 — Declaración

**R2-W2 SOL CLOSURE APPROVED.**

- 0 Critical. 0 Moderate.
- W2-01: CLOSED.
- W2: DERIVED MARKDOWN RENDERER CLOSED.
- R2-W2-A1: W2-LEGAL.
- PLAYER RENDERER: LOCAL + CONSERVATIVE.
- NESTED SECRET LEAK: NONE.
- H1: PRESERVED.
- MARKDOWN: DERIVED ONLY.
- W4: UNCHANGED OWNER OF PROGRESSIVE DISCLOSURE.
- G9: W2 HALF CLOSED.
- G12: W2 HALF CLOSED.
- FOCAL: 24. FULL: 3761. QUALITY: GREEN.
- READY TO COMMIT R2-W2.
- NO corrections made.

**Y PARA.**
