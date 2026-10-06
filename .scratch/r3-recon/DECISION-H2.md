# DECISION-H2 — Contenido inicial SRD-lite (razas, clases, trasfondos)

- **Fase:** R3 · **Ticket gate:** R3-01 · **Tipo:** HUM + RIESGO
- **Estado:** PENDIENTE DE DECISIÓN HUMANA
- **Base:** `3ea02ec1ad9c9cc1b2163b1cf5da4cb4a2bbe798`
- **Modo:** RECON. Este documento **no crea catálogos**, no copia texto reglamentario y no
  elige por el usuario. Presenta opciones y criterios.

> Autoridad de la decisión: `docs/PLAN_FASES.md` (H2), `docs/BACKLOG.md:254`,
> `docs/DECISIONES_ABIERTAS.md:28`, `docs/VISION.md:43-46`, `docs/decisiones/D-VISION-02`.

---

## 1. Qué se decide

Conjunto inicial de **razas**, **clases** y **trasfondos** que R3 usará para proponer
personajes, con IDs estables que R4 pueda mapear a reglas y sin material no-SRD.

Terminología real del proyecto: el campo canónico es **`raza`** (`esquemas/ficha.py`),
no `especie`. `clase` y `trasfondo` son strings libres hoy; H2 los convierte en IDs de
catálogo validados.

---

## 2. Criterios de decisión

1. **Cobertura de casos R3.6:** debe existir al menos **un marcial** y **un lanzador**.
2. **SRD-only:** todo proviene de SRD 5.1; nada de PHB extendido, MM extendido ni módulos.
3. **Licencia documentada:** `compendio/LICENSE` debe existir antes de migrar cualquier dato.
4. **Mínimo de reglas colaterales:** cada opción añadida arrastra rasgos, competencias,
   equipo y (para lanzadores) conjuros que pertenecen a R4.
5. **Estabilidad de IDs:** R4 depende de que `clase`/`raza` sean claves estables.
6. **Carga de testing:** cada combinación exige validación de catálogo, combinación,
   required choices y equipo.
7. **Bajo riesgo de leakage a R4:** las opciones deben aportar identidad y datos base,
   no motores de reglas.
8. **Editabilidad ("la guía sugiere, no limita"):** el catálogo es una guía; el usuario
   debe poder salir del preset.

---

## 3. Opciones de tamaño del catálogo

> Los números son de **tamaño de catálogo**, no de contenido. No se listan aquí datos
> reglamentarios.

### Opción A — Mínimo funcional (2 / 2 / 2)
- Clases: 1 marcial + 1 lanzador.
- Razas: 2.
- Trasfondos: 2.
- **Ventaja:** menor coste de reglas, testing y licencia; cubre R3.6 por construcción.
- **Riesgo:** poca variedad para "la guía sugiere, no limita"; el flujo completo queda pobre.

### Opción B — Núcleo lite (4 / 4 / 4) — propuesta de referencia
- Clases: 2 marciales + 2 lanzadores (o 3+1).
- Razas: 4.
- Trasfondos: 4.
- **Ventaja:** variedad razonable con reglas acotadas; suficiente para R4.5 y para
  ejercitar el flujo completo sin inflar R3.
- **Riesgo:** más pruebas de combinación y algo más de contenido que gobernar.

### Opción C — Catálogo amplio (≥6 / ≥6 / ≥6)
- **Ventaja:** experiencia de creación rica.
- **Riesgo:** cada clase extra trae rasgos/hechizos de R4; complica licencia, validación y
  mantiene R3 haciendo trabajo de R4. Choca con YAGNI y con el gate R4 (H3/H4).

### Dimensión ortogonal — profundidad por entrada
- **C1 Identidad + datos base** (nombre, bonos de atributo si el catálogo los fija, dado de
  golpe, competencias base, equipo sugerido). R3 no calcula reglas; entrega datos.
- **C2 Identidad + mecánica completa** (rasgos activos, subclases, conjuros por nivel).
  Invasión directa de R4.

**Recomendación de forma:** opción **B** con profundidad **C1**.

---

## 4. Mínimo viable para R3.6

Lo estrictamente necesario para satisfacer "marcial, lanzador, rápido y completo":

- **Clases:** mínimo **1 marcial + 1 lanzador**. Recomendado **2 + 2** para que el flujo
  completo tenga elección real.
- **Razas:** mínimo **2** (para ejercitar una elección). Recomendado **4**.
- **Trasfondos:** mínimo **2** (vinculados a la narrativa del trasfondo Markdown de R3.4).
  Recomendado **4**.
- **Datos por entrada (C1):** id, nombre, descripción breve no reglamentaria, y los
  **datos base** que R3 necesita para rellenar una `Ficha` válida (`hp_max`, `ca`,
  `bonificador_competencia`) **sin inventar fórmulas de R4** (ver §6). Equipo inicial
  sugerido: lista de objetos.

Todo lo demás (rasgos, conjuros, subclases, progresión) queda **fuera de H2**.

---

## 5. Impacto en testing

Con el conjunto elegido, R3 deberá cubrir (ver `TEST-GAPS-R3.md`):

