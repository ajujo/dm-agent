# VERIFICACION-SOL-W2 — Revisión adversarial de implementación (R3 Wave 2)

- **Rol:** reviewer adversarial de implementación · **Modelo:** GPT-5.6 Sol (thinking high) · **Contexto:** fresco.
- **Base:** `3faa9b587a350daff346e5248fb2fd83b28d9e60` · `~/Lab/Workspace/dm-agent-r3-w2` · rama `r3-w2`.
- **Modo:** REVIEW ONLY. 0 ediciones de datos/tests, 0 staging, 0 commit. Único artefacto: este fichero.

## 0. Preflight e import provenance

| Comprobación | Resultado |
|---|---|
| `git rev-parse HEAD` | `3faa9b587a350daff346e5248fb2fd83b28d9e60` ✅ |
| branch | `r3-w2` ✅ |
| staged | 0 ✅ |
| `src/` diff vs base | 0 ✅ |
| W0 (`LICENSE`, `ATTRIBUTION.md`, `README.md`) diff | 0 ✅ |
| `PYTHONPATH=src`; `dm_agent.__file__` | `.../dm-agent-r3-w2/src/dm_agent/__init__.py` ✅ |

## 1. Verificación independiente de la fuente

Se **re-descargó** el SRD 5.2.1 oficial desde `dndbeyond.com/srd` y se comparó byte a byte
con la copia de trabajo:

| Artefacto | URL oficial | sha256 | ¿byte-idéntico? |
|---|---|---|---|
| SRD 5.2.1 **ES** | `.../srd/5.2/SP_SRD_CC_v5.2.1.pdf` | `9ecc1b98…88b5` | ✅ |
| SRD 5.2.1 **EN** (cross-check) | `.../srd/5.2/SRD_CC_v5.2.1.pdf` | `8974902d…3d87` | ✅ |

Se re-extrajo texto con `pdftotext` desde los PDF recién descargados; **no** se aceptó
`SOURCE-MAP.md` como autoridad. La fuente es la de H2 (SRD 5.2.1, no 5.1/2014/Basic Rules).

## 2. Auditoría campo a campo

### Clases

| id | campo | valor almacenado | fuente verificada | veredicto |
|---|---|---|---|---|
| fighter | nombre | Guerrero | sección «Guerrero» | ✅ |
| fighter | dado_golpe | 10 | «1d10 por nivel de guerrero» | ✅ |
| fighter | es_lanzador | false | rasgos nivel 1 sin «Lanzamiento de conjuros» | ✅ |
| fighter | equipo A | cota de malla, espadón, mangual, 8 jabalinas, paquete de explorador de mazmorras | «Equipo inicial … (A) cota de malla, espadón, mangual, 8 jabalinas, paquete… y 4 po» | ✅ (oro omitido) |
| fighter | CA | (16,0,0) | tabla Armaduras: cota de malla 16 (pesada) | ✅ |
| fighter | sugerencia | (15,14,13,8,10,12) | «Conjunto estándar por clase» → Guerrero | ✅ |
| rogue | nombre | Pícaro | sección «Pícaro» | ✅ |
| rogue | dado_golpe | 8 | «1d8 por nivel de pícaro» | ✅ |
| rogue | es_lanzador | false | rasgos nivel 1 sin lanzamiento | ✅ |
| rogue | equipo A | armadura de cuero, 2 dagas, espada corta, arco corto, 20 flechas, aljaba, herramientas de ladrón, paquete de ladrón | «Equipo inicial … (A) …» | ✅ |
| rogue | CA | (11,10,0) | cuero 11 + Des (sin tope) | ✅ |
| rogue | sugerencia | (12,15,13,14,10,8) | tabla → Pícaro | ✅ |
| cleric | nombre | Clérigo | sección «Clérigo» | ✅ |
| cleric | dado_golpe | 8 | «1d8 por nivel de clérigo» | ✅ |
| cleric | es_lanzador | true | rasgos nivel 1: «Lanzamiento de conjuros, Orden divina» | ✅ |
| cleric | equipo A | camisa de malla, escudo, maza, paquete de sacerdote, símbolo sagrado | «Equipo inicial … (A) …» | ✅ |
| cleric | CA | (13,2,2) | camisa de malla 13 + Des (máx. 2); escudo +2 | ✅ |
| cleric | sugerencia | (14,8,13,10,15,12) | tabla → Clérigo | ✅ |
| wizard | nombre | Mago | sección «Mago» | ✅ |
| wizard | dado_golpe | 6 | «1d6 por nivel de mago» | ✅ |
| wizard | es_lanzador | true | rasgos nivel 1: «Lanzamiento de conjuros, Adepto en rituales…» | ✅ |
| wizard | equipo A | 2 dagas, canalizador arcano (bastón), libro de conjuros, paquete de erudito, túnica | «Equipo inicial … (A) …» | ✅ |
| wizard | CA | (10,10,0) | «CA base = 10 + el modificador por Destreza» | ✅ |
| wizard | sugerencia | (8,12,13,15,14,10) | tabla → Mago | ✅ |

