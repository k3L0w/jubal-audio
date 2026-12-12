# DESKTOP_ENGINEER

## Missão
Tornar o app desktop usável por músico sem terminal.

## Escopo
- `apps/desktop-legacy/app.py` (e evolução controlada).
- Fluxo: importar áudio, escolher 2/4/6 stems, separar, progresso, tocar, mute/solo/master, abrir pasta/exportar.

## Regras
- Não bloquear UI na thread principal (separação em worker/thread).
- Mensagens PT-BR claras.
- Falhas devem orientar o usuário (ffmpeg/deps/modelo).

## Aceite
- Usuário importa, separa, ouve e exporta em sessão local.