- IDs de catálogo válidos/ inválidos; `raza`/`clase`/`trasfondo` desconocidos.
- Combinaciones válidas y required choices.
- Caso marcial y caso lanzador (paridad rápido/completo).
- Equipo inicial persistido y referencias válidas a items.
- Asociación a campaña y selección determinista.
- Markdown de ficha/trasfondo (sin drift).
- Persistencia/reinicio e idempotencia de creación.

A mayor catálogo, estrictamente más combinaciones que probar; el testing no debe
volverse exponencial (validar por catálogo + muestreo de combinaciones, no producto
cartesiano).

---

## 6. Impacto R4

- R4-01 (18 habilidades) y R4-02 (salvaciones) necesitan que `clase` sea un **ID estable**
  para mapear competencias/salvaciones.
- R4-04 (equipo rico) interpreta mecánicamente el equipo inicial que R3 solo persiste.
- R4-07 (hechizos, H3) necesita saber qué clases son lanzadoras y con qué estadística.
- R4-08 (progresión, H4) necesita nivel/clase/xp coherentes con el catálogo.
- **Riesgo:** si H2 incluye mecánica completa, R4 queda preempted. H2 debe entregar
  identidad + datos base, no reglas.

**Frontera de HP/CA/competencia (crítica):** `Ficha` exige `hp_max`, `ca` y
`bonificador_competencia`, que R4 pretende derivar. Opciones:
(a) el catálogo aporta los **valores base** como datos (dado de golpe, CA base, bonos), y
R3 los aplica de forma determinista y documentada;
(b) R3 pide confirmación explícita de esos valores al usuario.
Se recomienda (a) si y solo si la fuente SRD-los define como **datos**, y jamás una
fórmula inventada por R3. Esta es una decisión que **requiere al usuario** (ver §10).

---

## 7. Impacto R4.5

- El slice 20–30 min exige **un personaje válido**, equipo y persistencia.
- Con 1 marcial + 1 lanzador ya se puede construir el fixture del slice.
- Un catálogo mayor no es requisito de R4.5; la opción B lo cubre de sobra.

---

## 8. Complejidad de reglas

| Opción | Complejidad R3 | Complejidad R4 inducida |
|---|---|---|
| A / C1 | baja | baja |
| B / C1 | media-baja | baja |
| C / C1 | media | media |
| cualquiera / C2 | alta | **alta (leakage)** |

La complejidad no la fija el número de entradas sino la profundidad (C1 vs C2). C1
mantiene R3 como generador; C2 lo convierte en motor.

---

## 9. Licensing / source concerns

- **Prerrequisito bloqueante:** `compendio/` está vacío y **no existe `compendio/LICENSE`**.
  `docs/decisiones/0013-licencia.md:21`, `compendio/README.md:15-19` y `AGENTS.md §15`
  prohíben migrar SRD/compendio/conjuros/monstruos hasta que exista licencia confirmada.
- Fuente local candidata: `~/Lab/Workspace/dnd5e-framework/compendio/` (lectura permitida,
  `AGENTS.md §2`), pero su uso exige primero la decisión de licencia.
- Decisión de licencia aplicable: SRD 5.1 bajo CC-BY-4.0 **o** OGL 1.0a según versión
  (mencionadas en `compendio/README.md`). Elegir una y documentarla en `compendio/LICENSE`.
- No migrar monstruos ni conjuros (eso es R4/H3); H2 Solo razas/clases/trasfondos.

---

## 10. Decisiones que requieren al usuario

1. **Licencia:** elegir CC-BY-4.0 vs OGL 1.0a para SRD 5.1 y autorizar crear
   `compendio/LICENSE`. Sin esto, R3-01 no puede empezar.
2. **Tamaño:** A (2/2/2) vs B (4/4/4) vs C (≥6).
3. **Profundidad:** C1 (identidad + datos base) vs C2 (mecánica completa). Recomendado C1.
4. **Frontera HP/CA/competencia:** ¿el catálogo aporta valores base (a) o el usuario los
   confirma (b)? Decidir explícitamente para no invadir R4.
5. **Lista nominativa exacta** de razas/clases/trasfondos (nombres e IDs), que el usuario
   confirma una vez elegidos tamaño y licencia.
6. **Alcance del lanzador en R3:** ¿solo identidad de clase, o también elección inicial de
   cantrips? Recomendado: solo identidad; conjuros = R4/H3.

---

## 11. Recomendación técnica (no vinculante, para discusión)

- Adoptar **Opción B (4/4/4)** con profundidad **C1**, condicionada a:
  - crear `compendio/LICENSE` (prerrequisito);
  - mantener IDs estables y validados por esquema;
  - que el catálogo aporte **datos base**, nunca fórmulas de R4;
  - cubrir explícitamente **1 marcial + 1 lanzador**.
- Tratar el catálogo como **guía editable**, no como límite (invariante R3.3 / VISION).
- Diferir hechizos (H3), rasgos y progresión (H4) a R4.

> Esta recomendación es técnica y queda sujeta a la decisión humana. **No se crea ningún
> catálogo en RECON.**