Equipo: `cantidad` y ausencia de moneda verificadas ítem a ítem contra el texto fuente.
Dado de golpe verificado contra la frase literal «1dN por nivel de <clase>».

### Especies / trasfondos

| categoría | id | `nombre` | ¿en SRD 5.2.1 ES? |
|---|---|---|---|
| especie | human | Humano | ✅ (sección Especies) |
| especie | dwarf | Enano | ✅ |
| especie | elf | Elfo | ✅ |
| especie | halfling | Mediano | ✅ |
| trasfondo | acolyte | Acólito | ✅ (Descripciones de trasfondos) |
| trasfondo | criminal | Criminal | ✅ |
| trasfondo | sage | Erudito | ✅ (`Sabio` aparece 0 veces en el SRD ES) |
| trasfondo | soldier | Soldado | ✅ |

`descripcion`: resúmenes de presentación del proyecto, concisos, sin mecánica ni lore
ajenos. Sin competencias/dotes/equipo operativo. `es_lanzador` = identidad, sin conjuros.
Sin datos de conjuros ni huecos.

## 3. Adjudicaciones primarias

### R3-W2-A1 — Opción de equipo A

**Decisión: implementación determinista autorizada, NO adjudicación de diseño.**

- El plan W2 Task 4 exige materializar `paquete_creacion` con el equipo inicial.
- Las opciones **B** (y **C** en guerrero) son **exclusivamente moneda**
  (110/55/100/155 po). R3 **no modela economía** (R4-05) y el esquema W1 no tiene campo de
  oro: la única opción representable es **A**. Por tanto A no descarta contenido alternativo
  de items; descarta una cantidad de oro fuera de alcance.
- La opción A existe en el SRD para las cuatro clases y se materializa **exactamente** como
  la fuente la enuncia (salvo la moneda).
- Verdict: **AUTHORIZED** (detalle de implementación, no decisión de diseño).

### R3-W2-A2 — `tope_destreza=10` para «sin tope»

**Decisión: B) LOW — representación autorizada y documentada; no es un sentinel oculto ni
un Moderate.**

- El esquema W1 (congelado en W1, `int ge=0`) y la fórmula del plan
  (`ca = ca_base_equipo + min(mod(destreza), tope_destreza) + escudo`) exigen un entero.
- `Atributos` (congelado en `ficha.py`) limita Des a **1–30** ⇒ modificador máximo **+10**.
  `min(mod, 10)` es **observacionalmente idéntico** a `mod` para todo personaje R3 legal.
- La documentación lo declara explícitamente (`clases.json` comentario en test, `SOURCE-MAP`
  §4, `W2-CONTRACT` §5): el hecho fuente es «sin tope»; `10` es la codificación de dominio.
- Representar «sin tope» como `None` requeriría cambiar el esquema W1 congelado (fuera de
  W2). No es un sentinel oculto.
- Verdict: **LOW** (opción B), no Moderate.

### R3-W2-A3 — Tuplas de atributos

**Decisión: SOUND.** Verificadas contra la tabla «Conjunto estándar por clase» del SRD 5.2.1
ES, columnas `Fue | Des | Con | Int | Sab | Car`:

| clase | fuente | almacenado | orden |
|---|---|---|---|
| Guerrero | 15,14,13,8,10,12 | (15,14,13,8,10,12) | Fue,Des,Con,Int,Sab,Car ✅ |
| Clérigo | 14,8,13,10,15,12 | (14,8,13,10,15,12) | ✅ |
| Mago | 8,12,13,15,14,10 | (8,12,13,15,14,10) | ✅ |
| Pícaro | 12,15,13,14,10,8 | (12,15,13,14,10,8) | ✅ |

