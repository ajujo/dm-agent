# Recorrido objetivo — La cripta del vigía

Duración estimada: **20–30 minutos** para un grupo mínimo o un héroe solitario de nivel 1.
Ficha base documentada para el balance: fighter de nivel 1 con `hp_max = 12`.

| Tramo | Tiempo | Qué ocurre | Decisión esperada |
|---|---:|---|---|
| 1. Atrio en ruinas | 5–7 min | El jugador explora el atrio, habla con **Bren** y examina la puerta de bronce. | Preguntar por la cerradura o registrar el atrio para encontrar la llave. |
| 2. Llave de bronce | 2–4 min | Bajo una losa aparece `obj:llave_bronce`. | Recogerla y volver a la puerta. |
| 3. Puerta de la cripta | 2–3 min | `acc:puerta_cripta` exige la llave y su cerradura está cerrada. No hay ventanas ni atajos físicos. | Usar la llave para abrir el paso al osario. |
| 4. Sala del osario | 8–12 min | `enc:guardian_osario` despierta al guardián. Combate de un único enemigo. | Enfrentarlo o retroceder; el tesoro queda tras vencerlo. |
| 5. Tesoro del osario | 2–3 min | Se recogen `obj:pocion_de_curacion` (cura 2d4+2), `obj:espada_corta` y monedas. | Guardar la poción para el cierre. |
| 6. Cámara del relicario | 3–5 min | Descanso seguro junto al brasero y cierre con `fin:cripta_cerrada`. | Descansar antes de sellar el relicario. |

## Cierre

Al resolver el relicario se activa la flag `relicario_resuelto` y el final
`fin:cripta_cerrada` otorga **300 XP**, lo que habilita la subida de nivel 1 a 2 en la
siguiente fase entre aventuras. La XP sobrante permanece en la ficha.

## Notas de diseño

- El atrio no tiene ningún acceso de tipo `ventana`: la única entrada a la cripta es la
  puerta con llave.
- El encuentro está calibrado para el tier `moderado` de `H4` con la ficha base: un
  esqueleto guardián de 13 HP y 4 de daño por turno da ratios 1.08 de HP y 0.33 de daño.
- Todo el texto es propio; las referencias SRD se limitan a estadísticas y nombres
  genéricos compatibles con CC-BY-4.0.
