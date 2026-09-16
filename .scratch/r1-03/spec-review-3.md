# REVISIÓN DE ESPECIFICACIÓN — R1-03, SPEC v3 — RONDA 3

**Objeto:** `doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md` (v3, ~1466 líneas, SIN implementar).
**HEAD:** `5b57df1` en `main`, árbol limpio. **Rol:** reviewer de especificación (read-only; no ejecuté tests/lint).
**Evidencia:** lectura del spec completo + sondas `grep`/AST en `/tmp` sobre el árbol de HEAD.

## Veredicto: **CHANGES REQUIRED**

La corrección central del encargo (**F-1′**) está sustantivamente aplicada en §13.1: ningún paso
1a-6 deja verde la suite, el primer HEAD verde es el del paso 7, y los dos caminos de integración
están escritos. Pero quedan **tres residuos**, dos de ellos del mismo género que esta ronda fue
contratada para cazar: una afirmación falsamente anclada ("dice X, el comando da Y, X≠Y"). Uno
afecta a la reparación de F-1′. Por la regla del encargo ("cualquier autoafirmación falsa es
hallazgo; si es sobre F-1/F-1′ es BLOCKING"), **F-B es BLOCKING** y F-A/F-C son cambios obligados.

---

## (1) Verificación de las 18 correcciones (¿el cambio está en el CUERPO, no solo en la errata?)

Aplicadas y verificadas contra el código del árbol (no solo autoafirmadas en la tabla de erratas):

- **F-1′ (núcleo)** — §13.1 (líneas 1316, 1337, 1342) + tabla de pasos (1286–1300) + segunda tabla
  (1144) afirman de forma consistente: HEADs 1a-6 rojos, primer HEAD verde = paso 7, T-A-13 verdea
  en el 7. **APLICADA** (con residuo F-B sobre la retirada del principio falso).
- **F-2′** — banco de tools = 15 casos; suma en dos formas (por ids 1+1+18+1=21; por banco 4+2+15=21),
  líneas 51, 1123, 1125, 1078. Consistente. **APLICADA.**
- **F-4′ (D-9 libre)** — ranuras D-1..D-8 usadas y D-9 libre dentro de ADR-0009; `ls docs/decisiones/`
  confirma que 0010-0012/0014-0016 no existen como ficheros. **APLICADA** (sobre ranuras internas de
  ADR-0009, distinto del recuento de ficheros → ver F-C).
- **F-5′** — constructores de §6 con `*, id=None, tool=None` (líneas 722–723) casan con el negro de
  T-A-20 (1112) y con `crear_evento(tipo, *, id=None, **kwargs)` real (`esquemas/evento.py:43-45`).
  **APLICADA** (arregla la incoherencia firma-vs-negro de v2).
- **F-6′** — lista de 16 módulos + 5 ficheros de test; recuento T-A = 21 consistente (1123/1125). **APLICADA.**
- **F-7′** — 10 citas de línea re-ancladas: `_gate_log` 227–242, anclas de `ficha.py` (nota 172–173,
  `ruta_relativa` 175–178, `_ToolFichaBase.__init__` 84–90, `crear_tools_ficha` 306–310), `agente.py`,
  aguja `http_client`. Verificadas por lectura. **APLICADA.**
- **F-8′ (§0 canon)** — `docs/BACKLOG.md:215` y `docs/PLAN_FASES.md:173` existen y citan las cinco
  tools. **APLICADA.**
- **F-9′ (avisos unificado)** — `ResultadoHerramienta` sí trae `avisos` (`herramientas/base.py:25`);
  §5.3 y T-A-16/T-A-11 reescritos para usar `avisos`. **APLICADA.**
- **C-2 (docstrings AST)** — verificado por AST: las 3 ocurrencias de `activo.json`/`indice.json` son
  docstrings, ninguna literal de cadena ejecutable. **APLICADA.**
- **C-3 (AST de llamadas)** — verificado por AST: exactamente **1** llamada a `es_transicion_legal` en
  `estado/transicion.py:811`; desglose del grep 4/2/1 = 7 líneas confirmado. **APLICADA.**
- **C-8 (sha256sum)** — línea 1379 retira «copiado aquí corregido», usa `sha256sum`. **APLICADA.**
- **E-2 (0 ocurrencias «aventura»)** — `grep -in aventura seleccion_tools.py` → 0, verificado. **APLICADA.**
- **M-2 (:727/:728)** — línea 325 corrige: `:728` = `return None`, `:727` = `return frozenset()`. **APLICADA.**
- **M-3 (seis familias `transiciones=`)** — línea 272 dice «seis»; seis líneas de cableado. **APLICADA.**

NO aplicada correctamente:
- **F-3′** → **F-A** (recuento `seleccion |=` = 15 es falso; real 16, y el comando de reproducción da 104).

---

## Per-clause status

```
spec-condition: "hay ... 15 ramas acumulativas `seleccion |=`" (errata F-3′, línea 52; cuerpo §1.7 línea 339)
code-condition: AST AugAssign `seleccion |=` = 16; `grep -cF "seleccion |="` = 16; el comando citado por el
                propio spec `grep -c "seleccion \|="` = 104. Nunca 15.
spec-condition: "se retira el principio falso «cada banco importa solo capas que ya existen»" (errata F-1′, línea 50)
code-condition: §11.0:1093 conserva el principio re-anchado a «el paso en que el banco entra en el árbol»,
                refutado por §11.0:1144 en la misma sección («este banco SÍ importa un módulo inexistente»).
spec-condition: "Contado, no supuesto: 13 entradas de ADR más 9 de D-VISION y el README" (línea 1241)
code-condition: `ls docs/decisiones/` = 12 ADR numerados (0001-0009, 0013, 0017, 0018), 9 D-VISION, 1 README.
```

---

## Hallazgos

**F-A — BLOCKING-ADYACENT (cambio obligado): afirmación falsamente anclada. El recuento de ramas
`seleccion |=` es 16, no 15, y el comando que el propio spec da para reproducirlo da 104.**
- Errata F-3′ (línea 52): «hay 14 `_PALABRAS_*`, 16 conjuntos `TOOLS_*` y **15** ramas `seleccion |=`»,
  con verificación autoafirmada `grep -c "seleccion \|="` → 15.
- Cuerpo §1.7 (línea 339): «(Contado: 14 `_PALABRAS_*`, **16** conjuntos `TOOLS_*` y **15** ramas
  acumulativas `seleccion |=`...)».
- Medido: 14 y 16 son **correctos** (verificados); pero el recuento real de `seleccion |=` es **16**
  (AST: 16 nodos `AugAssign` sobre `seleccion`; `grep -cF "seleccion |="` = 16). Y el comando literal
  que el spec ofrece como prueba, `grep -c "seleccion \|="`, en BRE interpreta `\|` como **alternancia**
  («seleccion» O «=») y devuelve **104**. Ninguna lectura produce 15.
- Es exactamente la enfermedad F-1/F-1′ que esta ronda caza: el documento autoafirma una verificación
  empírica cuyo comando no produce el número afirmado. Los vecinos 14 y 16 casan; solo el 15 no.
- Reparación: cambiar 15→16 en línea 52 y 339, y arreglar el comando de reproducción (usar
  `grep -cF "seleccion |="` → 16, o recuento AST).
- touched-files: doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md
- touched-resources: none

**F-B — BLOCKING (residuo de F-1′): la retirada del «principio falso» que la errata de F-1′ afirma NO
se ejecutó; sobrevive re-anchado y en contradicción interna.**
- Errata F-1′ (línea 50) autoafirma: «§11.0 re-rotulado como proceso vs banco, y **se retira el
  principio falso** "cada banco importa solo capas que ya existen"».
- Pero §11.0 línea **1093** todavía lo afirma, solo re-anchado: «Los imports de los bancos son a nivel
  de módulo, sin perezas: con tres bancos, **cada import apunta a una capa que ya existe en el paso en
  que el banco entra en el árbol**.»
- Eso es **falso** para el banco de tools: la tabla de la propia §11.0 (línea **1078**) dice que
  `tests/test_aventura_tools.py` **entra en el árbol en el paso 1a**, y su import
  `dm_agent.herramientas.aventura` no existe hasta el paso 4.
- Y lo refuta textualmente la segunda tabla de la MISMA sección (línea **1144**): «este banco **sí**
  importa un módulo inexistente, y por eso el proceso sale rojo desde 1a hasta el paso 3».
- Por tanto 1093 contradice a 1144 en una sola sección, y la autoafirmación de retirada (línea 50) es
  incumplida. Es el patrón F3-1 («la errata afirma el cambio y no se aplicó») sobre el F-1′ → BLOCKING.
- Reparación: eliminar o invertir 1093 (p. ej. «los imports son a nivel de módulo, sin perezas; el
  banco de tools **sí** importa una capa que aún no existe en su paso de entrada, y por eso el proceso
  es rojo desde 1a — ver nota de proceso vs banco»).
- touched-files: doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md
- touched-resources: none

**F-C — cambio obligado: recuento de ficheros ADR falso (13 vs 12).**
- §13 (línea 1241): «Contado, no supuesto: **13** entradas de ADR más 9 de D-VISION y el README.»
- Medido: `docs/decisiones/` contiene **12** ADR numerados (0001–0009, 0013, 0017, 0018), 9 D-VISION y
  1 README. Los «9 de D-VISION y el README» casan; el «13 entradas de ADR» no: son 12. El total real es
  22 ficheros, no 23. Resulta agravado por el prefijo «Contado, no supuesto».
- (Nota: esto es distinto de F-4′, que habla de ranuras de decisión D-1..D-9 *dentro* de ADR-0009, que
  sí está bien. Aquí el error es el número de *ficheros* de ADR.)
- Reparación: 13→12 en línea 1241 (y si el script `hacer_esquema_documento.py` filtra ficheros,
  documentar el filtro que produce 12).
- touched-files: doc/specs/2026-09-15-r1-03-biblioteca-aventura-tools.md
- touched-resources: none

---

## Cobertura y confianza

- Spec leído entero y agotado (1466 líneas, hasta §17); revisores 1 y 2 leídos enteros. No quedó
  sección sin leer.
- No ejecuté tests/lint/mypy (fuera de rol). Todas las mediciones fueron `grep`/AST sobre el árbol de
  HEAD en copia/árbol limpio.

Confidence: **high** (F-A, F-B), **high** (F-C — recuento de ficheros comprobado directamente).

## Acceptance / structured verdict

```
Verdict: CHANGES REQUIRED
Blocking: F-B (retirada de principio falso de F-1′ no ejecutada; contradicción 1093↔1144)
Required changes: F-A (recuento seleccion|= 15→16 y comando de reproducción), F-C (13→12 entradas ADR)
Verified-applied (de las 18): F-1′(núcleo), F-2′, F-4′, F-5′, F-6′, F-7′, F-8′, F-9′, C-2, C-3, C-8, E-2, M-2, M-3
NOT applied correctly: F-3′ (→ F-A)
Residual on F-1′ remediation: F-B
```

Parallel-safe: F-A,F-B,F-C conflicts (los tres editan el mismo fichero de spec; edición secuencial)
