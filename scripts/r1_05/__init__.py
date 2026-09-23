"""Paquete de soporte de test de la fase R1-05 (hermano de ``scripts/_regreso/``).

Vive bajo ``scripts/`` y **fuera** de ``tests/**`` a propósito: I-3
(``scripts/_regreso/supresion.py``) prohíbe ``subprocess`` y el resto de la familia
de *process spawning* dentro del AST de ``tests/**``. Los tests de R1-05 que
necesitan procesos reales (crash/hard-kill sobre disco) **importan** este paquete;
no invocan ``subprocess`` ellos mismos. Es el mismo patrón ya sancionado por
``scripts/_regreso/noqa.py`` y ``scripts/_regreso/paridad.py``.

Qué contiene:

- ``crash_harness``: orquestación **del padre** (arranque, handshake, hard-kill,
  recogida) para crash testing con procesos reales.
- ``scenario_runner``: entrypoint **del hijo** que ejecuta un escenario
  determinista con handshake explícito por descriptores.

Qué NO es: código productivo. No importa ni debe importar ``dm_agent``; no
modifica ``EstadoPartida``. ``docs/ARQUITECTURA.md`` y el PLAN R1-05 lo registran
como harness de test-support (W0b). No lleva ``# noqa``: es Zona B, pero el
inventario congelado no se amplía.
"""
