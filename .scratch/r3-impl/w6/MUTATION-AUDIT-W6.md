# MUTATION-AUDIT-W6 — familia `personaje` y tablas de permisos

- **Autoridad:** plan R3 regla 6 + W6 Task 9; `PLAN-CORRECTION-R3.md` F-4;
  `tests/test_auditoria_rutas_mutacion.py`.

## 1. `FAMILIAS_MUTANTES`

Delta autorizado (F-4.1): **+`crear_tools_personaje`**. El test descubre las factories por
convención `crear_tools_*` con parámetro `transiciones` y exige que el conjunto descubierto
sea exactamente `FAMILIAS_MUTANTES`. `crear_tools_personaje(gestor, registro_eventos,
transiciones=None)` cumple R8 (sin default en `registro_eventos`) y entra por la convención.

```
FAMILIAS_MUTANTES = { …, "crear_tools_aventura", "crear_tools_personaje" }
```

## 2. Tablas de permisos — INTACTAS

`_ESCRITORES_SIN_EVENTO`, `ESCRITORES_ESTADO_DE_CAMPAÑA` y `ALLOWLIST_ESCRITORES` **no se
amplían** (F-4.2/I-A-8). `personaje.crear` es un consumidor de la cadena de mutación, no una
excepción de escritura: `modifica=["ficha"]` y persiste por `MutadorFicha` →
`GestorTransiciones.guardar_ficha`. `git diff` de la familia/escritores: sin entradas nuevas
en las tablas.

## 3. Escritura única

- Un solo escritor de `fichas/<id>.json`: `GestorTransiciones.guardar_ficha` →
  `GestorEstado`. `personaje.py` no escribe JSON ni importa primitivos atómicos.
- `personaje.crear` no escribe `M`, no escribe `activo.json`, no crea selectores.

## 4. Corridas

| Suite | Resultado |
|---|---|
| `tests/test_auditoria_rutas_mutacion.py` | **70 passed** |
| `tests/test_w9_tool_coverage.py` | **3 passed** |
| `tests/test_tools_personaje.py tests/test_auditoria_rutas_mutacion.py` (conjunto del plan) | **118 passed** |

Evidencia: `.scratch/r3-plan/evidencia/wave-6/audit-rutas.txt`.

## 5. Sensibilidad de auditoría

| Mutante | Resultado |
|---|---|
| omitir `crear_tools_personaje` de `FAMILIAS_MUTANTES` | **1 failed** (`test_todas_las_factories_de_tools_mutantes_exigen_registro_de_eventos`) |

El descubrimiento por convención hace que añadir la familia y no declararla sea un fallo, no
un hueco.
