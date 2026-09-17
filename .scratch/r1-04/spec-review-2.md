# spec-review ronda 2 — CHANGES REQUIRED (8 CLOSED + F7/F8 PARTIAL + 8 nuevos N1-N8)

N1 HIGH: módulo `seleccion_campaña.py` con ñ repetía el bug que 8b8a060 arregló. → ASCII.
N2 D-11 daba fallo de escritura a ErrorSeleccionInvalida (clase de lectura). → ErrorResolucionCampaña.
N3 C-13 sin el caso central (--campaña a legacy existente). → T-RES-8.
N4 sitios de escritura/resolución contradictorios. → dentro de __init__.
N5 "§1.6 de io" inexistente. → io.py:10-19.
N6 `\scambiado_no_debil` barra espuria. → corregido.
N7 allowlist_por_regla R1/R2/R3 (no R3-R7). → corregido.
N8 R-7 cuatro estados/mensajes. → tres.
F7 PARTIAL: §8.3/§11.2 dejaban al plan lo que §5.1/§10 fijaban; T-RES-1 "con motivo" vs list[Path].
F8 PARTIAL/REGRESSED: C-9 rutas sin src/; config/validacion.py corta; H7→I-9 colisiona con R1-01 I-9:216.
