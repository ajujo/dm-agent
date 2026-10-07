# CORRECCION-W4-F1 — Cierre del blocker equipamiento ↔ CA (R3 W4)

- **Finding origen:** F1 / R3-W4-A2 (MODERATE) de `.scratch/r3-impl/w4/VERIFICACION-SOL-W4.md`
  (preservado sin editar).
- **Base/worktree:** `17fe15b339d3ed1b345cebb57740dedff7cb55f0` · `~/Lab/Workspace/dm-agent-r3-w4` · rama `r3-w4`.
- **Modo:** corrección. Sin commit, sin staging. Revisión de cierre Sol a continuación.

## 1. Reproducción original (pre-corrección)

Con `construir_ficha(EleccionesPersonaje(..., equipo_inicial=<override>), catalogo)`:

| Caso | Inventario | CA |
|---|---|---|
| fighter `equipo_inicial=[]` | `[]` | 16 |
| fighter `equipo_inicial=[espadon]` | `['espadon']` | 16 |
| fighter cota `equipado=False` | cota no equipada | 16 |
| cleric `equipo_inicial=[]` | `[]` | 14 (escudo +2 fantasma) |
| cleric sin escudo | sin escudo | 14 |

## 2. Causa raíz

`_inventario_efectivo` materializaba `elecciones.equipo_inicial` cuando venía, mientras
`calcular_valores_iniciales` calculaba la CA **siempre** desde `clase.paquete_creacion`
(`ca_base_equipo`/`tope_destreza`/`escudo`). El inventario y la CA podían describir equipos
distintos. `validar_elecciones` solo exigía pertenencia de `objeto_id`, no igualdad, y por
tanto no detectaba subconjuntos, omisiones de armadura/escudo, duplicados ni cambios de
cantidad/`equipado`. W2 materializó un **único** paquete determinista por clase para que
`ca_base_equipo`/`tope_destreza`/`escudo` fueran unívocos (closure residual risk 3), y no
existe catálogo de objetos en R3; el override de subconjunto era una superficie no autorizada.

## 3. Contrato elegido: paquete exacto (package pinning)

- **Fuente única:** inventario y CA se derivan del **mismo** `clase.paquete_creacion.equipo_inicial`.
  `_inventario_del_paquete(clase)` ignora cualquier override y materializa el paquete.
- **Override explícito = aserción de igualdad:** si `elecciones.equipo_inicial` viene, debe
  coincidir **exactamente** con el paquete o `validar_elecciones` devuelve error y
  `construir_ficha`/`construir_borrador` fallan (`ErrorCreacion` / `faltantes`).
- **Igualdad semántica sin orden:** `_firma_equipo` indexa por `objeto_id` →
  `(nombre, cantidad, equipado)`; `_equipo_coincide_paquete` compara las firmas. Un `objeto_id`
  repetido invalida la firma (`None`), así que los duplicados no coinciden. No hay mapas de
  clase hardcodeados: la autoridad es el catálogo (`PaqueteCreacion`).
- **Sin auto-add encubierto:** no se rellena la armadura/escudo omitidos mientras se dice
  aplicar el override; un override incompleto simplemente **falla**.
- No se construye motor de equipo/armadura (R4-04).

## 4. Cambio de comportamiento de API

- `EleccionesPersonaje.equipo_inicial` sigue existiendo, pero es una **afirmación del paquete
  canónico**, no un selector libre.
- Subconjunto, equipo vacío, item ajeno, duplicados, cantidad distinta o `equipado` distinto
  → fallo determinista.
- Paquete exacto → aceptado; la `Ficha` resultante tiene inventario y CA del mismo paquete.
- Flujo rápido (sin `equipo_inicial`) → sin cambios: usa el paquete.

## 5. Negativos obligatorios (ahora inválidos)

| Caso | Resultado | Mensaje/contrato |
|---|---|---|
| fighter `equipo_inicial=[]` | `ErrorCreacion` | `equipo_inicial no coincide con el paquete determinista de 'fighter'…` |
| fighter `[espadon]` | `ErrorCreacion` | idem |
| fighter sin cota de malla | `ErrorCreacion` | idem |
| cleric sin escudo | `ErrorCreacion` | idem |
| `equipado` alterado | `ErrorCreacion` | idem |
| duplicados | `ErrorCreacion` | idem (firma `None`) |
| item ajeno | `ErrorCreacion` | idem |

