# 1. Raw verdict

RED — RECHAZADO. Hay 3 hallazgos CRITICAL y 1 MODERATE. La suite verde no demuestra cierre normativo: el mismo parámetro `capacidad` puede venir del payload externo, el binding hace fail-open sin autoridad y la pertenencia de aventura admite traversal; además W8b no registra productivamente `turno.confirmar` pese a que su sección de ownership lo exige.

# 2. HEAD/status

- `git rev-parse HEAD`: `a9588b1c8ead3925a1a421d47ba4a628fc302aef` (exacto).
- Staging: vacío (`git diff --cached --stat` sin salida).
- `git diff --check`: limpio.
- Diff tracked: 7 rutas, 142 inserciones/38 borrados.
- Producto W8b: `src/dm_agent/herramientas/base.py`, `registro.py`, `turno.py`; nuevo `src/dm_agent/nucleo/binding_campana.py`.
- Tests W8b: nuevos `tests/test_capacidad_internal.py`, `tests/test_binding_campana.py`; modificación de `tests/test_turno_confirmar_no_expuesta.py` y adaptación W8b de `tests/test_auditoria_dialecto_schema.py`.
- Dobles/regresión afectados por el nuevo dispatch: `tests/test_cli.py`, `tests/test_agent_tool_robustness.py`.
- Baseline: `tests/test_r1_05_baseline.py` sin cambios.
- Evidencia W8b preexistente: `.scratch/r1-05-impl/w8b/MAPA-NORMATIVO-W8b.md` y `VERIFICACION-W8b-CAPABILITY-BINDING-GATE.md`; no se modificó.
- Preexisting-foreign, agrupado exhaustivamente por prefijo/ruta: `.claude/**`, `.qwen/**`, `.scratch/r0-04/**`, `.scratch/r0-baseline/**`, `.scratch/r1-02/**`, `.scratch/r1-03/**`, `.scratch/r1-04-recon/**`, `.scratch/r1-05-impl/w4/**`, `.scratch/r1-05-impl/w5/**`, `.scratch/r1-05-recon/**`, `.scratch/r1-recon/**`, `.scratch/recon-campaign-selection.md`, `.scratch/recon-persistence-context.md`, `context.md`, los tres planes históricos untracked bajo `doc/plans/` (2026-09-06, 2026-09-09, 2026-09-14), `gauntlet-overrides.md`, `review-spec.md`, `review-standards.md` y `scripts/_regreso/diferencial.py.bak-unicode`. No son delta W8b.
- Único fichero creado por esta revisión: el presente informe.

# 3. Current scope

El delta sí se limita materialmente a capacidad, gate, binding y tests. No hay diff en W9/main-loop/startup ni en productores/coordinador. El problema no es scope creep sino que la entrega del gate/binding está incompleta y permite bypasses.

# 4. W8b/W9 ownership

La autoridad aplicable es la sección específica W8b del PLAN: líneas 1056-1062 dicen «Aquí, y sólo aquí, se registra/expone `turno.confirmar`»; líneas 1109-1115 repiten que se registra por primera vez y que el rollback retira el registro. NK11.8, líneas 3937-3951, exige una tool **registrada**, vía normal del registro, INTERNAL e invisible externamente. La frase de W9 en líneas 1121-1124 que vuelve a decir «registrar» es una contradicción residual del plan, pero no desplaza el ownership explícito, repetido y acompañado de rollback de W8b.

Respuesta expresa: **¿Es correcta la afirmación del implementer de que el registro productivo de turno.confirmar pertenece a W9? NO.** Citas: kernel NK11.8 `:3937-3951`; PLAN W8b `:1056-1062`, `:1109-1115`; el producto omite el registro en `src/dm_agent/nucleo/bucle.py:144-172`.

# 5. turno.confirmar adjudication

W8b tiene que registrar productivamente `turno.confirmar`, ya marcada `INTERNAL`, en el registro real. Hoy sólo los tests fabrican un registro aislado y llaman `registro.registrar(tool)` (`tests/test_capacidad_internal.py:303-320`); el registro productivo de `_crear_registro` termina sin ella (`bucle.py:144-172`). Peor, `tests/test_turno_confirmar_no_expuesta.py:32-39` exige activamente que no esté registrada, confundiendo «no registrada» con «registrada pero no expuesta».

