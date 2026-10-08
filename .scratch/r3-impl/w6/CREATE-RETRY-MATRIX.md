# CREATE-RETRY-MATRIX-W6 — creación, colisión e idempotencia

Sonda real sobre `GestorEstado` + `RegistroEventosEstado` + `GestorTransiciones` y la
familia `crear_tools_personaje`. `PYTHONPATH=src`.

## 1. Matriz de creación / colisión

| # | Caso | Setup | Resultado | Fichas | Eventos |
|---|---|---|---|---|---|
| 1 | Creación rápida | `personaje.crear` con IDs, sin atributos/equipo | `ok=True`, `personaje_id="thalindra"` | 1 | 1 `personaje_creado` |
| 2 | Creación completa | atributos explícitos distintos de la sugerencia | `ok=True` | 1 | 1 |
| 3 | Identidad canónica | crear + releer | `validar_identidad_canonica == []`; display derivado | 1 | 1 |
| 4 | Clase desconocida | `clase_id="paladin"` | `ok=False` | 0 | 0 |
| 5 | Campaña incoherente | `campaña_id` ≠ `elecciones.campaña_id` | `ok=False` | 0 | 0 |
| 6 | Binding no autorizado | `dispatch_api` con autoridad ≠ claim | `ok=False` `RECHAZO_IDENTIDAD` | 0 | 0 |
| 7 | Equipo subconjunto | `equipo_inicial=[espadon]` | `ok=False` (F1 W4) | 0 | 0 |
| 8 | ID ocupado (misma petición) | crear y repetir | `ok=False` `personaje_id_ocupado` | 1 | 1 |
| 9 | Sin sufijo | tras colisión | ids == `["thalindra"]` | 1 | 1 |
| 10 | Sin sobrescritura | bytes de la ficha antes/después de la colisión | idénticos | 1 | 1 |
| 11 | Sin auto-selección | crear + `obtener_activo` | `activo=None` | 1 | 1 |
| 12 | Planner puro | `planificar_personaje_crear` | `ok=True`, `mutante=True`, 1 dominio `ficha` | 0 | 0 |

## 2. Retry / interrupción (R0-03)

Caso A — publicación interrumpida (fallo de `append` tras escribir el estado):

```
estado tras el fallo: fichas == ["thalindra"], eventos == [], pendiente vivo
reparar(CAMP) -> estado="recuperada"
estado final:         fichas == ["thalindra"], eventos["personaje_creado"] == 1
```

Una sola creación física; el evento se recupera exactamente una vez (`afirmar_evento` dedupe
por `id`). Es la semántica R0-03, no una colisión nueva.

Caso B — creación completada + petición nueva independiente con el mismo id:

```
personaje.crear (ok) ; personaje.crear (mismo id) -> ok=False personaje_id_ocupado
fichas == ["thalindra"] (sin segunda ficha, sin sufijo)
```

## 3. Invariantes

- Nunca `ficha` parcial: el estado se escribe por primitivo atómico del dueño; el fallo deja
  estado viejo o nuevo completo.
- Nunca dos fichas por misma creación; nunca `evento` sin `ficha` (dedupe por `id` en la
  reparación).
- Nunca auto-selección: `M.personaje_activo_id` no se toca.
