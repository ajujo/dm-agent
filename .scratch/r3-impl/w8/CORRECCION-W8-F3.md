# CORRECCION-W8-F3 — Proyección Markdown tras recuperación R0-03 en vivo (COMMIT)

- **Ticket:** R3-W8 · **Finding:** F3 (MODERATE) · **Base:** `443ecf8b27ddd65bb1800194526d4375c86b12ba` · **rama** `r3-w8`.
- **Históricos preservados byte a byte:** `VERIFICACION-SOL-W8.md` (REJECT 0C/1M F1), `VERIFICACION-SOL-W8-CLOSURE.md` (REJECT 0C/1M F2), `VERIFICACION-SOL-W8-FINAL-CLOSURE.md` (REJECT 0C/1M F3).
- **Modo:** corrección, sin staging ni commit.

## 1. F3 (recap) y causa raíz

F3: `CoordinadorUnidad.commit_unidad` (paso 1, `reparar_r0_03`) es un seam R0-03 **en vivo**.
Al recuperar un `transicion_pendiente.json` de una mutación de `Ficha`, completaba la autoridad
sin regenerar la proyección derivada; la sesión seguía viva y la campaña usable con el `.md`
obsoleto.

**Causa raíz (más amplia, descubierta al corregir):** el camino **durable productivo** de una
mutación de `Ficha` no usa el owner normal aprobado como único:
`coordinador._ejecutar_transicion_dominio` llama **directamente** a
`GestorTransiciones.guardar_ficha(...)`, **sin** pasar por
`AdaptadorTransicion.guardar_ficha`/`_proyectar_ficha_md`. Por tanto, ni siquiera un turno
limpio (sin fallo) proyectaba el `.md`: la mutación de HP desde el LLM dejaba la `Ficha` en el
valor nuevo y el `.md` con el viejo.

## 2. Call graph real (empírico)

```
NORMAL (tool directa / `/tool`)
  → AdaptadorTransicion.guardar_ficha → _proyectar_ficha_md                 (proyecta)

DURABLE (tool del LLM en un turno)  [camino PRODUCTIVO real]
  TurnoDurable._bucle_llm → _aplicar_invocacion
    → CoordinadorUnidad.ejecutar_invocacion → _producir_por_seq → recover_effect
      → _replay_y_publicar → _ejecutar_replay → EjecutorReplayReal
        → ejecutar_efecto_fisico → _ejecutar_transicion_dominio
          → GestorTransiciones.guardar_ficha        (NO proyecta)

LIVE COMMIT (cualquier turno)
  TurnoDurable._commit
    → CoordinadorUnidad.reparar_r0_03()             [autoridad R0-03, paso 1]
    → TurnoDurable._proyectar_ficha_live()          [NUEVO: proyección derivada]
         → personaje.markdown.reparar_proyecciones_ficha
    → CoordinadorUnidad.commit_unidad()
```

`arranque.arrancar()` sigue sin llamantes productivos (seam muerto, no bloqueante).
`arranque.reparar_proyeccion` cubre arranque/reinicio y recovery de `U`
(`bucle._arranque_normativo`, `turno_durable._proyectar_tras_recovery`).

## 3. Corrección

### `src/dm_agent/nucleo/turno_durable.py` — `TurnoDurable._commit` (composición, capa `nucleo`)
Tras `co.reparar_r0_03()` y antes de `co.commit_unidad(...)`:
```python
co.reparar_r0_03()
self._proyectar_ficha_live()
co.commit_unidad(co.leer_unidad(), timestamp=timestamp)
```
`_proyectar_ficha_live` llama a la primitiva existente
`personaje.markdown.reparar_proyecciones_ficha(campaña_id, raiz_storage=raiz)` (aditiva de F2).
Un fallo del writer (`OSError`) se traduce a `ErrorTurnoDurable` (fail-closed, NK11.9): la
`Ficha` queda intacta y el turno no se declara sano.

