# STORAGE-MAP R1-06 — storage real, artefactos, owners y readers/writers

> Recon R1-06 sobre `storage/` **real** (read-only; no se tocó ningún fichero).
> Base `fc3b16b`. Layout y rutas verificados contra el código (`estado/`, `nucleo/`, `persistencia/`).

---

## 1. Inventario físico REAL (estado al inicio del recon)

```
storage/
├── _backups/
│   └── r1-02/
│       └── C-13b-antes-6df68f1.txt         # manifest sha256 de 18 ficheros (backup manual R1-02)
├── campañas/
│   ├── campana_bench_a/   → combates/, eventos.jsonl                 (SIN meta.json, SIN M)
│   ├── campana_demo/      → combates/, fichas/tyr.json, narrativa/   (SIN meta.json, SIN M)
│   │                       narrativa/{bitacora.md, entradas.jsonl}, eventos.jsonl
│   ├── campana_qa_turno/  → combates/, fichas/tyr.json, eventos.jsonl(SIN meta.json, SIN M)
│   └── campana_tyr/       → combates/, fichas/tyr.json, eventos.jsonl(SIN meta.json, SIN M)
├── personajes/            # VACÍO (legacy top-level, 0 ficheros)
└── sesiones/              # 29 × sesion-YYYYMMDD-HHMMSS.jsonl
```

**Hechos medidos (no supuestos):**
- **4 campañas reales** (`campana_bench_a`, `campana_demo`, `campana_qa_turno`, `campana_tyr`).
- `find storage -name "estado_partida*.json"` → **0** ficheros `M` en todo `storage/`.
- `meta.json` de campaña → **0** existe (las 4 son **legacy** por definición R1-01).
- `storage/seleccion_campana.json` → **AUSENTE** (nunca se ha elegido por el selector persistente).
- `storage/_backups/` → **1** artefacto: el manifest manual de R1-02.
- `storage/personajes/` → directorio **vacío** (path legacy pre-`campañas/<id>/fichas/`).
- No existe `storage/campañas/<c>/snapshots/` en ninguna campaña.

---

## 2. Artefactos del contrato (path → owner → schema → reader → writer)

| path (relativo a `storage/campañas/<c>/`) | owner | schema/versionado | reader | writer |
|---|---|---|---|---|
| `estado_partida.json` (`M`) | `GestorEstado` | `EstadoPartida` v2 (`VERSION_ESQUEMA_ESTADO=2`) | `GestorEstado.cargar_estado_partida`; `arranque.leer_m` | `GestorTransiciones.guardar_estado` → `GestorEstado.escribir_estado_partida_por_texto` (vía tool `turno.confirmar`) |
| `turno_pendiente.json` (`U`) | coordinador de unidad | `TurnoPendiente` (esquema `unidad.py`) | `arranque._leer_unidad_cruda`; coordinador | primitivas `estado/io.py` |
| `transicion_pendiente.json` (`P`) | `GestorTransiciones` (R0-03) | transición R0-03 | `transicion.reparar` | `transicion.py` (`_FICHERO_PENDIENTE`) |
| `eventos.jsonl` (`E`) | `RegistroEventosEstado` | `Evento` (append-only) | `validacion_estricta`; `atribucion`; `ancla_commit` | conmutador / `afirmar_evento` |
| `narrativa/entradas.jsonl` (`N`) | `GestorMemoriaNarrativa` | `EntradaNarrativa` (append-only) | `memoria.contexto`; `validacion_estricta` | `registrar_entrada` |
| `narrativa/bitacora.md` | `GestorMemoriaNarrativa` | proyección derivada | `bitacora_proyeccion` | `registrar_entrada` / `regenerar_bitacora` |
| `meta.json` | `GestorEstado` | `Campaña` v1 (gate `version_schema`) | `cargar_campaña`; `listar_campañas` | `GuardarCampaña` (token `ESCRITOR_CAMPAÑA`) |
| `fichas/<pj>.json` | `GestorEstado` | `Ficha` | `cargar_ficha` | `guardar_ficha` |
| `combates/<id>.json`, `combates/activo.json` | `GestorEstado` | `Combate` | `cargar_combate` | `guardar_combate` |
| `entidades/*.json` (pnj/lugares/pistas/objetivos/frentes) | `GestorEstado` | esquemas `entidades.py` | loader de entidades | `guardar_entidad` |
| `aventuras/<aid>/meta.json` | `GestorEstado`/`GestorTransiciones` | `Aventura` v1 | `cargar_aventura` | `guardar_aventura` / `cambiar_estado_aventura` |
| `snapshots/<base>_<ts>.json` | `GestorEstado` | copia del fichero anterior | (manual) | `_snapshot_si_procede` — **sólo si `snapshots=True`** |
| _(global)_ `storage/sesiones/<sid>.jsonl` | `Sesion` | JSONL append-only | `Sesion`, `Sesion.ultima` | `Sesion._append` |
| _(global)_ `storage/seleccion_campana.json` | `estado/seleccion.py` | `CampañaSeleccionada` v1 | `cargar_seleccion_de_campaña` | `guardar_seleccion_de_campaña` (atómico) |
| _(global)_ `storage/_backups/<c>/<ts>/<file>` | (migrador/operador) | copia byte a byte | (manual / future R1-06) | `migrar_archivo` (R1-05 `001`), operador (AGENTS §16) |

