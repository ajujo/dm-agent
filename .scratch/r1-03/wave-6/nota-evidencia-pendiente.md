# Nota de orquestador — W6: laguna de evidencia y cómo se cierra

El dispatch archivó `g-m-experimentos.txt` y nada más. El Step 5 del PLAN pide además
`verde-g-m.txt`, `suite-completa.txt`, `grep-puntero.txt`, `grep-comentario.txt`,
`contenedor-invariante.txt`, `lint.txt`, `mypy.txt`, `linea-base.txt`, `c8-storage.txt`,
`c8-diff.txt` y `git-status.txt`: el dispatch se cortó antes de escribirlos y su informe fue
`All three authorized changes are complete...` sin salida pegada.

Dos defectos medidos, corregidos por el orquestador:

1. **Formato.** `ruff format --check .` decía `Would reformat:
   tests/test_auditoria_biblioteca_aventura.py`. Tras `ruff format` sobre ese fichero: `1 file
   reformatted`, y `--check` sobre el árbol pasa a `155 files already formatted`. El banco sigue
   dando `2 passed`.

2. **El experimento 2 estaba archivado con el mecanismo equivocado.** `g-m-experimentos.txt`
   re-implementaba la derivación G-M en un heredoc aparte y leía `∅` / `1 marca` de *esa* copia.
   Eso no prueba nada sobre la guarda: un heredoc que reimplementa el predicado siempre da el
   número que su autor quiere. El negro real vive en el banco
   (`test_g_m_refuta_una_tool_que_escribe_la_meta_de_aventura`, `:124-169`), que siembra
   `herramientas/_sonda_aventura.py` en una copia bajo `tmp_path` y aserta
   `en_herramientas == {"escribir_meta_aventura_por_texto"}`.
   Re-archivado con el banco verdadero: `exp2-negro-con-el-banco-real.txt` → `1 passed`, y el
   fichero del banco tal cual quedó en `banco-g-m-post-format.txt`.

   El experimento 1 (gate a `False` → G-M **no** se pone roja) sí es correcto que se ejecute fuera
   del banco: por diseño no puede haber un test que aserte «esta guarda no se puso roja», y su
   lectura está escrita en el propio archivo. Se conserva con esa nota.

## Qué queda por verificar del dispatch

Edición de `src/dm_agent/esquemas/campaña.py` — verificada por el orquestador:

- El comentario nuevo **no** menciona `aventura_activa_id` (`grep -c` → `0`), así que el grep de
  SPEC C-8 / T-A-15 sigue significando algo.
- `grep -c "R1-03"` → `1`, como espera el Step 5 del PLAN.
- El valor sigue en `1` y los campos no cambiaron:
  `1 ['creado_en', 'id', 'nombre', 'version_schema'] False`.
- `grep -rn "aventura_activa_id" src/` → `0` ocurrencias en todo `src/`.
