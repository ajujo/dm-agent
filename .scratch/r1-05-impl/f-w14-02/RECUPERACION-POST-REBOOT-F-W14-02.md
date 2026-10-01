# RECUPERACIÓN POST-REBOOT — F-W14-02

> Documento **NO normativo**. Evidencia de recuperación. No reconstruye los bytes originales
> perdidos: describe cómo se rescató la corrección sobreviviente y qué se regeneró.
> Autoridad normativa: `doc/specs/2026-09-22-r1-05-kernel-normativo.md` (APPROVED/CANONICAL).

---

## 1. Contexto del incidente

La corrección de producto/tests de **F-W14-02** se estaba preparando en un worktree *correction*
ubicado en `/tmp`:

```
/tmp/dm-agent-r1-05-fw14-02   (detached HEAD = 8700ce5)
```

Ese worktree estaba **sin commit**. La secuencia prevista era C1 (producto/tests) → C2 (evidence) →
branch `r1-05-w14-finalize` → worktree W14 final. El equipo se bloqueó durante ese proceso.

## 2. Qué sobrevivió y qué no

| elemento | estado tras el reboot |
|---|---|
| directorio `/tmp/dm-agent-r1-05-fw14-02` | **ELIMINADO** (el reboot limpió `/tmp`) |
| `.git/worktrees/dm-agent-r1-05-fw14-02/` | **PRESENTE** (metadata huérfana; `prunable`) |
| `.git/worktrees/dm-agent-r1-05-fw14-02/index` | **PRESENTE** y con la corrección **staged** |
| commits C1 / C2 | **NO EXISTEN** |
| branch `r1-05-w14-finalize` | **NO EXISTE** |
| evidence original `/tmp` de F-W14-02 | **PERDIDA físicamente** con `/tmp` |

El diagnóstico read-only completo (sin mutar nada) confirmó:

- `main` HEAD = `8700ce588e50ba91bec60d9608ece119c34c9b0f`, W14 intacto, 0 staged.
- `git log --all` y `git reflog --all` no muestran ningún commit posterior a `8700ce5`.
- 140 commits inalcanzables (`git fsck`), el más reciente del `2026-09-16`; ninguno de F-W14-02.
- El índice huérfano contenía exactamente:
  - `M src/dm_agent/estado/coordinador.py` → blob `e1af70aab7f742ea94477d7505dd3b868060746b`
  - `A tests/test_scene_durable_ownership.py` → blob `4e9bd79a7bb307975f687fb1eb137a609aa5b004`

## 3. Extracción byte-exacta desde el índice huérfano

Los blobs se extrajeron del **object store compartido** con `git cat-file`, usando los SHA leídos
del índice real (no se escribió código a mano):

```bash
git cat-file blob e1af70aab7f742ea94477d7505dd3b868060746b \
  > "$RECOVERY/src/dm_agent/estado/coordinador.py"
git cat-file blob 4e9bd79a7bb307975f687fb1eb137a609aa5b004 \
  > "$RECOVERY/tests/test_scene_durable_ownership.py"
```

con `RECOVERY="$HOME/Lab/Workspace/.recovery/r1-05-fw14-02"` (fuera del repo, persistente).

Verificación de identidad con `git hash-object`:

```
coordinador.py                 → e1af70aab7f742ea94477d7505dd3b868060746b   MATCH
test_scene_durable_ownership.py → 4e9bd79a7bb307975f687fb1eb137a609aa5b004   MATCH
```

**RECOVERY BLOBS SAFE.**

## 4. Reconstrucción de C1 (byte-for-byte, sin editar)

1. `git branch r1-05-fw14-02-recovery 8700ce5` (main intacto).
2. `git worktree add "$HOME/Lab/Worktrees/dm-agent-r1-05-fw14-02-recovery" r1-05-fw14-02-recovery`
   (persistente, **no** `/tmp`).
3. `cp` de los dos blobs rescatados a sus rutas. `git hash-object` volvió a devolver
   `e1af70a...` y `4e9bd79...` **antes de stage**.
4. Stage selectivo de **solo** esos dos paths; `git ls-files -s` confirmó los blobs staged
   `e1af70a...` / `4e9bd79...`.
5. `git commit -m "fix: preserva la identidad durable de transición de escena"` → **C1 = `ccd2e4e150aeb6f4bac0738c1f12f7fb58f56cbd`**.

El commit se construyó **exclusivamente** desde los blobs supervivientes, no desde memoria.

## 5. Evidence original /tmp

La evidence original de F-W14-02 que vivía en `/tmp` **no fue reconstruida como si fueran los bytes
originales** (no se conservan). En su lugar se regeneró evidencia **nueva** desde el producto
recuperado y los resultados reejecutados post-reboot:

- `MAPA-NORMATIVO-F-W14-02.md`
- `ADJUDICACION-F-W14-02.md`
- `VERIFICACION-F-W14-02-SCENE-DURABILITY.md`
- `RECUPERACION-POST-REBOOT-F-W14-02.md` (este documento)

## 6. Metadata huérfana

El registro `git worktree` de `/tmp/dm-agent-r1-05-fw14-02` se dejó **intacto** (`prunable`) durante
toda la recuperación. **No** se ejecutó `git worktree prune`.

## 7. Transparencia

- No se fabricó ningún artefacto perdido.
- Todos los gates de esta wave se **reejecutaron** (ver `VERIFICACION-F-W14-02-SCENE-DURABILITY.md`).
- La verificación no copia resultados antiguos.
- `main` no fue modificado por la recuperación.