---

## 3. Clasificación de storage (kernel NK12.3) — mecanismo ya existente

`src/dm_agent/estado/clasificacion_storage.py` es la **autoridad** que decide si una campaña con `M`
ausente puede bootstrapear:

- **Clase A** (`es_storage_nuevo_bootstrapeable`): conjunción **P1-P8** — sin `M`/`U`/`P`, `E`/`N`
  vacíos, frescura de sesiones por **campaña objetivo**, sin entradas autoritativas por el contrato de
  directorios, **y** `meta.json` válido (P8). ⇒ `BOOTSTRAP_REQUERIDO`.
- **Clase B** (cualquier otra cosa): ⇒ `DELEGADO_R1_06`. **Es el caso de las 4 campañas reales.**

Contrato de directorios (`CONTRATO_DE_DIRECTORIOS`): `fichas`, `combates`, `snapshots`,
`entidades`, `aventuras`, `narrativa`, raíz. No consulta `mtime`; toda ambigüedad ⇒ clase B
(fail-closed).

---

## 4. Backup: inventario de infraestructura existente

Hay **dos mecanismos distintos**, y ninguno es una «API de backup» reusable hoy:

1. **Snapshots por campaña** (`GestorEstado._snapshot_si_procede`, `gestor.py:268-277`):
   copia `<base>_<timestamp>.json` en `storage/campañas/<c>/snapshots/` **antes** de sobrescribir.
   - **Desactivado en producto**: constructor por defecto `snapshots=False` (`gestor.py:198`) y
     `bucle.py:252` crea `GestorEstado(raiz_storage)` sin activarlo; `config/proyecto.json`
     `auditoria.snapshots_por_turno=false`. ⇒ **0 snapshots** en el storage real.
   - No verifica la copia; no está pensado para restauración (es best-effort de desarrollo).
2. **Backup verificado del migrador** (`scripts/migraciones/001_*.py::migrar_archivo`):
   `raiz_backups/<timestamp>/<nombre>`, `shutil.copy2`, y **verifica** sha256 del backup == original
   **antes** de escribir el v2. Es la única primitiva con el contrato `backup → verificar → mutar`.
   - El llamador pasa `raiz_backups`; el kernel fija `storage/_backups/<c>/<timestamp>/`
     (NK14.1 `:4628`). **No recorre campañas ni storage real** (lo declara en su docstring).
3. **Backup manual operado** (R1-02): `storage/_backups/r1-02/C-13b-antes-6df68f1.txt` es un **manifest
   sha256** de 18 ficheros (no copias), creado a mano según AGENTS §16.

**Respuesta a «¿qué significa consumo de backups?»**: la autoridad (PLAN R1-05 `:1549`, spec §19.7
`:4767-4773`) dice que R1-06 **consume** la primitiva «backup ANTES de mutar → verificar el backup →
retirar/reemplazar»; **no** hay hoy ninguna función con nombre estable en `src/` que R1-06 pueda
reutilizar directamente (la del migrador vive en `scripts/`, es de archivo único y no se invoca desde
el producto). R1-06 deberá **promover a primitiva productiva** el patrón verificado, o reutilizar
`migrar_archivo` con política de `raiz_backups`.

---

## 5. Puntos de arranque y lectura de `M`

- `nucleo/arranque.py::leer_m` → `(EstadoPartida|None, motivo)`.
  - **M ausente** → `(None, "")` (legal; dispara clasificación A/B).
  - **M ilegible / v1 / v≠2** → `(None, motivo)` ⇒ `RECOVERY_REQUIRED` (la puerta de versión de
    `esquemas/estado.py` lanza con la palabra «migración»).
- `GestorEstado.cargar_estado_partida` (`gestor.py:681`) → valida con pydantic; un v1 **nunca** entra
  (el gate `_validar_version` rechaza `!= 2`).
- `resolucion_campana.validar_registrada` distingue **ausente / legacy / corrupta / registrada** y para
  legacy lanza `ErrorResolucionCampaña` con «se requiere migración (R1-06)».

---

## 6. Probe read-only (evidencia empírica)

Ejecutado en `/tmp` (fuera del storage productivo, `PYTHONPATH=src`) con una campaña sintética:

```
PROBE 1  campaña legacy (sin meta.json, sin M)
  admitir_unidad → DELEGADO_R1_06  (clase_storage='B', 'M ausente con storage pre-existente')
  validar_registrada → ErrorResolucionCampaña: '… no está registrada: se requiere migración (R1-06) …'

PROBE 2  M v1
  admitir_unidad → RECOVERY_REQUIRED  ("version_schema=1 … se requiere una migración …")

PROBE 3  migrador 001 sobre payload v1
  → version_schema=2, 7 campos a null, idempotente=True

PROBE 4  M v2 migrado + E con contenido inválido
  admitir_unidad → RECOVERY_REQUIRED  (E estructuralmente roto)
```

Coincide con la autoridad: legacy sin `M` ⇒ handoff R1-06; `M` v1 ⇒ `RECOVERY_REQUIRED`; migrador de
forma idempotente; `M` migrado con fronteras `null` no puede probar historia.