Cubre **ambos** casos con un único owner de composición:
- **Durable normal**: el APPLY ya escribió la `Ficha`; se proyecta antes de cerrar el COMMIT.
- **Recovery R0-03 en vivo**: `reparar_r0_03` completa el pendiente y luego se proyecta.

## 4. Qué NO cambió

| Elemento | Estado |
|---|---|
| `AdaptadorTransicion.guardar_ficha` → `_proyectar_ficha_md` (normal directo) | IGUAL |
| `GestorTransiciones.reparar` / identidad / orden / dedupe / clases / pendiente | IGUAL (0 líneas) |
| `arranque.reparar_proyeccion` → `reparar_proyecciones_ficha` (F2) | IGUAL |
| Journal nuevo / pending Markdown / flag de recovery / eventos | NINGUNO / 0 |
| Escritura cruda en `turno_durable` (`open`/`write_text`/`os.replace`) | NO (usa la API W8) |
| `coordinador.py` (estado) importando `nucleo`/`personaje` | NO se añade |
| `M.personaje_activo_id` como única autoridad activa | IGUAL |
| `FAMILIAS_MUTANTES` / tablas de escritores / R1 W11 guard / H2 / R2 / W9 | IGUAL |

**Edges de import nuevos:** uno, perezoso: `nucleo/turno_durable.py` →
`personaje/markdown.py`. No hay ciclo: `personaje.markdown` importa `estado`/`esquemas`, nunca
`nucleo`. No se introduce `estado → nucleo`.

## 5. Comportamiento verificado (producto real `SesionInteractiva`)

| Caso | Resultado |
|---|---|
| Turno limpio `hp_xp.aplicar_daño` (sin fallo) | `.md` == render(`Ficha` fresca); divergencia `False` |
| Recovery R0-03 en vivo tras `OSError` capturado | `.md` regenerado desde la `Ficha` autoritativa |
| Segunda operación normal posterior | sistema sano; 0 pending; 0 eventos extra |
| Eventos | solo los de R0-03; la proyección añade **0** |
| Pendiente R0-03 | no lo limpia/alterá la proyección (es de `reparar_r0_03`) |
| Pendiente ilegible | `reparar_r0_03` falla **antes** de proyectar ⇒ 0 `.md` nuevo |
| Fallo de proyección | `ErrorTurnoDurable` fail-closed; `Ficha` íntegra |

## 6. Tests

`tests/test_bucle_producto_e2e.py` (producto real, `SesionInteractiva`):
- `test_f3_live_commit_recovery_repara_proyeccion_md` — F3 primario (HP 12→7, recovery en vivo, byte-equality).
- `test_f3_live_commit_segunda_operacion_y_eventos` — segunda operación + 0 eventos extra.
- `test_f3_pending_ilegible_no_proyecta` — sensibilidad O (sin proyección prematura).

## 7. Sensibilidad (todas RED, sin residuo)

| Mutante | Resultado |
|---|---|
| N desactiva la proyección del COMMIT en vivo (F1/F2 intactos) | **2 failed** |
| O proyecta antes de completar `reparar_r0_03` | **1 failed** |
| P repara desde el artefacto previo (no la `Ficha` fresca) | **2 failed** |
| Q la proyección emite un evento autoritativo espurio | **16 failed** |
| F/G/H/I (normal) retain | 9F / 8F / 10F / 1F |
| J/K/L/M (arranque/reinicio) retain | 6F / 10F / 4F / 6F |

Evidencia: `.scratch/r3-plan/evidencia/wave-8/sensibilidad-f3.txt`.

## 8. Regresiones y calidad

W8 focal 37 · W7 24 · selector 111 · W6 48 · W4 50 · R1 recovery 101 · R2 138 · auditorías 81 ·
**full 4096 passed** (4093 + 3 F3). `ruff check` ✅ · `ruff format --check` ✅ 360 · `mypy` ✅ 113 ·
`check_perfil` ✅ · `check_linea_base` ✅. STAGED 0 · COMMIT NONE.
