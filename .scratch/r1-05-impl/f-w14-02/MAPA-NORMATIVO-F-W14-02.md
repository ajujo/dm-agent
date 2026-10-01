# MAPA NORMATIVO — F-W14-02 (durabilidad de la transición de escena)

> Documento **NO normativo**. Extracción y anclaje de las cláusulas que gobiernan el finding
> **F-W14-02** (MODERATE). Autoridad normativa ÚNICA:
> `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (APPROVED/CANONICAL).
> La spec v9 `doc/specs/2026-09-21-r1-05-checkpoint-autosave-coherente.md` es HISTORICAL/NON-NORMATIVE:
> se cita sólo como procedencia del reproducible.

---

## 1. Finding

**F-W14-02 — La transición de escena no materializa la subop/representación que el kernel exige.**

- **Severity:** MODERATE.
- **Tipo:** KERNEL/IMPLEMENTATION MISMATCH + TEST GAP asociado.
- **Owner wave:** **W9** (planning/adaptador durable) con el productor del efecto de escena
  (`coordinador.py`); **W14 no introduce el defecto**, sólo lo hizo visible al exigir A34.

## 2. Cláusulas kernel

| cláusula | kernel | requisito |
|---|---|---|
| **NK7.2 paso 2** (`:2148`) | `s.nombre == "escena.transicionar"` ∧ efecto `APPLIED` ∧ `escena_destino_normalizada != None` ⇒ aporta su ventana de `N` | la escena `APPLIED` entra al contexto por el paso 2, no por el paso 1 genérico |
| **NK7.2 regla 2** (`:2162-2166`) | una subop `escena.transicionar` `APPLIED` aporta ventana **y** destino estructurado | la escena APPLIED está DENTRO del contexto |
| **NK7.2 regla 5** (`:2170-2172`) | `INTENT`/`NOT_APPLIED`/`UNDECIDABLE` no aportan contexto | sólo lo aplicado cuenta |
| **NK9.5** (`:3069`, `:3136-3148`) | `applied_scene_subops := nombre == "escena.transicionar"` APPLIED; `escena_target` = `escena_destino_normalizada` de mayor `effect_seq`; `escena_actual := escena_target`; se materializa **en el COMMIT** | dueño único del destino de escena |
| **NK15 A34** (`:4709`) | «contexto reconstruido con campos existentes: una escena `APPLIED` aparece en el contexto» | criterio de conformidad |
| **Kernel `:518-519`** | `escena_origen`/`escena_destino_normalizada` son «sólo `escena.transicionar`» (autoridad del destino, NK9.5) | el campo sólo tiene sentido en esa subop |
| **Kernel `:1001-1017`** | caso escena: el efecto real es un apéndice a `N` con `escena_destino_normalizada` persistida antes; `tags[1] == escena_destino_normalizada` (POSICIÓN FIJA = autoridad) | representación estructurada |
| **Kernel `:436`** | `escena_destino_normalizada` es parte de la identidad coherente sellada | one-effect-one-owner-one-proof |

## 3. Cláusulas de la spec v9 (procedencia del reproducible, NON-NORMATIVE)

| ancla | requisito |
|---|---|
| **R1-05 §7.4 R1-05-153** (`:1267-1275`, `:3539-3556`) | `escena.transicionar` se inscribe como suboperación `APPEND_BACKED` con su `PruebaAppend` propia y `escena_destino_normalizada` |
| **R1-05-K1.10** (`:1299`) | `tags[1] == escena_destino_normalizada` — posición fija = autoridad estructurada |
| **G-23** (`:4713`) | `transicion_escena` sólo se produce por el camino de transición de escena; el único productor (`escena.transicionar`) inscribe la subop `APPEND_BACKED` **con `escena_destino_normalizada`**; apendar sin subop ⇒ rojo |
| **§13.3** (`:1306`) | el COMMIT usa el campo de `U`, no el tag de `N` |
| **R1-05-13bis / I-22 / G-28 / G-33** (`:620`, `:1416`, `:4718`, `:4723`) | ordinales contiguos base 0 sin contador persistido; ningún estado durable (en particular la escena) se deriva del próximo libre |
| **R1-05-153** (`:1267-1275`) | representación durable de la escena |

## 4. Cadena producto (path real)

```
herramientas/planificadores.py:114    crear_planificador_escena
        ↓
estado/planificacion.py               PlanInvocacion.entradas_n
        ↓
estado/coordinador.py:1143-1157       publicar_invocacion_planificada
        ↓
estado/coordinador.py:869-910         construir_efecto_n  (escena_destino_normalizada=None)
        ↓
subop nombre="n.registrar"            (subop genérica, dueño equivocado)
        ↓
estado/commit.py:420-438              escena_target  (siempre predecesor)
```

## 5. Propiedades exigidas

- **one-effect-one-owner-one-proof:** el productor `escena.transicionar` es el **único** dueño del
  efecto de escena, con `PruebaAppend` y `escena_destino_normalizada`.
- **scene target:** `escena_target` = `escena_destino_normalizada` de la subop `APPLIED` de mayor
  `effect_seq`; vacío ⇒ escena del predecesor.
- **`M.escena_actual`:** se materializa en el COMMIT desde la escena aplicada.
- **retry / crash-recovery:** la subop inscrita antes del efecto permite recovery idempotente sin
  reejecutar el efecto.
- **R1-06/R2 boundary:** el fix **no** migra `storage/` legacy ni atraviesa la frontera R1-06; sólo
  corrige la inscripción durable del efecto en el camino actual.
