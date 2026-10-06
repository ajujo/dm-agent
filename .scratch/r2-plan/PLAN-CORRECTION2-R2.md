# PLAN-CORRECTION2-R2 — cierre de M2/M3-01 y de LOW-A/LOW-B/LOW-C

> **PLAN artifact.** No modifica producto, tests ni stagea/commitea. Base de producto
> (lógica) `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`. `CURRENT HEAD == PRODUCT BASE`
> (no hay commit posterior de R3 en `main` al redactar esto).
>
> Entrada autoritativa: `.scratch/r2-plan/VERIFICACION-SOL-PLAN-R2-CLOSURE.md`
> (REJECT: 0 Critical / 1 Moderate `M2/M3-01` / 2 LOW + nota LOW-C).
>
> Decisión: **OPTION (a) PRESERVACIÓN ESTRICTA.** Se mantiene **R2-A5 = A**; no se degrada
> «regresión preservada». Se separa **WORLD TRUTH** de **LEGACY OUTPUT PROJECTION** y se
> sustituye la contabilidad de `defs` por contabilidad de **propiedades/asertos**. M1 no se
> reabre (sólo se aplica LOW-C de wording).

---

## 0 — Qué cambia y dónde

| artefacto | cambio |
|---|---|
| `doc/plans/2026-10-06-r2-script-escena-verdad.md` | §4.2 (`riesgos`, `opciones_sugeridas`, `EfectosEntrada`, `iluminacion` opcional, `aliases_destino`); §4.7 nueva (proyección + resolución); §6.1 reclasificada A/B/C/D; §6.3 A-oracle; W0/W3/W5; §3 (20 refs); §14; M1.7 (LOW-C) |
| `PROPERTY-EQUIVALENCE-MAP-R2.md` | **nuevo**: 45 propiedades, P_before = P_after, 0 pérdida |
| `TEST-RETIREMENT-MAP-R2.md` | 18→**20** refs; filas 80/84 corregidas; puntero al mapa de propiedades |
| `TEST-MAP-R2.md` | 18→**20**; puntero al mapa de propiedades |
| `RISK-MAP-R2.md` | +R-13 (pérdida de propiedad legacy), +R-14 (alias global), +X-07 (contaminación de proyección) |
| `PLAN-VERIFICATION-R2.md` | M2/M3-01 cerrado; checklist actualizada |
| `PLAN-CORRECTION-R2.md` | historial; 18→20; puntero a esta corrección |

No se editan `VERIFICACION-SOL-PLAN-R2.md` ni `VERIFICACION-SOL-PLAN-R2-CLOSURE.md`.

---

## 1 — Clasificación legacy (A/B/C/D)

`ESCENAS` + `datos["escena"]` + `normalizar_destino` + `_seleccionar_opciones_escena`
(`src/dm_agent/herramientas/escena.py`):

| campo/efecto | emisión | clase | representación nueva |
|---|---|---|---|
| `id`, `nombre`, `descripcion` | `ESCENAS` + `datos["escena"]` | **A** WORLD/SCRIPT | `Escena.id`/`titulo`/`descripcion` |
| `opciones` (base) | `ESCENAS` | **A** contenido/presentación autorado | `Escena.opciones_sugeridas: list[str]` |
| `riesgos` | `ESCENAS` + `datos["escena"]` | **A** WORLD/SCRIPT | `Escena.riesgos: list[str]` |
| `efectos_de_entrada` | `ESCENAS` + `datos["escena"]` | **A** WORLD/SCRIPT | `Escena.efectos_de_entrada: EfectosEntrada` |
| `condiciones_de_acceso` | `ESCENAS` | **A** WORLD/SCRIPT | `Acceso.cerradura.requisito: Requisito` |
| `iluminacion` | — (no existía) | **A** sólo si la prosa la afirma; si no, **ausente** | `Escena.iluminacion: Iluminacion \| None` (`None` = NOT SPECIFIED) |
| `opciones` (rotadas) | `datos["escena"]` | **C** SYNTHETIC RUNTIME | `_rotar_opciones_md5` (idéntica al legacy) |
| `estado == "activa"` | `datos["escena"]` | **C** SYNTHETIC RUNTIME | `proyectar_escena_compatibilidad` (derivado del puntero) |
| `ganchos` | `datos` | **C** SYNTHETIC RUNTIME | `opciones[:3]` |
| `ALIAS_DESTINO` | `normalizar_destino` | **D** RESOLUTION COMPAT | `GuionAventura.aliases_destino: dict[str,str]` (global) |
| `Acceso.alias` | — (nuevo) | **D** RESOLUTION COMPAT | local, nunca precede al global |

---

## 2 — Esquema exacto (W0)

