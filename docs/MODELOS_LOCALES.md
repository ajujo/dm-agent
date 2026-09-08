# Modelos locales — recomendaciones iniciales

> Documento derivado de
> [D-VISION-08](./decisiones/D-VISION-08-interfaz-latencia-robustez.md): los
> tiempos son objetivos UX, no gates universales, y v1 no requiere cloud ni dos
> servidores simultáneos.
>
> Hardware del usuario: **RTX 5090 (24+ GB VRAM)** + **Mac Studio M2 Ultra (128 GB unified RAM)**.

## Modelos en uso (decisión del usuario)

Para impulsar el proyecto se usarán, según disponibilidad:

| Modelo | Tipo | Rol previsto | Notas |
|---|---|---|---|
| **Qwen3.6 27B** | Denso | Perfil `grande`/`rapido` según hardware | Buena calidad general; candidato a narración y generación. |
| **Qwen3.6 35B-A3B** | MoE (≈3B activos) | Perfil `rapido` para juego en vivo | MoE: gran capacidad con coste de inferencia bajo (solo ~3B parámetros activos por token), ideal para latencia baja en turno. |

> Qwen3.6 27B ya está configurado como perfil `rapido`; Qwen3.6 35B-A3B es
> candidato, no configuración vigente. R9 debe confirmar el nombre expuesto por
> cada endpoint (`/models`) y validar tool-calling con el backend real.

## Filosofía

dm-agent puede usar **uno o varios endpoints locales**. Los perfiles son roles
lógicos y pueden compartir servidor/modelo:

- Un perfil **rápido** para juego en vivo: objetivo `<10 s`, ideal `<5 s`,
  excelente `<3 s` por turno, según hardware/modelo.
- Un perfil **grande** opcional para tareas creativas largas (worldbuilding,
  generación de aventura, resúmenes profundos), sin límite duro de generación.

Endpoints sugeridos:

| Sirviendo | Backend recomendado | Razón |
|---|---|---|
| RTX 5090 | **vLLM** | Rendimiento estado del arte para serving en GPU NVIDIA, soporte tool-calling. |
| Mac Studio M2 Ultra | **MLX-LM** o **llama.cpp** | Aprovecha unified memory; modelos 70B Q4/Q5 caben holgadamente. |

Open WebUI puede ponerse delante como gateway si conviene.

> ⚠️ **Open WebUI / `local_openwebui`:** la `base_url` puede variar según el
> despliegue. R9 debe validar el endpoint real con un check de red antes de
> asumir `/api/v1` o `/v1`. El valor actual en `config/modelos.json` es tentativo.

## Perfiles (config/perfiles.json)

El esquema real separa endpoints (`config/modelos.json`) y perfiles
(`config/perfiles.json`):

```json
{
  "version": 1,
  "perfiles": {
    "rapido": {
      "endpoint": "local_rtx5090",
      "modelo": "sakamakismile/Qwen3.6-27B-Text-NVFP4-MTP",
      "max_tokens": 1600,
      "temperatura": 0.7,
      "top_p": 0.9,
      "uso": "juego en vivo, narrativa breve, combate"
    },
    "grande": {
      "endpoint": "local_mac_studio",
      "modelo": "Qwen2.5-72B-Instruct-Q5_K_M",
      "max_tokens": 4096,
      "temperatura": 0.8,
      "top_p": 0.95,
      "uso": "worldbuilding, generación de aventuras, resúmenes profundos"
    },
    "pequeno": {
      "endpoint": "local_rtx5090",
      "modelo": "Qwen/Qwen2.5-3B-Instruct",
      "max_tokens": 600,
      "temperatura": 0.2,
      "top_p": 0.9,
      "uso": "parsing de intención, validaciones, resúmenes rápidos, tests"
    }
  }
}
```

## Sugerencias por tarea

| Tarea | Perfil | Notas |
|---|---|---|
| Narración (escena, social, viaje) | `rapido` | Qwen 2.5 14B / Llama 3.1 8B Instruct. |
| Combate (resolución + narración corta) | `rapido` | Mismo perfil; tool-calling clave. |
| Generación de mundo / campaña / aventura | `grande` | Qwen 2.5 72B / Llama 3.3 70B en Mac. |
| Resumen de sesión profundo | `grande` | Calidad > velocidad. |
| Resumen rápido / nudges | `pequeno` | Coste mínimo. |
| Parser de intención | `pequeno` | Schema estricto. |
| Importación de aventura (extracción) | `grande` | Documentos largos. |

## Tool-calling

Verificar antes de adoptar un modelo:
- Qwen 2.5 Instruct: tool-calling OK con vLLM (`--enable-auto-tool-choice`).
- Llama 3.1/3.2/3.3 Instruct: tool-calling soportado con plantilla correcta.
- Modelos < 7B suelen fallar en tool-calling multietapa; reservados a parsing simple.

## Comprobación

Cada perfil se valida con `scripts/check_perfil.py <perfil>` (a implementar en R9): smoke chat + tool-call dummy + medición de latencia.

## Notas sobre privacidad

Todos los perfiles deben poder ser locales. Cualquier endpoint cloud (OpenRouter, Anthropic, etc.) requiere opt-in explícito en `config/proyecto.json` (`permitir_cloud: true`).
