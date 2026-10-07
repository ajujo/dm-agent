# CORRECCION-W2-01 — cierre del hallazgo W2-01 (fuga de anidados en render de jugador)

> **Correction artifact (not committed).** COMMON IMPLEMENTATION BASE
> `3faa9b587a350daff346e5248fb2fd83b28d9e60`. Worktree
> `~/Lab/Workspace/dm-agent-r2-w2`, branch `r2-w2`.
> Entrada: `.scratch/r2-impl/w2/VERIFICACION-SOL-W2.md` (REJECT, 0C/1M `W2-01`).

---

## 1 — Hallazgo (resumen)

`render_escena_jugador_md` filtraba solo el nivel superior (`escena`, `Acceso`, `ObjetoEscena`)
por `Visibilidad`. Las referencias anidadas (`Acceso.requisito`, `Cerradura.requisito`),
`Acceso.alias` y `Acceso.destino_escena_id` se emitían sin comprobar visibilidad, de modo que
un `Acceso` visible que exigía un `ObjetoEscena` `OCULTO`/`DM` imprimía el id del objeto oculto
en la superficie de jugador (reproducido con un guion **W1-válido**).

## 2 — Corrección (local + conservadora, sin W4)

Decisión de diseño: **no** se cambia la firma a `ContextoJugador` ni se añade lookup
(`GuionAventura`, capítulos, `M`). `render_escena_jugador_md` sigue recibiendo **una `Escena`**
(A1 = W2-LEGAL) y pasa a ser **conservadora**: emite solo lo localmente demostrable `JUGADOR`.

| campo | antes (jugador) | después (W2-01) |
|---|---|---|
| `Acceso.id` | emitido | **omitido** |
| `Acceso.nombre` | emitido | emitido (etiqueta humana) |
| `Acceso.tipo` | emitido | emitido (hecho físico) |
| `Acceso.destino_escena_id` | emitido | **omitido** (referencia interna) |
| `Acceso.requisito` | emitido | **omitido** (no se puede probar target JUGADOR) |
| `Acceso.cerradura` | emitido | **omitido** |
| `Acceso.alias` | emitido | **omitido** |
| `Acceso.bidireccional`/`visibilidad` | emitidos | omitidos |
| `ObjetoEscena.id` | emitido | **omitido** |
| `ObjetoEscena.nombre`/`tipo`/`descripcion` | emitidos | emitidos (contenido local) |
| refs DM (`npcs`/`encuentro_id`/`tesoros`/`flags`), `efectos_de_entrada`, secretos | no emitidos | no emitidos |

Nuevos helpers `_objeto_jugador`/`_acceso_jugador`. El render completo de autoría
(`render_guion_md`, `_escena_dm`, `_objeto`, `_acceso`) **no cambia**: sigue mostrando ids,
refs, requisitos, cerraduras, alias y secretos (proyección H1 de autoría).

## 3 — Tests AS-8 anidados añadidos (fixture W1-válido)

Se añaden 4 negativos con tokens únicos y `validar_guion(guion) == []`:
`test_render_jugador_omite_requisito_a_objeto_oculto` (`SECRET_OBJECT_TOKEN`),
`..._omite_cerradura_a_objeto_dm` (`DM_LOCK_TOKEN`), `..._omite_destino_escena`
(`fut_scene_token`), `..._omite_alias` (`PRIVATE_ALIAS_TOKEN`). Además
`test_render_jugador_excluye_dm_oculto` pasa a asertar etiqueta humana presente e id interno
ausente.

## 4 — Sensitividad (copia aislada, restaurada/borrada)

Restaurar el render anidado crudo (usar `_objeto`/`_acceso` en `_escena_jugador`) ⇒ los **4**
negativos anidados **RED**. El worktree queda idéntico (`diff -q`).

## 5 — Gates

W0 **34**, W1 **30**, W2 **24**, full **3761** (290.72 s), ruff/format/mypy/check_perfil/
check_linea_base GREEN. `VERIFICACION-SOL-W2.md` no se ha tocado.