```python
class EfectosEntrada(BaseModel):
    """Forma exacta de los dicts legacy; None = clave ausente, False = clave presente False."""
    model_config = ConfigDict(extra="forbid")
    cambia_hp: bool | None = None
    requiere_llave: bool | None = None
    pierde_tiempo: bool | None = None
    revela_peligro: bool | None = None

    def a_dict(self) -> dict[str, bool]:
        return {k: v for k, v in self.model_dump().items() if v is not None}

class Escena(BaseModel):
    ...
    descripcion: str
    iluminacion: Iluminacion | None = None          # None = NOT SPECIFIED BY SCRIPT
    opciones_sugeridas: list[str] = Field(default_factory=list)
    riesgos: list[str] = Field(default_factory=list)
    efectos_de_entrada: EfectosEntrada = Field(default_factory=EfectosEntrada)
    accesos: list[Acceso] = Field(default_factory=list)
    ...

class GuionAventura(BaseModel):
    ...
    aliases_destino: dict[str, str] = Field(default_factory=dict)   # D: global, context-free
```

- `flags` deja de ser stand-in de `efectos_de_entrada` (sigue siendo flags canónicas del
  guion, sin duplicar la misma verdad legacy).
- `EfectosEntrada` preserva **cada key/value** asertado; no es rules engine.

---

## 3 — Proyección de compatibilidad (W5, §4.7.1)

`proyectar_escena_compatibilidad(escena, personaje_id)` reproduce la forma legacy exacta de
`datos["escena"]`: `id`, `nombre`, `descripcion`, `estado="activa"`, `opciones` (rotadas md5),
`riesgos`, `condiciones_de_acceso`, `efectos_de_entrada` (`a_dict()`). La rotación md5
(`md5(f"{personaje_id}:{id}") % len`) **no cambia** en R2.6. `ganchos = opciones[:3]`.
Se separa de `ContextoDM`/`ContextoJugador` (anti-spoiler intacto).

---

## 4 — Resolución de destino (W5, §4.7.2)

Precedencia exacta: (1) **ID exacto** de escena; (2) **alias global** `aliases_destino`
(context-free, se evalúa aunque `escena_actual == ""`); (3) **alias local** de `Acceso` de la
escena actual; (4) sin coincidencia → `None` ⇒ `ok=False` determinista. La precedencia no se
inventa: (1)+(2) son el orden legacy; (3) es extensión que nunca precede a (2). Con
`escena_actual == ""`, (1)+(2) siguen funcionando; un destino que sólo case por (3) falla
cerrado (no escena genérica).

---

## 5 — M2 cierre

M2 se cierra sólo si **toda** propiedad asertada de las 8 escenas tiene representación
estructurada o proyección determinista **sin inventar hecho**:

- `riesgos` → `Escena.riesgos` (A, mismo orden/texto/cardinalidad).
- `efectos_de_entrada` → `EfectosEntrada` (A, dict exacto vía `a_dict()`).
- `opciones` → `Escena.opciones_sugeridas` (base A) + rotación md5 (C).
- `estado="activa"` → proyección derivada (C), no field canónico.
- `ALIAS_DESTINO` → `aliases_destino` global (D), context-free.
- Iluminación → `iluminacion=None` (NOT SPECIFIED; no se infiere).

## 6 — M3 cierre

Dos tablas complementarias:
- `TEST-RETIREMENT-MAP-R2.md`: **112 defs** (KEEP 44 / MIGRATE 46 / REPLACE 22 / RETIRE 0).
- `PROPERTY-EQUIVALENCE-MAP-R2.md`: **45 propiedades** (P_before = P_after = 45;
  `P_before - P_after = ∅`; 0 pérdida inexplicada; 1 cambio declarado por autoridad: `P-18`).

---

## 7 — LOW-A / LOW-B / LOW-C

- **LOW-A:** plan §14 corregido a `KEEP 44 / MIGRATE 46 / REPLACE 22 / RETIRE 0`.
- **LOW-B:** «18» → **20** refs directas; fila 80
  (`test_destino_desconocido_tiene_ambas_claves`) pasa a **no**; fila 84
  (`test_cambia_hp_siempre_false`) pasa a **sí**.
- **LOW-C:** M1.7 aclara que **L4 es `M` v1** y sólo llega a v2 vía `001`; no se describe un
  L4 crudo como entrada directa de `002`.

---

## 8 — Self-review (encargo §47)

| check | resultado |
|---|---|
| ¿`Escena` representa `riesgos`? | **sí** (`Escena.riesgos: list[str]`) |
| ¿Se puede emitir exacto `efectos_de_entrada`? | **sí** (`EfectosEntrada.a_dict()`) |
| ¿Se reproducen opciones y rotación md5? | **sí** (`opciones_sugeridas` + `_rotar_opciones_md5`) |
| ¿`estado="activa"` es derivado? | **sí** (proyección; no field canónico) |
| ¿Alias globales funcionan sin escena actual? | **sí** (paso 2 de §4.7.2) |
| ¿Iluminación puede ser unknown sin inventar? | **sí** (`None` = NOT SPECIFIED) |
| ¿Mapean todos los asertos de `datos["escena"]`? | **sí** (P-09..P-13, P-27..P-29) |
| ¿Toda propiedad vieja tiene P_after? | **sí** (45 = 45) |
| ¿Counts 44/46/22/0? | **sí** |
| ¿Refs directas 20? | **sí** (AST sobre la base) |
| ¿Filas 80/84 corregidas? | **sí** |
| ¿M1 intacto? | **sí** |
| ¿0 ediciones de producto/tests? | **sí** |
