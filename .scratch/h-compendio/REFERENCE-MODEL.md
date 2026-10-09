# REFERENCE-MODEL — Referencias entre entidades del compendio

- **Base:** `d4f73c8…`. Contrato de diseño (ADR-0020 HC-6). No implementado.

## Forma

Una referencia es una cadena **cualificada** `namespace:kind:local_id`:

```text
srd:equipo:longsword
campaign_<slug(campaña_id)>:hechizo:bola-de-fuego
user:habilidad:atletismo
```

- `namespace` ∈ {`srd`, `campaign_<slug(campaña_id)>`, `user`, `private`}. El namespace de
  campaña **codifica la identidad de campaña**; `campaign` a secas no es válido (post-Sol C2).
- `kind` = familia lógica de contenido; token canónico declarado **en el contenido** de la
  entidad, nunca inferido del directorio (post-Sol C3). Tokens R3 congelados: `clase`,
  `especie`, `trasfondo`.
- `local_id` = slug estable.

Cada campo se valida con las mismas reglas que un ID canónico (slug, sin separadores,
sin `.`/`..`, sin rutas absolutas). El parser dedicado **no** acepta formas parciales ambiguas.

## Compatibilidad R3 / legacy (post-Sol C1)

**LEGACY BARE-ID INVARIANT.** En un sitio de referencia heredado de R3, un id **desnudo**
(`fighter`) resuelve **incondicionalmente** a `srd:<expected_kind>:<local_id>`, donde el `kind`
lo declara el sitio tipado (el consumidor sabe si espera una clase).

- `fighter` en un sitio de clase significa exactamente `srd:clase:fighter`.
- Una entidad `campaign_<id>:clase:fighter` **no cambia** el significado de `Ficha.clase_id=
  "fighter"` ni lo vuelve ambiguo.
- Un ID desnudo **nunca** se resuelve buscando en todas las capas, por precedencia, ni por
  «existe en campaña/usuario». No existe el estado «referencia desnuda ambigua».
- Los IDs desnudos son **sintaxis de compatibilidad legacy**, no sintaxis genérica de lookup.
  Las **referencias nuevas MUST ser cualificadas**; una referencia nueva sin cualificar es un
  **error de sintaxis**, no un caso de precedencia.
- Esto preserva `Ficha.clase_id="fighter"` y cualquier byte R3 persistido sin cambio.

## Validación (determinista, en el loader)

| Caso | Resultado |
|---|---|
| referencia ausente | error `ReferenciaAusente` con id y sitio |
| `kind` incorrecto (existe el id, distinto kind) | error `KindIncorrecto` |
| id desnudo R3 en sitio de compatibilidad | resuelve a `srd:<expected_kind>:<local_id>` |
| referencia **nueva** sin cualificar | error `ReferenciaInvalida` (sintaxis) |
| referencia a `private` desde índice público | error `CapaNoAutorizada` |
| referencia a otra campaña (v1) | error fail-closed (cross-campaña no autorizada) |
| sintaxis inválida (`../`, `/abs`, vacío) | error `ReferenciaInvalida` |
| ciclo | no se detecta en el loader genérico; lo detecta el consumidor mecánico que lo requiera |

No hay resolución por **display name** ni fuzzy matching. `display`/`nombre` no es identidad.

## Tipos de referencia futuros (ejemplos)

| Origen | Destino | kind esperado |
|---|---|---|
| clase | equipo del paquete | `equipo` |
| hechizo | tipo de daño | `dano` (familia futura) |
| arma | propiedades | `propiedad` |
| rasgo | prerrequisito | `rasgo`/`habilidad` |
| progresión | feature | `rasgo` |
| monstruo | ataque/equipo | `equipo` (futuro) |

El **kind esperado** vive en el esquema de la entidad consumidora, no se infiere del string.

## Invariantes

1. Toda referencia se resuelve a una única entidad o falla determinísticamente.
2. Ninguna referencia depende del orden de carga ni del idioma del display.
3. Una referencia no puede escapar de sus namespaces autorizados.
4. Los IDs desnudos R3 siguen resolviendo **solo** a `srd`, con el `kind` del sitio y con
   independencia de las capas homebrew cargadas (regla uniforme).
5. La identidad canónica es la tupla normalizada `(namespace, kind, local_id)`; su serialización
   es `namespace:kind:local_id`. Componentes no vacíos, sin el separador `:`, ASCII slug;
   `local_id`/`kind` con `^[a-z][a-z0-9_]*$`; namespace también slug (post-Sol C7).

## Seguridad de rutas

Un `local_id`/referencia no puede contener `..`, separadores de ruta ni ser absoluto; se valida
antes de cualquier acceso a fichero. La capa privada no es descubrible desde aliases/índices
públicos.