Respuesta expresa: **¿W8b sigue siendo bisectable sin ese registro productivo? NO.** La suite es ejecutable y verde, pero el commit aislado no satisface su estado normativo. El gate genérico funciona cuando se registra manualmente, pero no está completo en aislamiento: además acepta elevación externa a INTERNAL (hallazgo C-W8B-01).

# 6. Capability model

- `CAPACIDAD_PUBLIC`, `CAPACIDAD_INTERNAL` (capacidad declarada) y `CAPACIDAD_EXTERNAL` (capacidad solicitada) están separados en `base.py:19-39`.
- `capacidad` no se añadió al `Herramienta Protocol` (`base.py:51-61`), conforme a NK11.1 `:3293-3295`; no hay `AttributeError` y `mypy` pasa.
- `TurnoConfirmar.capacidad == INTERNAL` (`turno.py:65-68`).
- Lookup es exacto por nombre interno o API (`registro.py:135-143`); typo y variación de mayúsculas fallan cerrados.
- Defecto crítico: la autorización INTERNAL no identifica al llamador confiable; es un string aportable por el mismo diccionario externo.

# 7. Default PUBLIC

Conforme: `capacidad_de(h)` usa `getattr(..., PUBLIC)` (`base.py:31-39`) y NK11.1 lo ordena expresamente (`kernel:3293-3295`). No se penaliza el riesgo futuro del default porque es la compatibilidad normativa elegida.

# 8. Tool inventory

Inventario runtime real de `_crear_registro`: 61 tools, todas con capacidad efectiva PUBLIC; 0 INTERNAL productivas. Por familias/nombres:

- dados: `dados.tirar`.
- ficha: `leer`, `guardar`, `validar`, `actualizar`, `listar`.
- hp_xp: `aplicar_daño`, `aplicar_curacion`, `otorgar_xp`, `consultar_estado_vital`, `tirar_salvacion_muerte`, `estabilizar_personaje`, `aplicar_descanso`.
- inventario: `listar`, `añadir`, `quitar`, `equipar`, `desequipar`, `usar_consumible_curacion`.
- condiciones: `aplicar_condicion`, `retirar_condicion`, `listar_condiciones`.
- narrativa: `registrar`, `reciente`; resumen: `entradas`, `texto`; sesión: `cerrar`, `cerrar_texto`.
- entidad: `guardar_pnj/listar_pnj`, `guardar_lugar/listar_lugares`, `guardar_pista/listar_pistas`, `guardar_objetivo/listar_objetivos`, `guardar_frente/listar_frentes`.
- combate: `iniciar`, `estado`, `añadir_enemigo`, `daño_enemigo`, `terminar`, `tirar_iniciativa`, `turno_actual`, `avanzar_turno`, `atacar_enemigo`, `atacar_personaje`, `registrar_accion_turno`, `proponer_reaccion`, `resolver_reaccion`, `listar_reacciones`.
- aventura: `crear`, `listar`, `seleccionar`, `pausar`, `archivar`.
- `consecuencia.resolver_caida`, `exploracion.resolver_accion`, `exploracion.tirada_habilidad`, `escena.transicionar`.

Los 61 tienen schema `type/properties/required`; 58 declaran además `additionalProperties`; consecuencia y dos exploración no. La tool registrable adicional `turno.confirmar` tiene nombre API `turno_confirmar`, capacidad INTERNAL y schema `type/properties/required` (`turno.py:47-68`), pero falta del inventario productivo. No hay capacidades indeterminadas.

# 9. External schemas

Sonda runtime: `PUBLIC_REGISTRY_SET=61`, `INTERNAL_REGISTRY_SET=0`, `EXTERNAL_SCHEMA_SET=61`; `EXTERNAL == PUBLIC` y `EXTERNAL ∩ INTERNAL == ∅`. La igualdad actual es parcialmente vacua porque la única INTERNAL normativa no está registrada. Al añadirla a un registro aislado, queda fuera de schemas.

# 10. INTERNAL filtering

El filtro se hace por la capacidad de la tool, no por blacklist de nombre (`registro.py:210-215`). Funciona para una INTERNAL registrada. No basta para aprobar porque falta registro real y hay elevación por payload.

