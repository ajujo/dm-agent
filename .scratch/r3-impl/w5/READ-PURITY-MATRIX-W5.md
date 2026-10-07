# READ-PURITY-MATRIX-W5 — Tools read-only `personaje.*` (R3 W5)

Sonda: `GestorEstado` sobre `tmp_path` con campaña `c`, ficha `pj_a` y
`M.personaje_activo_id="pj_a"`. Para cada tool se hashea el árbol de storage antes/después
de `dispatch` y se cuentan los eventos del resultado. Reproducción literal:

| Tool | Inputs | Reads | Writes | Events | Result type | Byte delta |
|---|---|---|---|---|---|---|
| `personaje.catalogo` | `{}` | `compendio/srd_5.2.1/*.json` (H2) | 0 | 0 | `{"catalogo": Catalogo}` | **0** |
| `personaje.proponer` | `{elecciones}` | catálogo H2 | 0 | 0 | `{"borrador": BorradorPersonaje}` o `ok=False` | **0** |
| `personaje.validar` | `{elecciones}` | catálogo H2 | 0 | 0 | `ok` / `ok=False` + errores | **0** |
| `personaje.obtener_activo` | `{campaña_id}` | `M` + `fichas/<id>.json` de la campaña | 0 | 0 | `{"activo": Ficha|None, "fuente": str|None}` | **0** |

Salida real de la sonda:

```
personaje.catalogo        ok=True  eventos=0  bytes_delta=0
personaje.proponer        ok=True  eventos=0  bytes_delta=0
personaje.validar         ok=True  eventos=0  bytes_delta=0
personaje.obtener_activo  ok=True  eventos=0  bytes_delta=0
```

## Guardas de pureza (tests)

- `test_matriz_pureza_las_cuatro_no_escriben_ni_emiten` — con `monkeypatch.chdir(tmp_path)`
  (cualquier escritura relativa cae en el árbol vigilado): hash del árbol idéntico y
  `res.eventos == []` para las cuatro.
- `test_proponer_no_crea_fichero_ni_borrador` — proponer no crea fichero ni borrador.
- `test_obtener_activo_no_escribe_m` — `M` byte-idéntico tras leer el activo.
- `test_validar_no_toca_ficha_persistida` — ficha byte-idéntica.
- `test_legacy_tyr_no_se_migra_al_leer_activo` — la ficha legacy (sin IDs) no se reescribe.
- `test_los_cuatro_planes_son_no_mutantes` — los cuatro planes read-only tienen
  `mutante=False`, `eventos=()` , `dominios=()` y `entradas_n=()`.

## Sensibilidad (copias aisladas `/tmp/w5-sens`)

Control base **33 passed**. Cada mutante altera una sola cosa:

| Mutante | Resultado |
|---|---|
| m1 `proponer` escribe borrador | **1 failed** |
| m2 `validar` escribe (guardar) | **1 failed** |
| m3 `obtener_activo` escribe selección | **1 failed** |
| m4 `catalogo` añade no-H2 | **3 failed** |
| m5 mapa de identidad hardcodeado | **1 failed** |
| m6 `proponer` ignora contrato de equipo W4 | **2 failed** |
| m7 tool omitida de `TOOLS_LECTURA` | **2 failed** |
| m8 tool clasificada mutante (eventos) | **3 failed** |

Control final **33 passed**, sin residuo. Evidencia:
`.scratch/r3-plan/evidencia/wave-5/sensibilidad.txt`.