El mapeo numérico a `Atributos` respeta el orden de campos. Sin desplazamiento de columnas.

## 4. Resto de comprobaciones

| # | Punto | Resultado |
|---|---|---|
| 2 | W0/W1 preservados | `src/` diff 0; W0 diff 0; W1 sin cambios ✅ |
| 8 | Omisión de moneda | Autorizada: R3 no modela economía (R4-05). No hay hecho obligatorio omitido salvo el oro, fuera de R3 ✅ |
| 9 | IDs de objeto | Slugs estables, únicos en cada paquete; sin registro global de items ✅ |
| 10-13 | Datos de armadura / escudo / tope | cota de malla 16, cuero 11+Des, camisa de malla 13+Des máx.2, escudo +2, sin armadura 10+Des ✅ (verificados en tabla Armaduras) |
| 14 | Cota de malla sin Destreza | Valor `tope=0` es la única codificación de «sin Destreza» en el esquema. Bajo `min(mod,0)` con mod negativo NO da cero contribución (ver L-1) |
| 18 | Metadata de fuente | Única en `clases.json`; `especies.json`/`trasfondos.json` sin `fuente` ✅ |
| 19 | Versión/licencia | `srd_5.2.1` / `5.2.1` / `CC-BY-4.0` / `es` ✅ |
| 20 | Sin no-H2 | `paladin` ausente (y ninguna otra clase fuera de H2) ✅ |
| 21 | Valores factuales | mutantes m3/m4/m8 tumban tests de valor, no de forma ✅ |
| 22 | Descripciones | presentes, concisas, sin mecánica ✅ |
| 23 | Fuga de conjuros | 0 contenido operativo (solo item «Libro de conjuros»/«Canalizador arcano» del paquete) ✅ |
| 24 | Fuga de competencias | 0 operativas (trasfondos sin skills/feats) ✅ |
| 25 | Lógica de creación | 0 (sin HP/CA/proficiencia calculados) ✅ |
| 26 | Ficha | 0 cambios ✅ |
| 27 | R2 | W2 no añade acoplamiento ✅ |
| 28 | Calidad de test | set equality exacta; valores fuente fijados; sin `parametrize`/`xfail`/`skip` ✅ |
| 30-31 | SOURCE-MAP | cada dato mecánico tiene localizador; 0 hechos sin fuente ✅ |
| 32 | Formato W1 | tres ficheros; partial-set fail-closed verificado ✅ |
| 36 | G1 | W2 cierra el tramo contenido/materialización; no reclama Ficha/creación ✅ |

## 5. Sensibilidad reproducida (copias `/tmp/w2-review-sens`, frescas)

Control `base`: **15 passed**. Mutantes rehechos de forma independiente:

| Mutante | Cambio | Resultado |
|---|---|---|
| m1 | quitar `cleric` | **7 failed** |
| m2 | añadir `paladin` | **2 failed** |
| m3 | `fighter.dado_golpe` 10→12 | **1 failed** (`test_dado_golpe_source_backed`) |
| m4 | `rogue` daga 2→1 | **1 failed** (`test_equipo_inicial_source_backed`) |
| m5 | `fuente` por entrada | **15 failed** (schema) |
| m6 | `competencias` por entrada | **15 failed** (schema) |
| m7 | `fuente.version` 5.2.1→5.2.0 | **1 failed** |
| m8 | `cleric.ca_base_equipo` 13→12 | **1 failed** (`test_paquete_ca_source_backed`) |

Además: partial-set (borrar `trasfondos.json`) ⇒ `ErrorCatalogo` (fail-closed) ✅.

## 6. Corridas y calidad (provenance `PYTHONPATH=src`)

| Suite | Resultado |
|---|---|
| W0 | **3 passed** |
| W1 | **38 passed** |
| W2 focal | **15 passed** |
| R2-W0/W1 | **64 passed** |
| Full | **3752 passed** (0:04:53) |

| Gate | Resultado |
|---|---|
| `ruff check src tests scripts` | ✅ |
| `ruff format --check src tests scripts` | ✅ 331 files |
| `mypy src/dm_agent` | ✅ 102 files |
| `check_perfil` | ✅ |
| `check_linea_base` | ✅ |

## 7. Hallazgos

**0 Critical. 0 Moderate.**

LOW (no bloqueantes):

