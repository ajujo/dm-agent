# Verificación — Ancla de commit de `E` (`ConfirmedEventAnchor`) — Corrección quirúrgica final

> Verificación mecánica por lectura del kernel corregido
> (`doc/specs/2026-09-22-r1-05-kernel-normativo.md`, **4651 → 4838** líneas). Autoridad de findings:
> `VERIFICACION-SOL-CLOSURE-R1-05.md` (**1 Critical N-1**). Adjudicación:
> `ADJUDICACION-E-COMMIT-ANCHOR-R1-05.md`. Simulación: `SIMULACION-E-COMMIT-ANCHOR-R1-05.md`. Repo
> `main` @ `89228a9`. SPEC v9 **intacta**. Sin PLAN, sin implementación, sin commit, sin D21, sin
> cambio de C2-LITE. Opción **(a)** aplicada; orden real de R0-03 **intacto**.

---

## 1. Cierre N-1 / C-1 / C-2 / G-1 / PVR-2 / PVR-3

| finding | sev. | estado | evidencia mínima |
|---|---|---|---|
| **N-1** | Critical | **CLOSED** | NK1.3 r.1-bis (`ConfirmedEventAnchor` + `verificar_commit_event_confirmado`), NK9.2 pasos 3-5/8/9, NK9.3 paso 1, NK9.4, NK9.5, NK9.7, NK8.3 0.b-0/5/8, NK11.2-bis escalón 3, NK11.4 pasos 5/8, NK12.2 e-bis.1, NK14, A55/A56, H1/H14/H15 |
| **C-1** | Critical | **CLOSED** | NK1.1 reglas 4/4-bis; `O` = offset de INICIO del commit event; `H` = hash del prefijo **pre-commit** (no incluye `C`); Q1/Q2/Q3 cubiertos |
| **C-2** | Critical | **CLOSED** | NK9.3 paso 1 + NK9.5: `eventos_byte_offset := e_precommit_offset`, `eventos_prefix_sha256 := e_precommit_sha256`, sin recálculo tras el append; `S`/`N` intactos |
| **G-1** | — | **CLOSED** | `S`/`N` con offset+hash; `E` con `ConfirmedEventAnchor` (prefijo + commit event), coherente y verificable tras `unlink U` |
| **PVR-2** | — | **CLOSED** | Simulación E1/E2/E3: commit normal → `TARGET` válido; crash M-antes-de-evento → `COMMIT_PENDIENTE` recuperable; after-event → `TARGET` idempotente |
| **PVR-3** | — | **CLOSED** | Simulación E1: `TARGET` con offsets+hashes coherentes (incluido `E`, sin autorreferencia) |

---

## 2. Requisitos del HARD STOP

| condición | estado | dónde |
|---|---|---|
| no autorreferencia | **sí** | `H = sha256(bytes(E)[0:O])` cubre sólo bytes **anteriores** a `C`; `C.datos` contiene `M` pero `M` no hashea `C`; **prohibido** `commit_event_sha256` en `M` (NK1.3 r.1-bis) |
| commit normal produce `TARGET` válido | **sí** | E1; NK9.4 bucket `TARGET` sin `len(E) == O` |
| crash M-antes-de-evento recuperable | **sí** | E2; `COMMIT_PENDIENTE` (NK9.4/NK9.2 paso 8/NK9.7/NK14) |
| crash after-event idempotente | **sí** | E3; bucket `TARGET` ⇒ cero re-despacho (NK9.7) |
| prefix corruption detectada | **sí** | E4; pieza 1 de `verificar_commit_event_confirmado` (Q1) |
| commit-event corruption detectada incluso tras `unlink U` | **sí** | E5/E6; piezas 2-7; ancla = `M`, no `U` (Q2/Q3) |
| nueva `U` posterior compatible | **sí** | E7; parte A (prefijo+commit event) separada de la parte B (tail por `atribuir_tail`) |
| 0 Critical conocidos | **sí** | §1 |
| 0 Moderate conocidos | **sí** | — |
| 0 cambio arquitectónico | **sí** | §5 |

---

## 3. No autorreferencia — comprobación explícita

```
O := M.eventos_byte_offset        # INICIO del evento de commit
H := M.eventos_prefix_sha256      # = sha256(bytes(E)[0:O])  (prefijo PRE-COMMIT)
C := commit_event canónico        # empieza en O; C.datos contiene el TARGET (== M); C.id == M.evento_confirmado_id
```

- `H` depende **sólo** de bytes `[0:O]`, que existen **antes** de construir/apendar `C`. ✔
- `C` contiene a `M` (vía `datos`); `M` **no** contiene ninguna función de `C`. Relación **acíclica**. ✔
- **Prohibido** exigir `eventos_byte_offset == len(E)` tras el append y **prohibido** que
  `eventos_prefix_sha256` dependa de bytes que lo contienen (NK1.1 regla 4-bis, NK1.3 r.1-bis,
  NK9.5 coherencia). ✔

---

## 4. Simulaciones E1..E7

Ver `SIMULACION-E-COMMIT-ANCHOR-R1-05.md`: **E1** commit normal; **E2** crash M-before-event; **E3**
crash after-event (idempotente); **E4** prefijo corrupto (FAIL CLOSED); **E5/E6** commit event corrupto,
incluso tras `unlink U` (FAIL CLOSED); **E7** nueva `U` posterior (sin falsa corrupción). Todas
deterministas, una acción por disco.

---

## 5. Architecture guard

| prohibición | estado |
|---|---|
| no `Event v2` | respetado |
| no `campaña_id` en `Evento` | respetado |
| no `checkpoint.json` | respetado |
| no segundo coordinador / diario | respetado |
| no capítulo R1 / no migración productiva R1-06 | respetado |
| no campos NUEVOS en `M` (sólo semántica de los existentes) | respetado |
| orden real de R0-03 (estado antes de evento) | **intacto** |
| SPEC v9 intacta | sí |
| sin D21 / sin PLAN / sin implementación / sin commit | sí |

---

## 6. Veredicto

**KERNEL R1-05 LISTO PARA MICRO-CLOSURE FINAL.** N-1/C-1/C-2/G-1/PVR-2/PVR-3 **CLOSED**;
C-3..C-8 y M-1 **sin regresión** (CLOSED); E1..E7 deterministas; 0 Critical, 0 Moderate, 0 cambios de
arquitectura. No se lanza Sol (HARD STOP respetado).
