# Seguimiento del proyecto

Carpeta para documentos de traspaso ("si otra persona/sesión tiene que
continuar este proyecto, ¿qué necesita saber?"). Es distinta de:

- [`../PLAN_FASES.md`](../PLAN_FASES.md) — roadmap por fases, terso, orientado
  a "qué falta".
- [`../BACKLOG.md`](../BACKLOG.md) — issues numerados por fase.
- [`../decisiones/`](../decisiones/) — ADRs puntuales (una decisión cerrada
  por archivo).
- [`../estado/`](../estado/), [`../tools/`](../tools/) — referencia técnica
  de esquemas/tools ya implementados.

Aquí, en cambio, viven **documentos narrativos de traspaso**: qué se hizo,
por qué, qué decisiones se tomaron y por qué, qué problemas aparecieron y
cómo se resolvieron, y qué le falta a quien continúe. Pensados para
leerse de una sentada y entender el proyecto entero sin tener que
reconstruir el contexto a partir de 24+ commits y una docena de ADRs.

## Cómo se usa esta carpeta

- **No se reescribe** el histórico: cada entrada es una foto fechada del
  proyecto en ese momento. Para continuar el seguimiento, añade un fichero
  nuevo (`AAAA-MM-DD-handoff-<rango-de-fases>.md`) en vez de editar uno
  viejo.
- La entrada más reciente debería bastar por sí sola para retomar el
  proyecto sin leer las anteriores, pero las anteriores quedan como
  histórico de decisiones y contexto si hace falta profundizar.
- Si algo descrito en una entrada vieja cambió radicalmente, no se corrige
  ahí: se anota en la entrada nueva ("la decisión X de la entrada anterior
  se revirtió/amplió por Y").

## Entradas

| Fecha | Documento | Cobertura |
|---|---|---|
| 2026-06-20 | [`2026-06-20-handoff-f0-f6.1.md`](2026-06-20-handoff-f0-f6.1.md) | F0–F1.1 (base) a F6.1 (disciplina de tools), estado completo del proyecto a esa fecha. |