En `construir_borrador` los mismos casos devuelven `valido=False` con `faltantes` no vacío.

## 6. Positivo paquete exacto

`construir_ficha(..., equipo_inicial=<paquete exacto>)` → aceptado; inventario == paquete
(ids, nombre, cantidad, `equipado`) y CA == la del paquete.

Matriz verificada (`ca` con atributos sugeridos): fighter **16**, cleric **14**, rogue **13**,
wizard **11**; `equipado` preservado en todos.

## 7. Coherencia inventario ↔ CA

`test_ca_e_inventario_describen_el_mismo_paquete` recorre las cuatro clases y exige que el
inventario sea exactamente el paquete determinista y que la CA sea la esperada; un override
vacío no puede producir `Ficha`. Estructuralmente, `_inventario_del_paquete` es la única
fuente del inventario, de modo que no existe `Borrador`/`Ficha` donde inventario y CA/procedencia
describan equipos distintos.

## 8. Regresión de armadura pesada y semántica de CA (preservadas)

- Fighter cota de malla, `tope_destreza=0`: Des 8 (mod −1) → **16**; Des 20 (mod +5) → **16**.
- Cleric `tope_destreza=2`, escudo 2: Des 8 → **14** (negativo se aplica); Des 20 → **17**
  (positivo recortado a +2). El escudo es real: el paquete lo contiene `equipado=True`.
- Sin tope (`tope=10`): rogue Des 8 → **10**; wizard Des 8 → **9**.
- No se introduce motor de armaduras.

## 9. Procedencia

`ProcedenciaMecanica` se mantiene: `fuente` = `srd_5.2.1`; `metodo` = fórmula de creación
aplicada (`hp_max`, `ca`, `bonificador_competencia = nivel 1 = 2`). Al salir inventario y CA
del mismo paquete, la procedencia de la CA ya no puede referirse a armadura/escudo ausente
del inventario. Sin DSL.

## 10. Sensibilidad (copias aisladas `/tmp/w4b-sens`, fuera del repo)

Control `base`: **50 passed** (focal corregido).

| Mutante | Resultado |
|---|---|
| `m_subset`: aceptación de subconjunto restaurada | **11 failed** |
| `m_inventario`: inventario diverge del paquete | **3 failed** |
| `m3` pesada vieja `min(mod,0)` | **1 failed** |
| `m4` medio recorta el negativo | **4 failed** |
| `m5` procedencia omitida | **1 failed** |
| `m6` dado de golpe erróneo | **4 failed** |
| `m7` sugerencia sustituida | **1 failed** |
| `m8` el servicio escribe | **1 failed** |

Sin residuo: control final **50 passed**. Evidencia:
`.scratch/r3-plan/evidencia/wave-4/sensibilidad-f1.txt`.

## 11. Gates

| Suite | Resultado |
|---|---|
| W4 focal | **50 passed** (38 + 12 netos) |
| R3 W0–W3 | **118 passed** |
| R2 guion | **88 passed** |
| Full (`PYTHONPATH=src pytest -q`) | **3874 passed** |

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 342 |
| `mypy src/dm_agent` | ✅ 107 |
| `check_perfil` / `check_linea_base` | ✅ / ✅ |
| H2 `compendio/` diff | 0 (4+4+4) |
| Escritura / tools / eventos | 0 / 0 / 0 |
| Staged / commit | 0 / none |

## 12. LOWS

- **L1** (duplicados/cantidad): subsumida naturalmente por la igualdad de paquete (la firma
  rechaza duplicados y cualquier cantidad distinta). Sin ampliación a validación genérica.
- **L2** (`equipado` ignorado para CA): imposible por construcción; el `equipado` es el del
  paquete, que es también la fuente de la CA. Sin mecánica de equipar/desequipar.
- **L3** (`PersonajeIdInvalido` vs `ErrorCreacion`): **no tocada**.
- **L4** (`calcular_valores_iniciales` importable): **no tocada**.

W4 sigue siendo servicio puro: determinista, read-only, 0 escrituras, 0 tools, 0 eventos.
`VERIFICACION-SOL-W4.md` queda preservado como historia RED.
