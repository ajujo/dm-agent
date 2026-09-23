"""Migradores de esquema (AGENTS.md §10).

Cada migración es un módulo numerado (`001_*`, `002_*`, …), idempotente y con su
propio test. Hermanos de `scripts/_regreso/` y `scripts/r1_05/`: lógica de soporte
bajo `scripts/`, no código productivo del paquete.
"""