# 11. Aliases

Nombre API e interno pasan por el mismo objeto y ambos rechazan INTERNAL bajo el default EXTERNAL (`registro.py:188-204`; tests `test_capacidad_internal.py:139-151,311-320`). Typos/case no tienen fuzzy fallback. Sin embargo el bypass M9 no depende del alias: cualquiera de los dos nombres acepta `capacidad="INTERNAL"` desde el payload.

# 12. Collisions

`registrar` deriva el nombre API y rechaza duplicados, incluyendo el caso API de una tool vs nombre interno de otra que deriva al mismo API (`registro.py:105-119`). No hay shadowing silencioso.

# 13. Legacy dispatch

`dispatch` permanece sin validación de schema y sin gate externo (`registro.py:153-165`); conserva kwargs internos como `_hp_antes` (test focal pasa). No añade schemas ni aliases. Esto preserva compatibilidad, pero NK11.8 requiere que el commit programático termine pasando por el registro normal; hoy el coordinador sigue haciendo import/instancia/`ejecutar` directo.

# 14. dispatch_api order

Implementación: lookup (`:192`) → capacidad (`:193-197`) → validador W8a (`:198-200`) → binding (`:201-203`) → `dispatch`, que llama `disponible` y luego `ejecutar` (`:204`, `:161-165`). Coincide con JOIN-FASE-0 NK11.1 `:3286-3291` y su pseudocódigo `:3297-3304`. En rechazos realmente detectados no llega a ejecutar. Los hallazgos críticos convierten dos entradas que deberían rechazarse en ACCEPT.

# 15. Validator reuse

Conforme: `dispatch_api` llama directamente a `validar_argumentos_herramienta` (`registro.py:198`); `validacion_schema.py` es byte-idéntico a HEAD/W8a (SHA-256 `059c012f61ff232db62baa89b7bfad30de54068c6286806f65c592c2d3a48994`). La búsqueda de keywords no halló una segunda implementación W8b.

# 16. Schema equivalence

Los gates W8a (51 tests) cubren missing required, tipos, bool/integer, enum, extra property, nested, arrays/items y bounds. La equivalencia del seam y dispatch usa el mismo objeto `h`; pasó. Diferencias posteriores de binding/precondición no se confundieron con veredicto de schema.

# 17. Test doubles

`tests/test_cli.py:127` y `tests/test_agent_tool_robustness.py:34` cambiaron de objeto vacío estricto a `{"type":"object"}` para permitir kwargs arbitrarios. No amplían schemas de producto, pero sí debilitan los dobles: ya no detectan typos/argumentos inesperados. Corrección mínima: declarar en cada doble las propiedades realmente usadas en esos tests en vez de abrir `additionalProperties` implícitamente. MINOR de calidad de prueba.

# 18. Binding authority

La prioridad `ctx.tx.campaña_id > runtime` es correcta cuando existe (`binding_campana.py:58-77`). Sesión usa la cabecera durable `Sesion.campaña_de_apertura` (`:98-119`) y aventura usa el path del dueño (`:122-137`). No muta args ni estado. Pero `None` significa «aceptar sin afirmar nada» (`:85-90,143-151`) y las rutas externas vivas llaman con `ctx=None` (`bucle.py:668`, `agente.py:270`): no hay autoridad efectiva. Esto contradice NK11.6 `:3894-3913`.

# 19. Cross-campaign

Con autoridad completa, mismatch directo/sesión básica se rechaza. Empíricamente, sin autoridad: una PUBLIC mutante con schema `campaña_id` ejecutó exactamente una vez con `campaña_id='B'` y devolvió `ok=True`. Además, con `campañas/A/aventuras` existente y meta de B, `aventura_ligada_a('A', '../../B/aventuras/av-b', root)` devolvió `ok=True`. Por tanto cross-campaign no es fail-closed.

# 20. Missing binding

No conforme: autoridad ausente, `dir_sesiones` ausente o `raiz_storage` ausente no rechazan; omiten el chequeo (`binding_campana.py:143-164`). El docstring difiere expresamente a W9, pero W8b tiene ownership del binding y NK11.6 exige la aserción en el único borde antes de BEGIN/INTENT.

