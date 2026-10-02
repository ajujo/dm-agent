# W2-CONTRACT — Adopción/registro legacy + entry point + selector (R1-06)

> Extracción literal del PLAN R1-06 congelado (`doc/plans/2026-10-01-r1-06-…md`), §5.3/§5.4/§5.4.1/
> §5.7/§6/§7.1/§8 W2, y de `ADJUDICACION-R1-06.md` D1-D7 + C-1/R-1/R-2. **No crea autoridad nueva.**
> Base: `59c81ebd5ca926525dcebb2d8e70b2f8d1497cb0` (W1 CLOSED AND COMMITTED).

## 1. Scope (una sola wave, tres subcontratos)

- **W2.a** identidad/adopción legacy → `estado/adopcion_legacy.py` (capability; **no** writer).
- **W2.b** entry point administrativo → `cli.py` (`migrar-storage`) + `estado/migracion.py`.
- **W2.c** publicación del selector → `estado/seleccion.py` (writer existente R1-04).

No se crean waves nuevas. DoD verde sólo si las tres funcionan juntas.

## 2. Objetivo

Registrar campañas legacy (`meta.json` v1) **sin apendar eventos**, con backup VERIFIED previo,
publicar el selector current **sólo** si procede (§5.3) y exponer el entry point administrativo
que alcanza una campaña no registrada por identidad explícita.

## 3. W2.a — precondiciones / postcondiciones

| aspecto | contrato |
|---|---|
| entrada | `DiagnosticoStorage` adoptable (**L3**) + `ManifestBackup` VERIFIED + `--campaña <id>` |
| precondiciones | backup VERIFIED; legacy detectada (W1); `id` válido (`Campaña._validar_id`); destino `meta.json` ausente o **idéntico**; campos derivables §5.4.1 |
| salida | `campañas/<c>/meta.json` escrito por el **único** writer físico `GestorEstado.escribir_meta_por_texto` |
| flujo | `adopcion_legacy` → `escribir_meta_por_texto` → `estado/io._escribir_json_atomico` |
| idempotencia | `meta.json` existe y bytes == esperado ⇒ **no-op**; difiere ⇒ **fail-closed**; no reescribe |
| invariantes | 0 eventos; `eventos.jsonl` byte-idéntico (bytes/size/sha256; si ausente, sigue ausente); 0 `campaña_creada`; 0 `mtime` como autoridad; per-campaign |

**Campos `Campaña` (§5.4.1):** `id` = nombre del directorio (DIRECTLY_PRESENT); `nombre` = id
(ADMIN); `creado_en` = `min(timestamp)` físicamente presente y **atribuible** (cota inferior,
DERIVABLE_LOWER_BOUND), o **fail-closed** si no hay ninguno; `version_schema` = 1
(`VERSION_ESQUEMA_CAMPAÑA`, DIRECTLY_PRESENT). `creado_en` **nunca** `now()`/`mtime`/`ctime`.

## 4. W2.b — entry point (§7.1)

- `dm-agent migrar-storage --campaña <id>` — identidad explícita, **sin** depender de `meta.json`,
  selector current, `Sesion.ultima` ni `mtime`.
- sin `--campaña`: enumera legacy bajo `storage/campañas/` (read-only) y no muta sin `--campaña`/
  `--todas`; `--dry-run` ⇒ sólo clasificación.
- `--seleccionar`: publica/actualiza el selector current explícitamente.
- Validación del id: nombre simple, directorio real bajo `storage/campañas/`, no symlink, no `..`/
  absoluto.
- Root permitido: `storage/campañas/<id>` y `storage/_backups/<id>/<migracion_id>/`.
- Flujo: detección read-only (W1) → backup verificado (W0) → adopción (§5.4) → selector (§5.3).
- Errores tipados + mensaje accionable + exit code.
- **Nunca** pasa por `resolver_campaña` normal / `validar_registrada` / selector / `campaña_activa`.

## 5. W2.c — selector (§5.3)

1. `--campaña X` explícito identifica el objetivo; no lo elige el selector.
2. Una operación de migración/registro **no reescribe** el selector current por defecto. Publica
   sólo si `--seleccionar` **o** si no existe selector (S0).
3. `campaña_activa` nunca sobreescribe un S1 válido.
4. S2/S3 ⇒ fail-closed; reparación administrativa explícita, no automática.
5. Publicación atómica/idempotente, sólo por `guardar_seleccion_de_campaña`.
6. Antes de un reemplazo que cambie el valor, backup en
   `storage/_backups/_selector/<timestamp>/seleccion_campana.json`.
7. Migrar A no cambia el selector de B/C/D.

## 6. D6 — U pendiente

`R0-03` → `admitir_unidad`; si hay `U`, recovery R1-05 primero. W2 **no migra** bajo `U` pendiente,
no la borra, no la recupera, no interpreta efectos ⇒ fail-closed accionable.

## 7. Gates W0/W1 (no reinterpretar)

- `ManifestBackup` con companion `manifest.sha256` (no autoreferente); `verificado=True` es la
  precondición de mutación; RESTORABLE es del contrato de consumo, no exigido por W2.
- W1 `DiagnosticoStorage` es la única clasificación; no se duplica classifier. Adoptable = L3.
  CORRUPT/UNKNOWN/MIXED_SCHEMA no entran.
- G-E1: `meta.json -> {escribir_meta_por_texto}` exacto. No segundo writer, no ampliar
  `PRIMITIVOS_ATOMICOS`.
- G-L: `estado/adopcion_legacy.py` se autoriza como **caller administrativo** del writer existente.

## 8. Non-goals (W3-W7)

No transformar `M`; no crear `estado_partida.json`; no reconciliar historia; no journal de migración;
no startup integration; no retirar fallbacks; no tocar `U`/C2-LITE/proofs/ancla; no tocar storage real.

## 9. Desviación registrada respecto al texto W2 del PLAN

El PLAN §8 W2 lista `estado/migracion.py` + `esquemas/migracion.py` (journal) como salida. La
instrucción de esta wave fija **NO JOURNAL (W5)**. Se implementa `estado/migracion.py` como
orquestador **sin** journal durable ni `esquemas/migracion.py`; el journal/crash windows quedan
íntegramente en W5. Ninguna otra semántica del PLAN se reinterpreta.
