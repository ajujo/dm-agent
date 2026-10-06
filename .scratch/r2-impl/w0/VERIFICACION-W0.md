# VERIFICACION-W0 — R2 W0: schemas + writer guards

> **Implementation artifact (not committed yet).** COMMON IMPLEMENTATION BASE
> `f9fe0fc7be6321d3776109b08a1e8595e1f420a2`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w0`, branch `r2-w0`. Entorno conda `rpg`.
>
> **Nota de aislamiento:** el paquete editable instalado apunta al worktree de `main`, así
> que en `r2-w0` toda la suite se ejecuta con `PYTHONPATH=src` para que gane el árbol del
> worktree (`python -c "import dm_agent; print(dm_agent.__file__)"` verificado). Los 3632
> heredados se midieron con el árbol de `main`; el worktree añade solo el fichero de test W0.

---

## 0 — Preflight

```
worktree       -> ~/Lab/Workspace/dm-agent-r2-w0            OK (ya existía; no borrado/reset)
branch         -> r2-w0                                     OK
HEAD           -> f9fe0fc7be6321d3776109b08a1e8595e1f420a2   OK (== COMMON BASE)
tracked clean  -> 0 staged antes de editar                  OK
```

## 1 — Cambios

```
 M src/dm_agent/esquemas/__init__.py     (reexports W0)
