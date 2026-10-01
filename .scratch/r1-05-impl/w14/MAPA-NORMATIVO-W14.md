# MAPA NORMATIVO W14 — R1-05 CONFORMANCE / DOCS

> **Documento NO normativo.** Extracción literal de la wave W14 del PLAN aprobado
> `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (líneas 1433-1478).
> Autoridad normativa ÚNICA: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (APPROVED / CANONICAL).
> La SPEC v9 `doc/specs/2026-09-21-*` es HISTORICAL / NON-NORMATIVE y **no** se usa.
> Si el prompt de sesión contradice el PLAN, **manda el PLAN**.

---

## 1. Extracción literal de W14

### Objetivo (PLAN:1435)
> Mapear cada criterio de aceptación A1-A63 del kernel a un test concreto; actualizar docs
> estrictamente necesarias; full suite. **No features nuevas.**

### Precondiciones (PLAN:1438)
> W13.

### Ficheros previstos (PLAN:1440-1452)
- `doc/plans/2026-09-23-r1-05-checkpoint-autosave-coherente.md` (este PLAN, actualizar con la matriz
  de conformidad al cerrar).
- `docs/ARQUITECTURA.md` (modificar): retirar el `checkpoint.json` aspiracional revocado (K0.4) y
  documentar `M`/`U`; añadir el mapa SPEC→código.
- `doc/specs/2026-09-22-r1-05-kernel-normativo.md` **no se toca** (kernel cerrado).
- `tests/test_conformance_r1_05.py` (nuevo): matriz A1-A63 → test (`pytest.mark.parametrize` con el id
  del criterio y el nodeid del test que lo cubre), con un test que aserta que **todos** los criterios
  tienen cobertura.

### Cambios productivos (PLAN:1454)
> Ninguno.

### Cambios de tests (PLAN:1456)
> Matriz de conformidad.

### Invariantes del kernel implementadas (PLAN:1458)
> Verificación de NK15 (A1-A63).

### Crash windows introducidas (PLAN:1460)
> Ninguna.

### Recovery disponible en ESA MISMA WAVE (PLAN:1462)
> No aplica.

### Tests exactos (PLAN:1464-1466)
- `pytest tests/test_conformance_r1_05.py -v`
- `pytest -q`

### Gate (PLAN:1468-1474)
```
pytest -q
ruff check .
mypy src/dm_agent
python scripts/check_perfil.py
python scripts/check_linea_base.py
```

### Commit sugerido (PLAN:1476-1478)
```
docs: cierra R1-05 con matriz de conformidad A1-A63 y ARQUITECTURA actualizada

Refs: #R1-05
```

### Rollback / bisectability (PLAN)
> Sin features; revertir no cambia producto.

### Definition of Done
1. `tests/test_conformance_r1_05.py` existe, mapea A1-A63 a nodeids reales y tiene un test que
   garantiza que ningún criterio queda sin cobertura.
2. `docs/ARQUITECTURA.md` ya no lista `checkpoint.json` (K0.4) y documenta `M`/`U` + mapa SPEC→código.
3. El PLAN queda con la matriz de conformidad de cierre.
4. Gate W14 verde: `pytest -q`, `ruff check .`, `mypy src/dm_agent`, `check_perfil.py`,
   `check_linea_base.py`.
5. **0 src changes.**

### Boundary R1-06 (PLAN §10)
R1-05 **detecta / preserva evidencia / fail-closed / delega**, **nunca migra productivamente**:
- migración de `storage/` real (campañas legacy sin `meta.json`): R1-06;
- `M` v1 migrado con fronteras `null`: R1-05 devuelve `RECOVERY_REQUIRED`/`RECHAZADO(legado)` sin tocar;
- startup repair general de campañas históricas ambiguas: R1-06;
- transformación de schemas legados (v1→v2 productivo, retirada del fallback `Sesion.ultima`): R1-06;
- consumo de backups/evidence de repair: R1-06;
- UX de reanudación, capítulos estructurados (R2), UX R9, concurrencia multi-proceso: fuera.
`scripts/migraciones/001_*` se mantiene exactamente en la forma NK14.1 (forma, cero migración real).

---

## 2. Contradicciones prompt ↔ PLAN (resueltas a favor del PLAN)

| # | Prompt (§) | PLAN (autoridad) | Resolución |
|---|---|---|---|
| C-W14-1 | §57/§58: "W14 principalmente auditoría/evidence", "0 src changes", crear tests nuevos sólo si el PLAN lo exige. | PLAN W14 exige **crear** `tests/test_conformance_r1_05.py` y **modificar** `docs/ARQUITECTURA.md` + el PLAN. | Se ejecuta el PLAN: se crea la matriz y se actualizan docs. Se respeta 0 src changes. No es "feature nueva": es el artefacto de conformidad que el PLAN manda. |
| C-W14-2 | §63: nombres de artefactos `.scratch/.../w14/*.md` (MAPA, BASELINE, TRACEABILITY, AUDITORIA-HISTORIA, AUDITORIA-R1-06-BOUNDARY, VERIFICACION). | PLAN W14 no prescribe nombres de evidencia bajo `.scratch` (sólo los 4 ficheros de producto arriba). | Se usan los nombres del prompt para la evidencia (el prompt lo permite: "Si PLAN prescribe nombres distintos: usar los del PLAN y adaptar"). |
| C-W14-3 | §59: "No reescribir kernel/PLAN para coincidir con código"; PLAN W14 dice "actualizar el PLAN con la matriz de conformidad al cerrar". | El PLAN manda **añadir** la matriz de cierre, no reescribir semántica. | Se **añade** una sección de cierre al PLAN; no se altera el kernel ni se cambia semántica. |
| C-W14-4 | §53: "Kernel no modificado por implementación". | El kernel `2026-09-22-*` fue modificado en `1ef93b7` (W9) por el **repair de arquitectura autorizado F-08** + contrato D-W9-03, con adjudicación Sol. | No es violación: se documenta la cadena de adjudicación (AUDITORIA-HISTORIA §5). |

---

## 3. Ambigüedad y hard-stop

Revisión de ambigüedad frente a kernel/PLAN:

- **Forma exacta de `tests/test_conformance_r1_05.py`:** el PLAN dice "`pytest.mark.parametrize` con
  el id del criterio y el nodeid del test que lo cubre, con un test que aserta que todos los criterios
  tienen cobertura". Es determinable. Sin ambigüedad.
- **Contenido exacto del mapa SPEC→código en ARQUITECTURA:** determinable desde el PLAN §5 (tabla
  cláusula→módulo→wave).
- **Si un criterio A está cubierto por varios tests o por equivalencia semántica:** el kernel NK15
  admite la medición "observable con la suite"; el prompt §6 obliga a documentar la equivalencia
  concreta cuando la cobertura es semántica y no literal. Se hace en `TRACEABILITY-R1-05.md`.

**Resultado: 0 ambigüedades bloqueantes. No hay HARD STOP por ambigüedad.**
