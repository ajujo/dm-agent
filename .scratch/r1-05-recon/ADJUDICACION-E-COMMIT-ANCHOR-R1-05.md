# Adjudicación — Ancla de commit de `E` (`ConfirmedEventAnchor`) — Corrección quirúrgica final

> Autoridad de findings: `.scratch/r1-05-recon/VERIFICACION-SOL-CLOSURE-R1-05.md`
> (GPT-5.6 Sol, **1 Critical N-1**, 0 Moderate, 0 Minor; todos los demás findings del closure
> CLOSED). Decisión de diseño: **opción (a)** — `eventos_byte_offset` es el **offset de inicio** del
> evento de commit confirmado y `eventos_prefix_sha256` cubre **sólo** el prefijo pre-commit. **NO** se
> cambia el orden real de R0-03 (`turno.confirmar` → escribir `M` → apendar el commit event),
> `transicion.py` intacto. Sólo se modificó `doc/specs/2026-09-22-r1-05-kernel-normativo.md`
> (**4651 → 4838** líneas, delta **+187**). SPEC v9 **intacta**. Sin PLAN, sin implementación, sin
> commit, sin D21, sin cambio de C2-LITE.

---

## 0. Qué se hizo, en una frase

Se sustituyó la lectura **autorreferencial** de `eventos_byte_offset`/`eventos_prefix_sha256`
(«prefijo que incluye el commit event») por una **representación de dos piezas contiguas**
`ConfirmedEventAnchor(M, E)`: el **prefijo pre-commit** por huella + el **evento de commit canónico**
por identidad/carga canónica ligado a `M`. El prefijo hasheado ya no contiene al commit event, de modo
que el hash no se incluye a sí mismo.

---

## 1. El defecto (N-1) y por qué (a)

**Defecto.** Con la lectura anterior, `TARGET.eventos_byte_offset` debía ser a la vez el EOF
(para casar con `tail(E) == commit_event.id`) y computable antes del commit event (orden real
R0-03: `M` se escribe **antes** de que el evento esté en `E`). Las dos cosas son incompatibles; y la
lectura que incluye el commit event produce `eventos_prefix_sha256 = sha256` de bytes que contienen el
propio `eventos_prefix_sha256` (`commit_event.datos` contiene el `TARGET`), es decir una **huella
autorreferencial** sin punto fijo. Cadena exacta en `VERIFICACION-SOL-CLOSURE-R1-05.md §2.2`.

**Por qué (a) y no (b).** (b) exigía reordenar el COMMIT (apendar el evento antes de escribir `M`) y
retirar la huella de `E` de `commit_event.datos`. Eso toca el orden real de R0-03
(`transicion.py`), que el enunciado prohíbe cambiar, y además no elimina la circularidad por sí solo
(el commit event sigue conteniendo el `TARGET`). (a) es **quirúrgica**: sólo redefine la **semántica de
una magnitud** ya existente, sin tocar el orden real, sin añadir campos y sin ciclo.

**Por qué no se añade una huella de `C` a `M`.** Se verificó primero que los bindings canónicos
existentes **bastan** (ver §2). Añadir a `M` un `commit_event_sha256` reintroduciría la autorreferencia
(`C` contiene a `M`, así que la huella se incluiría a sí misma, sea cual sea la proyección). El
enunciado pedía «PRIMERO intentar demostrar que los bindings canónicos existentes son suficientes»:
se demuestra.

---

## 2. Prueba de suficiencia de los bindings canónicos SIN `U` (Q1/Q2/Q3)

Tras `unlink U` sólo quedan `M` y `E`. El ancla es el propio `M`, sin huella de `C`:

```
verificar_commit_event_confirmado(M, E):     # NK1.3 r.1-bis
 1. sha256(bytes(E)[0:O]) == H                              # Q1: prefijo pre-commit intacto
 2. boundary de registro EXACTAMENTE en O (framing JSONL)  # el commit empieza en O
 3. C.id == M.evento_confirmado_id                          # identidad lógica de la cola
 4. C.tool == "turno.confirmar"
 5. C.tipo ∈ {turno_confirmado, sesion_activada, estado_inicializado}
 6. C.id == uuid5(NS, f"{C.datos.campaña_id}:{C.datos.turno_tx_id}:commit").hex
    ∧ C.datos.campaña_id == M.campaña_id
 7. C.datos (EstadoPartida v2) == M campo a campo
```

- **Q1** (un byte de `[0:O]` cambiado, misma longitud) → pieza 1. ✔
- **Q2** (commit event sustituido, misma longitud, contenido distinto) → si cambia `id`, pieza 3; si
  cambia `datos`, piezas 6/7; si cambia `tipo`/`tool`, piezas 4/5. ✔
