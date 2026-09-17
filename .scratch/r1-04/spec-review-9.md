# spec-review ronda 9 — CHANGES REQUIRED (0 BLOCKING, 3 PARTIAL + 6 LOW)

F1/F14: fragmentos huérfanos (:516, :602) y errata N1 seguía afirmando la ñ del artefacto.
F9: etiqueta de guarda de `len == 6` (vive en el test del vocabulario, no en G-E1/G-L3).
F12: cita sesion.py:36-146 → :36-149.
F13: fragmento huérfano en :1086.
F15: §16 con el item «9.» duplicado (ronda 8 listada como pendiente).
F16: R-1 mitigaba con un id fantasma T-S-3.
F17: el aviso legacy no decía cómo el borde sabe que se tomó el paso 3.
F18: «byte-idéntico» exagerado (§4.6 cambió: ruta ASCII + error ampliado).

Núcleo verificado byte-idéntico en §5.2/§5.3/§7.
