"""Render derivado del guion (R2 W2). Superficie pública explícita (LOW-13).

`render_guion_md` proyecta el guion completo a Markdown (DM/autoría); `render_escena_jugador_md`
proyecta una escena segura para el jugador. Ambas son puras y unidireccionales: el Markdown no
es fuente canónica ni se vuelve a cargar (H1).
"""

from dm_agent.render.guion_md import render_escena_jugador_md, render_guion_md

__all__ = ["render_escena_jugador_md", "render_guion_md"]