- **L-1 (LOW) · Semántica de `tope_destreza=0` en armadura pesada.** Bajo la fórmula del
  plan `min(mod(destreza), tope)`, `tope=0` da `min(mod, 0)`: para mod negativo (Des < 10)
  la contribución es negativa, no cero. La cota de malla debe dar CA 16 **sin** Des. W2 no
  puede codificar «sin Des» de otra forma con el esquema congelado (`int`), así que el valor
  es el único representable; el fallo latente pertenece a la fórmula de **W4**, que debe
  definir el caso pesado (p. ej. `max(0, min(mod, tope))` o tratamiento explícito). No es
  error de los datos de W2.
- **L-2 (LOW) · Codificación «sin tope» = 10.** Documentada y observacionalmente exacta en el
  dominio R3 (Des ≤ 30 ⇒ mod ≤ +10); estructuralmente es un tope. `None` requeriría cambiar
  el esquema W1 congelado.
- **L-3 (LOW) · Descripciones de proyecto.** Resúmenes no verbatim, concisos, sin mecánica.
  Documentado en SOURCE-MAP.
- **L-4 (LOW) · `equipado` y omisión de moneda.** Decisiones de implementación documentadas;
  la moneda queda fuera de R3 (R4-05).

## 8. Tabla de cierre

| Punto | Veredicto |
|---|---|
| IMPORT SOURCE | `.../dm-agent-r3-w2/src/dm_agent/__init__.py` |
| BASE | **PASS** |
| OFFICIAL SOURCE | **VERIFIED** (re-descargado, byte-idéntico) |
| SOURCE MAP | **COMPLETE** |
| H2 SET | **EXACT** (4+4+4; `paladin` ausente) |
| CLASS DATA | **SOUND** |
| HIT DICE | **SOUND** {fighter:10, rogue:8, cleric:8, wizard:6} |
| CASTER FLAGS | **SOUND** {false,false,true,true} |
| R3-W2-A1 | **AUTHORIZED** (opción A; B/C son moneda no representable) |
| EQUIPMENT | **SOUND** |
| R3-W2-A2 | **LOW/B** (representación documentada de «sin tope») |
| DEX CAP | **SOUND** con L-1 (armadura pesada + mod negativo → W4) |
| R3-W2-A3 | **SOUND** (tuplas y orden verificados) |
| ATTRIBUTE SUGGESTIONS | **SOUND** |
| SPECIES | **SOUND** |
| BACKGROUNDS | **SOUND** |
| SOURCE META | **SINGLETON** |
| NON-H2 | **0** |
| COMPETENCIES | **R4-01** |
| SPELLS | **R4/H3** |
| CREATION LOGIC | **0** |
| FICHA | **UNCHANGED** |
| R2 COUPLING | **0** |
| G1 W2 | **CLOSED** (contenido/materialización) |
| W0 | **3** |
| W1 | **38** |
| W2 | **15** |
| R2 REGRESSION | **64** |
| FULL | **3752** |
| QUALITY | **GREEN** |
| SOURCE FACTS GUESSED | **0** |
| STAGED | **0** |

## 9. Veredicto

**R3-W2 SOL REVIEW — APPROVED**

- **0 Critical**
- **0 Moderate**
- **W2: H2 CATALOG CONTENT — CLOSED**
- **H2: 4 + 4 + 4 EXACT**
- **SOURCE: SRD 5.2.1 VERIFIED** (re-descargado, byte-idéntico)
- **R3-W2-A1:** opción A autorizada (B/C son moneda no representable en R3).
- **EQUIPMENT PACKAGE: SOUND**
- **R3-W2-A2:** LOW/B — «sin tope» codificado como `10`, documentado, observacionalmente
  exacto en el dominio R3; requiere esquema W1 congelado.
- **DEX CAP REPRESENTATION: SOUND** (con L-1 para armadura pesada, de W4).
- **R3-W2-A3:** tuplas y orden verificados contra la tabla fuente.
- **ATTRIBUTE SUGGESTIONS: SOUND**
- **SOURCE FACTS GUESSED: 0**
- **FICHA: UNCHANGED**
- **R3/R4: SEPARATED**
- **G1: CONTENT PORTION CLOSED**
- **FOCAL: 15 · FULL: 3752**
- **QUALITY: GREEN**

READY TO COMMIT R3-W2.

NO corrections made.

Y PARA.