# 21. Spoofing

Un `campaña_id` explícito no vence a una autoridad presente, lo cual es correcto. Sí vence cuando los call-sites reales pasan `ctx=None`; entonces el payload se entrega sin cambio a la tool. `sesion_id` y `aventura_id` también quedan sin verificar si faltan paths de contexto.

# 22. Injection/removal

`retirar_campaña_id` e `inyectar_campaña_id` son copias puras (`binding_campana.py:167-182`) y sus tests de inmutabilidad pasan. No se usan en `dispatch_api` ni en ningún call-site: W8b no entrega aún la retirada de schemas/inyección efectiva que NK11.6 `:3900-3909` exige para tools LLM. No hay overwrite accidental dentro de los helpers; el problema es ausencia de integración.

# 23. Zero-write rejects

Los rechazos que sí se reconocen (INTERNAL con default EXTERNAL, unknown, schema inválido, mismatch con autoridad y precondición falsa) no escriben; snapshots y guards pasan. La cobertura no es el doble oracle pedido: `tests/test_capacidad_internal.py:352-367` no parchea `os.replace`, y no cubre todos los rechazos de sesión/aventura. Más importante, wrong-campaign sin autoridad y traversal de aventura no son rechazos: llegan a ejecución, así que no pueden satisfacer zero-write.

# 24. Zero-execute rejects

Contadores prueban 0 ejecuciones para unknown/capability/schema/mismatch con autoridad/precondition (`tests/test_capacidad_internal.py:328-349`). No hay BEGIN/INTENT/effect_seq/producer/tool_plan en esas rutas del registro. En las reproducciones críticas hubo ejecución (M9 y campaña sin autoridad), exactamente el incumplimiento que debía evitarse.

# 25. Caller capability escalation

CRITICAL. `capacidad` es keyword-only (`registro.py:167-174`), pero eso no la hace confiable: `dispatch_api(name, ctx, **payload)` enlaza una clave externa `payload['capacidad']` al parámetro antes de schema. Los call-sites externos hacen precisamente `**argumentos`/`**tc.argumentos` (`bucle.py:668`, `agente.py:270`). Reproducción: registro con tool INTERNAL y payload `{'capacidad':'INTERNAL','spoof':'from-external-payload'}` → `ResultadoHerramienta(ok=True, datos={'spoof': ...})`; ejecución ocurrió. La clave además desaparece de `args`, evitando el validador. No existe token/tipo/canal confiable que distinga coordinador de usuario/LLM.

# 26. Info leak

Unknown produce `HerramientaNoRegistrada`; INTERNAL real produce `HerramientaNoAccesible`. NK11.1 nombra ambos modelos y no exige indistinguibilidad, por lo que la diferencia no es finding. Actualmente `turno.confirmar` productiva parece unknown por falta de registro, no forbidden.

# 27. Valid PUBLIC

Con capacidad/schema/binding válidos, una PUBLIC ejecuta exactamente una vez; prueba focal pasa. Con `ctx=None`, también ejecuta aunque la campaña carezca de binding, que es el defecto C-W8B-02.

# 28. Valid INTERNAL seam

Un registro aislado permite INTERNAL con `capacidad=INTERNAL` y rechaza con default EXTERNAL. La seam depende del string del llamador, no de autoridad confiable, y por ello no es segura. El coordinador productivo aún no resuelve la tool por registro; invoca `ejecutar` directamente.

# 29. turno.confirmar external visibility

No aparece en vocabulario real porque ni siquiera está registrada. Registrada manualmente, el filtro la oculta y el default EXTERNAL la rechaza por ambos nombres. Con `capacidad=INTERNAL` inyectada desde payload externo, se vuelve alcanzable.

# 30. No unsafe window

La simulación «registrar ahora» entrega schemas ocultos y rechazo EXTERNAL normal, pero falla el criterio fuerte: el mismo borde externo puede elevarse a INTERNAL. Por tanto W8b no deja listo un registro seguro para W9 y existe una ventana registered+ungated en cuanto se haga el registro normativo.

# 31. Bypass audit

