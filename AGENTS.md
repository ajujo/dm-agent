# AGENTS.md — guía operativa

> Guía operativa para cualquier agente (humano o IA) que trabaje en `dm-agent`.
> Autoridad de producto: `docs/VISION.md`. Roadmap y tickets: `docs/PLAN_FASES.md` y `docs/BACKLOG.md`.

---

## 1. Entorno

Trabajar **siempre** dentro del entorno conda `rpg` (Python 3.11+):

```bash
conda activate rpg
which python      # debe apuntar al entorno conda `rpg`
python --version  # 3.11.x
```

Reglas:

- **Prohibido** `pip install` fuera de `rpg`, `sudo` o modificar configuración global del sistema.
- Nuevas dependencias: justificar necesidad y licencia compatible (MIT/Apache/BSD/MPL), editar `pyproject.toml` y reinstalar con `pip install -e ".[dev]"`.

## 2. Rutas autorizadas y privacidad

| Ruta | Permiso |
|---|---|
| Raíz del repositorio `dm-agent/` | lectura + escritura |
| `../dnd5e-framework/` (si existe) | **solo lectura** (referencia histórica) |
| `.env*`, `credentials*`, `secrets*`, `auth*`, `~/.hermes/` | **no tocar ni leer secretos** |
| `compendio_privado/` y `storage/` | gitignored; no incluir contenido privado en repo, tests ni logs |

Antes de modificar campañas reales en `storage/campañas/`, crear copia en `storage/_backups/<etiqueta>/`. Los tests usan siempre `tmp_path` o `tests/fixtures/`, nunca `storage/`.

## 3. Flujo de trabajo pragmático (`poteto`)

Priorizar **avance funcional verificable** sobre burocracia de proceso:

1. **Estado en disco:** partir siempre de `docs/BACKLOG.md` y `docs/PLAN_FASES.md`, y actualizar el estado del ticket al cerrarlo o pausarlo.
2. **Aislamiento por ramas Git:** prohibido trabajar o commitear directo en `main`. Crear una rama por ticket atómico (`feat/<id>-<slug>`, `fix/<id>-<slug>` o `chore/<slug>`).
3. **Commits limpios:** avanzar en commits pequeños y verificables. Si hay WIP intermedio en la rama, consolidar/limpiar antes de fusionar a `main` (`main` siempre verde).
4. **Sin artefactos efímeros en el repo:** prohibido commitear o acumular notas temporales de recon, simulaciones o auditorías en `.scratch/` o en la raíz (`context.md`, `review-*.md`, `VERIFICACION-SOL-*.md`). Las decisiones permanentes van en `docs/decisiones/` (ADR breve) y los hitos de seguimiento en `docs/seguimiento/`.
5. **Cortafuegos de 3 intentos:** si 2 intentos fallan bajo la misma premisa, verificar la premisa antes del 3.º; al 3.er fallo sobre el mismo bloqueo, detenerse y registrar el estado `BLOCKED` con evidencia exacta en `docs/BACKLOG.md`.

## 4. Comandos de verificación y Proof-of-Work

Ningún ticket se marca como cerrado sin evidencia ejecutada tras la última edición:

```bash
# Iteración rápida durante desarrollo (segundos)
make check-fast TESTS="tests/test_<modulo>.py"

# Suite completa en paralelo (pytest-xdist, ~2 min)
make test-parallel

# Gate completo obligatorio antes de cerrar ticket / fusionar (R0-04 intacto)
make check PYTEST_ARGS="-n auto -q" && make typecheck

# Formato de código fuente
ruff format --check src tests scripts
```

Contrato `R0-04` (invariante activo):

- Mantener intactos `[tool.pytest.ini_options]` en `pyproject.toml` y las dependencias de `check: lint test check-config check-regresion` en `Makefile`.
- Prohibido introducir `pytest.skip`, `xfail` o nuevos `# noqa` sin justificación y retirada documentada vía `scripts/retirar_prueba.py`.

## 5. Invariantes de arquitectura (no negociables)

- **Mutación solo por tools:** ninguna ruta no-tool puede mutar estado crítico (HP, XP, inventario, oro, condiciones, ficha, aventura, campaña). Toda escritura pasa por `GestorTransiciones` + emisión de `Evento` vía `bus.publicar(...)` (ver `docs/decisiones/0006-mutacion-validada-evento-coherente.md`).
- **Dados deterministas:** prohibido simular tiradas desde el LLM; toda tirada pasa por `dados.tirar`.
- **Anti-spoiler:** la proyección al jugador respeta siempre visibilidad y *progressive disclosure* (`dm`/`oculto` nunca se filtra al jugador).
- **Licencia:** solo SRD 5.1 / 5.2.1 (CC-BY-4.0) o material propio. Prohibido copiar contenido protegido por copyright (PHB, MM, módulos comerciales).
- **Modelos locales primero:** `src/dm_agent/llm/cliente.py` habla solo OpenAI-compatible (`/v1/chat/completions`) vía `httpx` y perfiles en `config/modelos.json` (prohibido importar SDK `openai` o hardcodear URLs/modelos).
- **Sin archivos decorativos ni imports relativos oscuros:** usar imports absolutos `from dm_agent.X import Y`.

## 6. Guías rápidas de extensión

- **Nueva tool:** implementar el protocolo `Herramienta` en `src/dm_agent/herramientas/<toolset>.py` (`nombre`, `descripcion`, `schema`, `requiere`, `modifica`, `disponible`, `ejecutar`), registrar en `herramientas/__init__.py` y añadir tests (happy path + errores).
- **Nueva skill interna:** crear `skills/<slug>/SKILL.md` con frontmatter YAML (`name`, `description`, `version`, `modo`, `requiere_tools`, `lee`, `modifica`, `tono_aplicable`, `nivel_juego`) y cubrirla en `tests/test_skills_loader.py`.
- **Nuevo esquema / migración:** `pydantic.BaseModel` en `src/dm_agent/esquemas/` con `version_schema` entero. Si hay cambio rompedor, añadir migración idempotente en `scripts/migraciones/` con backup automático y test sobre fixture antigua.
- **Eventos:** emitir siempre por el bus (`dm_agent.nucleo.eventos.bus.publicar`), nunca escribir directo a `eventos.jsonl` saltando el protocolo transaccional.

## 7. Convenciones de código y commits

- **Nombres:** módulos `snake_case` (español para dominio), clases `PascalCase`, skills `kebab-case`, tools `<toolset>.<accion>`, eventos en participio `snake_case` (`daño_aplicado`), IDs con prefijo (`pj:`, `pnj:`, `esc:`, `loc:`, `evt:`, `obj:`).
- **Estilo:** `ruff format`, `ruff check`, `mypy src/dm_agent`, líneas objetivo < 100 chars, docstrings estilo Google solo donde aporten contexto real.
- **Commits:** `<prefijo>: <resumen <70 chars en imperativo>` con prefijos `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`, `data:`.

## 8. Checklist de cierre de ticket

- [ ] `make check PYTEST_ARGS="-n auto -q"` y `make typecheck` verdes.
- [ ] `ruff format --check src tests scripts` limpio.
- [ ] Sin mutaciones críticas fuera de tools ni contenido con copyright restringido.
- [ ] Sin secretos ni artefactos efímeros (`.scratch/`, backups temporales) en `git status`.
- [ ] `docs/BACKLOG.md` actualizado con estado y evidencia real.