?? src/dm_agent/esquemas/guion.py        (nuevo)
?? tests/test_guion_esquema.py           (nuevo)
?? .scratch/r2-impl/w0/                  (evidencia; no productivo)
```

0 cambios en `src/` fuera de `esquemas/`; 0 tests existentes modificados; 0 tocados de
R1-05/R1-06; 0 tocados de R3.

## 2 — Esquemas implementados

`VERSION_ESQUEMA_GUION=1` · `Visibilidad` · `TipoAcceso` · `TipoRequisito` · `Requisito` ·
`Cerradura` · `Acceso` · `ObjetoEscena` · `EfectosEntrada` · `Iluminacion` · `Escena` ·
`Capitulo` · `NpcGuion` · `Encuentro` · `Tesoro` · `Hito` · `Final` · `GuionAventura`.

Verificado contra el PLAN §4.2 (fuente congelada) sin añadir tipos future-looking y sin
tocar `M`/`EstadoPartida` (W6).

## 3 — Gates ejecutados

| gate | comando | resultado |
|---|---|---|
| W0 focal | `PYTHONPATH=src pytest tests/test_guion_esquema.py -q` | **34 passed** |
| focal + esquema vecino + auditorías | `PYTHONPATH=src pytest tests/test_guion_esquema.py tests/test_aventura_esquema.py tests/test_auditoria_rutas_mutacion.py tests/test_auditoria_writers_directos.py -q` | **146 passed** |
| suite completa | `PYTHONPATH=src pytest -q` | **3666 passed** (329.72 s) |
| ruff check | `ruff check src/dm_agent/esquemas/guion.py src/dm_agent/esquemas/__init__.py tests/test_guion_esquema.py` | All checks passed |
| ruff format --check | ídem | 3 files already formatted |
| mypy | `mypy src/dm_agent` | Success: no issues found in 98 source files |
| check_perfil | `PYTHONPATH=src python scripts/check_perfil.py` | ✓ rc=0 |
| check_linea_base | `PYTHONPATH=src python scripts/check_linea_base.py` | ✓ rc=0 |

- **Baseline heredado:** 3632 passed (base `f9fe0fc`).
- **Final actual:** **3666 passed** = 3632 + **34** tests W0 nuevos. Delta exacto, sin
  debilitar ni retirar ningún test existente.

## 4 — Sensitivities (mutaciones en copia aislada `/tmp/r2w0sens`, borrada)

Cada mutación se aplicó sobre una copia temporal, se ejecutó el test objetivo y se restauró.
La copia se eliminó al terminar; no quedarón mutaciones residuales en el worktree.

| # | mutación | test objetivo | resultado |
|---|---|---|---|
| S1 | quitar `model_config = ConfigDict(extra="forbid")` de `Escena` | `test_extra_field_rechazado` | **RED** (`DID NOT RAISE ValidationError`) |
| S2 | `a_dict()` con filtro truthy (`if valor`) en vez de `if valor is not None` | `test_efectos_entrada_dict_vacio_y_exacto`, `test_efectos_entrada_false_no_colapsa_a_ausente` | **2 RED** (`{'cambia_hp': False}` colapsado) |
| S3 | `iluminacion` con `default_factory=Iluminacion(nivel="oscuridad")` | `test_iluminacion_none_no_es_oscuridad` | **RED** (`iluminacion=Iluminacion(nivel='oscuridad')`) |
| S4 | `opciones_sugeridas: list[Acceso]` (conflación con topología) | `test_opciones_sugeridas_no_es_acceso` | **RED** (`ValidationError`) |
| S5 | inyectar `def escribir_guion_por_texto(...)` en `src/` | `test_writer_guard_sin_writer_productivo` | **RED** (writer productivo detectado) |

Verificación post-sensibilidad: el worktree conserva `a_dict` con `if valor is not None`,
`iluminacion ... = None`, `opciones_sugeridas: list[str]` y sin writer inyectado; limpieza
`rm -rf /tmp/r2w0sens`.

## 5 — Guardas load-bearing

- **R2-A4 / G20 (mitad W0):** `test_writer_guard_sin_writer_productivo` + `test_guion_py_no_usa_primitivos_de_escritura`.
  La mitad «vocabulario de permiso» es W1 (el writer aún no existe; PLAN W0 paso 5).
- **G17 / R-09:** `test_script_sin_runtime` (campos de runtime prohibidos, sin `EscenaActual`,
  sin imports de `ficha`/`combate`/`herramientas`).
- **G7 (mitad esquema):** `test_visibilidad` (vocabulario cerrado, `OCULTO`, sin
  `revelar_requisito`); la mitad runtime es W4.
- **M2/M3-01:** `test_riesgos_preserva_orden_texto_cardinalidad`,
  `test_opciones_sugeridas_no_es_acceso`, `test_efectos_entrada_dict_vacio_y_exacto`,
  `test_efectos_entrada_false_no_colapsa_a_ausente`,
  `test_efectos_entrada_ninguna_clave_se_inventa`, `test_iluminacion_none_no_es_oscuridad`,
  `test_aliases_destino_global_persistido`, `test_alias_local_vive_en_acceso_no_sustituye_al_global`.

## 6 — Gaps G1–G20

Cerrados por W0 (mitad de su wave, sin adelantar W1+):

- **G7** (fuga campo oculto) — mitad W0: vocabulario de `Visibilidad` y `OCULTO` sin
  `revelar_requisito`. Mitad W4 pendiente.
- **G17** (auth vs runtime) — mitad W0: `test_script_sin_runtime`. Mitad W5 pendiente.
- **G20** (auditoría writers) — mitad W0: guarda AST de ausencia de writer productivo.
  Mitad W1 (registro de permiso) pendiente.

No se cierran oportunistamente G1–G6/G8–G16/G18–G19 (W1+).

## 7 — Invariante crítico

El runtime productivo **sigue usando `ESCENAS`**: `escenas.py` no se tocó, no hay consumidor
de `GuionAventura` en runtime, y no existe writer productivo. El esquema estructurado existe,
valida y es testeable, pero **no** es todavía una segunda verdad de producción. La autoridad
única la cambia W5.

## 8 — Hallazgos

- **Product bugs encontrados:** 0.
- **Plan blockers:** 0. La única ambigüedad (registro G20 en W0) la resuelve el propio PLAN
  W0 paso 5 (diferir a W1); documentado en `W0-CONTRACT.md` §5.
- **LOWs de plan (L-01/L-02/L-03):** no tocados (tracked; waves posteriores).

## 9 — Estado

- W0 focal: 34 passed.
- Full: 3666 passed.
- Quality: GREEN.
- Staged: 0. Commit: NONE. Producto R1/R3 intacto.
- Estado: **READY FOR SOL R2-W0 REVIEW**.