Call-sites clasificados:
- externos legacy vivos: `bucle.py:554`, `:668`, `:811`; `agente.py:270`, todos `dispatch_api` y sin capacidad explícita, pero con payload expandido;
- interno legacy: `RegistroHerramientas.dispatch` y usos directos de `ejecutar`;
- commit interno pendiente de migración: `coordinador.py:2466-2477` instancia `TurnoConfirmar` y llama `ejecutar` directamente;
- W9 pendiente: contexto `ctx.tx`, JOIN, plan/apply y routing productivo.

No se afirma un gate global: main-loop no está migrado y el bypass directo del coordinador sigue vivo.

# 32. W9 boundary

Diff vacío en `src/dm_agent/nucleo/agente.py` y `bucle.py`; no hay `ctx.tx`, batch durable, APPLY routing, writer migration, main-loop ni startup nuevos. Esto respeta el freeze mecánico, pero no convierte en W9 la obligación explícita de registro de W8b.

# 33. W7/W6/W5/W4 freeze

Diff vacío en `estado/planificacion.py`, `herramientas/planificadores.py`, coordinador, commit, reconciliación, transición, atribución y producers. Freeze respetado.

# 34. Baseline

`tests/test_r1_05_baseline.py` no fue modificado; no hay retirement ni re-anchoring W8b.

# 35. Sensitivity

Por la orden read-only no se editaron fuentes/tests para mutaciones persistentes; hashes de producto quedaron intactos. Sensibilidad observada o cubierta:

- M1 INTERNAL en schemas: cubierta por tests de filtro.
- M2 EXTERNAL acepta INTERNAL: cubierta para default normal.
- M3 `turno.confirmar -> PUBLIC`: cubierta por test de capacidad.
- M4 bypass validator: W8a equivalencia/auditoría lo cubren.
- M5 wrong campaign: sólo mismatch directo cubierto; las variantes sin autoridad y traversal sobreviven y fueron reproducidas.
- M6 reject ejecuta: contadores lo cubren para rechazos reconocidos.
- M7 reject escribe: guard parcial; falta `os.replace` y matriz completa.
- M8 alias INTERNAL como PUBLIC: ambos vocabularios cubiertos.
- M9 elevación externa a INTERNAL: **sobrevive**; reproducción runtime ejecutó la INTERNAL.

# 36. Gates

Todos verdes, sin alterar tests:

- W8b focal (capacidad + binding + turno no expuesta): **48 passed**.
- W8a: **51 passed**.
- W7: **47 passed**.
- W6: **76 passed**.
- W5: **71 passed**.
- W4: **61 passed**.
- W3: **170 passed**.
- W2b: **112 passed**.
- W2a: **41 passed**.
- W1b: **66 passed**.
- W1a (incluye regresión esquemas): **78 passed**.
- W0a/W0b seleccionados: **17 passed**.
- `ruff check src tests scripts`: PASS.
- `ruff format --check src tests scripts`: **263 files already formatted**.
- `mypy src/dm_agent`: PASS, 85 source files.
- `python scripts/check_linea_base.py`: PASS.
- `python scripts/check_perfil.py`: PASS.
- Suite completa: **2919 passed in 176.67s**.

# 37. Critical

## C-W8B-01 → CRITICAL

- Cláusula: NK11.1 `kernel:3307-3312` («jamás invocable por /tool/LLM»); PLAN W8b `:1058-1071`; severidad explícita del encargo para elevación externa.
- Ruta/línea: `src/dm_agent/herramientas/registro.py:167-204`; bordes `src/dm_agent/nucleo/bucle.py:668`, `src/dm_agent/nucleo/agente.py:270`.
- Reproducción empírica: payload externo con `capacidad='INTERNAL'` sobre tool INTERNAL registrada devolvió `ok=True` y ejecutó.
- Consecuencia: `/tool` o LLM puede autorizarse como INTERNAL; al registrar `turno.confirmar`, el escritor único de M queda externamente alcanzable.
- Corrección mínima: separar el método externo (capacidad fijada estructuralmente a EXTERNAL y nunca enlazada desde kwargs) de una seam interna no construible desde payload —por ejemplo método interno/token opaco privado del coordinador— y validar el payload completo sin consumir una clave de autorización.

## C-W8B-02 → CRITICAL

