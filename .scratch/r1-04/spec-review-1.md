# spec-review ronda 1 — CHANGES REQUIRED (3 BLOCKING + 7 NON-BLOCKING)

F1 BLOCKING: la spec no tenía camino productivo de escritura del artefacto (solo lectura);
    G-S con blanco insatisfacible. → §5.4.1: --campaña persiste.
F2 BLOCKING: cli.py captura solo ErrorLLM y ErrorEstado no deriva de ErrorLLM ⇒ traceback.
    → §5.4.3 + D-10 (dos clases), T-CLI-6 espejo de test_cli.py:102-108.
F3 BLOCKING: --campaña exige meta.json y las 4 campañas reales son legacy ⇒ flag inerte.
    → §5.7 + R-9 + C-13 + §11.6.
F4 G-L/G-E1/G-L3 mal descritos (el vocabulario es literal; lo que se pone rojo es la igualdad :2746).
F5 ALLOWLIST_PRIMITIVOS es exención de fichero entero (R1-R8+GL), no "el permiso de R4".
F6 taxonomía de errores contradictoria.
F7 firmas del resolver/enumeradores no implementables.
F8 nueve citas desviadas (config/validacion.py, ARQUITECTURA §3, 19 lecturas, G-L2 vs ALLOWLIST_ESCRITORES, H7 colisión).
F9 superficies documentales no enumeradas (BACKLOG:187-190, docs/memoria/*).
F10 faltan gates del repo (ruff/mypy/check_perfil/check_linea_base).