- **Q3** (mismo `id`, `datos`/`timestamp`/bindings alterados) → `datos` y bindings son **load-bearing**
  (piezas 6/7); `timestamp` no es load-bearing y así se declara (NK1.3 r.1-bis). ✔ (forma condicional
  del enunciado: «si esos campos son load-bearing»).

**Aciclicidad (argumento).** `M` no contiene ninguna función de `C`; `C` contiene `M` (vía `datos`).
La verificación compara **contenido** de `C` contra `M` (piezas 6/7) e identidad/boundary (1-5), sin
que `M` hashee `C`. No hay ciclo. **Prohibido** cualquier `commit_event_sha256` en `M`.

---

## 3. Cierre por finding

### N-1 / C-1 — `E` con ancla de commit no autorreferencial (Critical) — CLOSED

- **Sección corregida.** NK1.1 (filas `evento_confirmado_id`/`eventos_byte_offset`/
  `eventos_prefix_sha256`, reglas 4/4-bis); NK1.2 (`representacion`); NK1.3 regla 1-bis
  (`ConfirmedEventAnchor` + `verificar_commit_event_confirmado`); N37.
- **Construcción.** NK9.2 pasos 3-5 (`e_precommit_offset`/`e_precommit_sha256`), paso 8
  (`COMMIT_PENDIENTE`), paso 9; NK9.3 paso 1; NK9.4 (`COMMIT_PENDIENTE` + bucket `TARGET` corregido);
  NK9.5 (`eventos_byte_offset := e_precommit_offset`); NK9.7 (fila `COMMIT_PENDIENTE`).
- **Arranque/recovery.** NK8.3 0.b-0 (verifica prefijo **y** commit event), pasos 5 y 8;
  NK11.2-bis escalón 3; NK11.4 pasos 5 y 8.
- **Validador.** NK12.2 e-bis.1.
- **Crash table / oráculo.** NK14 (fila «estado confirmado de `E`»; fila COMMIT final); K-A fila 23,
  J6, H1, **H14/H15 nuevas**; NK15 A55/A56.

### C-2 — TARGET con hashes finales (Critical, componente `E`) — CLOSED

`TARGET.eventos_byte_offset := e_precommit_offset` (inicio del commit event) y
`TARGET.eventos_prefix_sha256 := e_precommit_sha256` (hash del prefijo pre-commit), **sin recálculo tras
el append** (NK9.3 paso 1, NK9.5). Los componentes `S`/`N` ya eran correctos y no se tocan.

### G-1 — prefijo confirmado de S/N/E — CLOSED

`S`/`N` siguen con su par offset+hash. `E` pasa a `ConfirmedEventAnchor` (prefijo pre-commit + commit
event canónico), coherente, calculable por el productor y verificable tras `unlink U`.

### PVR-2 / PVR-3 — CLOSED

Ver `SIMULACION-E-COMMIT-ANCHOR-R1-05.md` E1/E2/E3 (PVR-2) y E1 (PVR-3). El commit normal produce
`TARGET` válido; el crash M-antes-de-evento es recuperable; el after-event es idempotente.

### No regresión de C-3..C-8 y M-1 — confirmado por inspección

Los cambios sólo tocan el ancla de `E` del COMMIT y su preflight. `atribuir_tail` (C-3) no se toca: la
cola posterior de `E` sigue adjudicándose por él, ahora explícitamente separada de la parte A. `tool
batch`/`tool plans` (C-4/C-5/C-6), CREATE (C-7), `PUBLICAR_EFECTO_APLICADO` (C-8) y `TestigoStorage`
(M-1) no se modifican. Sin regresión.

---

## 4. Frontera PLAN / KERNEL

El kernel responde sin decisión futura a: qué es exactamente el estado confirmado de `E`; cómo se
calcula el par offset+huella sin autorreferencia; cómo se verifica el commit event **tras** `unlink U`;
qué se clasifica como `COMMIT_PENDIENTE` y cómo se completa; y cómo se separa el commit confirmado de
la cola posterior de una `U` nueva. **El PLAN** sólo decide: módulos, helpers privados, factorización,
wave order, tests.

---

## 5. Impacto arquitectónico

**NO.** C2-LITE congelada: sin `Event v2`, sin `campaña_id` en `Evento`, sin `checkpoint.json`, sin
segundo coordinador/diario, sin capítulo R1, sin migración productiva R1-06, sin campos nuevos en `M`
(se **redefine** la semántica de `eventos_byte_offset`/`eventos_prefix_sha256` ya existentes). Un
veredicto nuevo (`COMMIT_PENDIENTE`) es un caso de la máquina R0-03 **ya existente** (estado-antes-de-
evento), no un camino nuevo.