- Cláusula: NK11.6 `kernel:3894-3913`, I-CAMP `:3920-3921`; PLAN W8b `:1073-1089`.
- Ruta/línea: `src/dm_agent/nucleo/binding_campana.py:58-90,140-164`; callers `bucle.py:668`, `agente.py:270`.
- Reproducción empírica: con `ctx=None`, una tool PUBLIC mutante recibió `campaña_id='B'`, devolvió `ok=True` y ejecutó una vez; todos los bordes externos actuales pasan `ctx=None`.
- Consecuencia: una petición de la campaña A puede ejecutar una tool contra B; no hay `RECHAZO_IDENTIDAD`, zero-execute ni zero-write garantizable.
- Corrección mínima: el borde externo debe aportar obligatoriamente la campaña runtime resuelta; ausencia de autoridad necesaria debe fallar cerrada. Dentro de unidad, inyectar exclusivamente `ctx.tx.campaña_id` y retirar el campo controlable por LLM según la tabla NK11.6.

## C-W8B-03 → CRITICAL

- Cláusula: NK11.6 `kernel:3915-3921` (aventura ligada por pertenencia y cross-campaign pre-efecto).
- Ruta/línea: `src/dm_agent/nucleo/binding_campana.py:122-137`; la ruta del dueño acepta segmentos tal cual en `src/dm_agent/estado/gestor.py:229-250`.
- Reproducción empírica: creando `campañas/A/aventuras/` y `campañas/B/aventuras/av-b/meta.json`, `aventura_ligada_a('A', '../../B/aventuras/av-b', root)` devuelve `ResultadoBinding(ok=True)`.
- Consecuencia: un `aventura_id` puede demostrar falsamente pertenencia a A leyendo la meta de B y permitir ejecución cross-campaign.
- Corrección mínima: validar `aventura_id` como un único nombre simple canónico antes de resolver y comprobar por `resolve()/relative_to()` que la meta permanece bajo `campañas/<autoridad>/aventuras/<id>/`; rechazar cualquier traversal/absoluto antes de efecto.

# 38. Moderate

## M-W8B-01 → MODERATE

- Cláusula: NK11.8 `kernel:3937-3951`; PLAN W8b `:1056-1062`, `:1109-1115`.
- Ruta/línea: omisión en `src/dm_agent/nucleo/bucle.py:144-172`; expectativa inversa en `tests/test_turno_confirmar_no_expuesta.py:32-39,49-55`.
- Reproducción empírica: inventario productivo real = 61 PUBLIC, 0 INTERNAL; `turno_confirmar` no resuelve. Sólo registros aislados de tests la contienen.
- Consecuencia: W8b no entrega la única INTERNAL normativa registrada ni la vía normal de registro exigida; su bisectability contractual queda incompleta y el test consolida el ownership equivocado.
- Corrección mínima: registrar `TurnoConfirmar` en el registro productivo en W8b, ya detrás del gate corregido, y hacer que el despacho programático use la seam INTERNAL confiable. Actualizar el test para probar «registrada + invisible + EXTERNAL rechazado», no «ausente».

# 39. Minor

- `tests/test_cli.py:127` y `tests/test_agent_tool_robustness.py:34`: schemas de dobles abiertos para aceptar kwargs; declarar propiedades reales preservaría el contrato sin debilitar validación.
- `tests/test_capacidad_internal.py:352-367`: el oráculo de escritura no parchea `os.replace` y no cubre la matriz completa solicitada.
- `tests/test_binding_campana.py:122-154`: falta sensibilidad a autoridad ausente, paths de contexto ausentes, traversal/absolutos y contador de ejecución para rechazo de sesión/aventura.

# 40. Final verdict

RECHAZADO — NO LISTO PARA COMMIT W8b.

La suite y gates son verdes, el default PUBLIC es normativo, el Protocol y el validador W8a se preservan, y el filtro básico por capacidad funciona. No obstante, los tres bypasses CRITICAL impiden aprobar: elevación externa a INTERNAL, binding fail-open en los bordes vivos y traversal cross-campaign de aventura. Además, el registro productivo de `turno.confirmar` pertenece a W8b y falta.

Hallazgos finales: **3 Critical, 1 Moderate, 3 Minor**.
