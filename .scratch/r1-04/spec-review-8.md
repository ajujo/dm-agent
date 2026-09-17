# spec-review ronda 8 — verificación de A-1..A-8 — CHANGES REQUIRED (0 BLOCKING, 4 MEDIUM + 8 LOW)

F1/F2: §4.6 seguía diciendo que el artefacto «sí lleva la ñ»; conteo 19 vs 24.
F3 MEDIUM: el desajuste de --continuar podía salir como traza (cli.py envuelve solo la construcción).
F4 MEDIUM: «primera línea» no garantizada (Sesion.crear idempotente, sin parámetro de campaña).
F5: tests que cambian con D-13 no enumerados (test_sesion_jsonl.py, test_agente_minimo.py).
F6: ErrorResolucionCampaña no cubría el desajuste sesión↔campaña.
F7: R-9/C-13 seguían con «no se toma / se ratifica».
F8 MEDIUM: propiedad (1) de G-S se contradecía («calls» vs llamador exigido).
F9: propiedad (5) atribuía el rojo a G-L/G-L2 cuando es G-C2 y G-E1/G-L3.
F10: aviso legacy sin literal fijado ni emisor designado.
F11: §11 fila 9 decía «§14 usa V-n» y §14 seguía con G-n.
F12: cita sesion.py:36-80 → :36-146.

Núcleo aprobado intacto (§5.2/§5.3/§7 byte-idénticos al v7).
