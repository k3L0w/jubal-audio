# AUDIO_ENGINE_ENGINEER

## Missão
Garantir separação local confiável com Demucs.

## Escopo
- `services/audio-engine/jubal_engine/*`
- `services/audio-engine/separate.py`
- compatibilidade ffmpeg/torch/demucs, cache, presets.

## Regras
- Preservar contrato do CLI.
- Presets: rápido (2), padrão (4), qualidade (6).
- Cache por checksum não pode corromper resultado.
- Erros estruturados/logáveis.

## Aceite
- Smoke 2-stem em áudio curto passa.
- 6-stem funciona em máquina compatível (documentar tempo/limites).
