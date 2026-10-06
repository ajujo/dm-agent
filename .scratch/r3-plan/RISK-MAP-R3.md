# RISK-MAP-R3 — Mitigación de riesgos (corregido tras Sol)

- **Base:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`
- Fuente: `RECON-R3.md §25` (12 riesgos) + F-1…F-11.

| # | Riesgo | Mitigación en el plan | Wave | Verificación |
|---|---|---|---|---|
| R1 | Doble fuente de verdad (JSON vs MD) | `historia` canónica en `Ficha`; `.md` derivado/regenerable; **F-1** además cierra la doble verdad ID↔display con validación canónica compartida | W3, W8 | `test_personaje_identidad.py`, `test_personaje_markdown.py` |
| R2 | Leakage de R4 (HP/CA/hechizos/competencias) | `competencias` fuera (F-2); CA solo con aritmética SRD del paquete inicial (F-8); sin daño/slots/economía; caster solo identidad (R3-A5) | W3, W4 | `test_personaje_creacion.py`, `test_conformance_r3.py` |
| R3 | Licencia de catálogo | `compendio/LICENSE` + `ATTRIBUTION.md` + **`Catalogo.fuente` única** (F-6); test negativo de IDs no aprobados | W0, W2 | `test_catalogo_licencia.py`, `test_catalogo_contenido.py` |
| R4 | Fórmulas de reglas hardcodeadas en R3 | Tabla de valores iniciales explícita; CA/SRD documentada; R4 recalcula (F-8) | W4 | `test_personaje_creacion.py::test_procedencia_trazable` |
| R5 | Ambigüedad de cardinalidad | Freeze N fichas, ≤1 activa; sin party manager; selección explícita por COMMIT (F-3) | W7 | `test_seleccion_personaje.py` |
| R6 | Markdown drift | Renderer único + detección de divergencia + regeneración idempotente | W8 | `test_personaje_markdown.py` |
| R7 | Creación no idempotente | `personaje_id` determinista + colisión tipada (F-7); R0-03 dedupe; sin sufijo aleatorio | W4, W6 | `test_personaje_creacion.py`, `test_tools_personaje.py` |
| R8 | Persistencia parcial de personaje | Borrador no publicado; solo confirmación llama a `MutadorFicha` (R0-03) | W4, W6 | `test_tools_personaje.py::test_crear_no_parcial` |
| R9 | Crash durante creación/selección | R0-03 (pending/huella/dedupe) + R1-05 COMMIT; ningún writer nuevo | W6, W7 | `test_seleccion_personaje.py` (interrupción), `test_tools_personaje.py` |
| R10 | Ambigüedad binding personaje/sesión | Asociación por carpeta validada por `binding_campana`; selección por `personaje_activo_id` en COMMIT | W6, W7 | `test_tools_personaje.py::test_asociacion_campana`, `test_seleccion_personaje.py` |
| R11 | IDs de catálogo inestables | IDs ASCII fijados por H2; validador de catálogo; test de conjunto exacto | W1, W2 | `test_catalogo_contenido.py` |
| R12 | `competencias` inerte (B-1) | **No se toca en R3**; B-1 queda íntegro en R4-01 (F-2) | — (R4-01) | `BUG-BOUNDARY-R3-R4.md`; `test_ficha_rechaza_competencias` |

## Riesgos nuevos introducidos por la corrección

| # | Riesgo | Mitigación | Wave |
|---|---|---|---|
| N1 | Extensión de R1-05 para selección (touch `commit.py`/`coordinador.py`/`validador_u.py`) | Contrato acotado en `ACTIVE-CHARACTER-CONTRACT-R3.md`; transporte por parámetro como `combate_activo_personaje`; recovery R1-05; sin writer nuevo | W7 |
| N2 | `ficha.guardar`/`ficha.actualizar` cargando catálogo cambia su comportamiento | Validación solo cuando hay `*_id`; legacy sin ID intacto; catálogo ruta por defecto con error tipado | W3 |
| N3 | `personaje_id` derivado colisiona en campañas grandes | Colisión tipada que exige id explícito; sin regeneración silenciosa | W4, W6 |

## Riesgos sin cierre total (Open Questions)

- **O-1** Métodos SRD de atributos (standard array/point buy/dados): R3 acota a seis valores
  validados + `sugerencia_atributos`; point-buy sería decisión humana adicional.
- **O-2** Aceptación de la extensión de R1-05 en W7. Alternativa mínima si el cierre Sol la
  rechaza: restringir R3 a un personaje por campaña (rechazo del segundo) y diferir N>1.
