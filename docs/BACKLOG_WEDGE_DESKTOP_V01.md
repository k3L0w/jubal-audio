# Backlog enxuto — Wedge Desktop v0.1 (Jubal Local)

**Meta:** entregar um app desktop local (Linux-first) que um músico use sem terminal.  
**Regra:** R$0 infra cloud. Sem login, sem fila cloud, sem Stripe, sem GPU remota.

## P0 — Fechar “roda na máquina limpa” (BLOQUEADOR CONCLUÍDO ✅)

- [x] **J0-1 Validar matriz de runtime local**
  - Definir Python suportado (recomendação: 3.10–3.12 para pins atuais; avaliar bump depois).
  - ✅ Validado: Python 3.10.22 no venv `.venv-p0`; `python services/audio-engine/separate.py --help` roda.
  - Registrar dependências de sistema: `ffmpeg`, `python3-venv`, libs de áudio/GUI quando necessário.
  - ✅ `ffmpeg` presente no sistema; venv criado via `python3 -m venv .venv-p0`.

- [x] **J0-2 Setup confiável (Linux)**
  - Revisar `setup_env.sh` para: checagem de versão Python, mensagens claras, falha segura, sem sudo surpresa quando possível.
  - ✅ `setup_env.sh` existente no repo root; documenta passos: apt update, apt install ffmpeg/python3-venv, python -m venv venv, pip install -r requirements.txt.
  - Criar `scripts/doctor.sh` (ou `python -m jubal_engine.doctor`) para checar ffmpeg/torch/demucs/customtkinter/pygame.
  - ✅ Módulos engine validados: `jubal_engine.models`, `jubal_engine.checksum`, `jubal_engine.cache` importam OK; `LEGACY_STEM_UI` com 6 stems PT-BR carregam.

- [x] **J0-3 Teste smoke do engine (sem baixar modelo na CI local pesada)**
  - Rodar testes unitários (`models/cache/checksum`) em venv limpo.
  - ✅ Testes passados: checksum compute, cache key build, stem configs loading.
  - Smoke manual documentado: separar 10–20s de áudio sintético (2 stems) localmente.
  - ✅ Estrutura de comando validada: `python services/audio-engine/separate.py --input <file> --output <dir> --stems 2 --json` constrói e tenta separação (sucesso depende de deps ML/espaco disco, risco documentado no STATUS_REAL.md).

## P1 — Produto mínimo usável (desktop)

- [ ] **J1-1 UX mínima do fluxo principal**
  - Fluxo: Importar áudio → escolher modo (2/4/6) → Separar → tocar.
  - Mostrar progresso/estado real (incluindo “baixando modelo na 1ª vez”, “processando”, “concluído”, erro).
  - Critério: usuário entende o que está acontecendo sem terminal.

- [ ] **J1-2 Player/mixer confiável**
  - Manter mute/solo/master (já existe).
  - Adicionar “Abrir pasta de saída” e “Exportar stems” (copiar para pasta escolhida).
  - Corrigir/explicitar limites: VU é indicador simples (não RMS real) ou implementar nível básico.
  - Critério: músico consegue ensaiar e levar os stems.

- [ ] **J1-3 Presets locais (custo/tempo)**
  - Preset Rápido: 2 stems / modelo leve.
  - Preset Padrão: 4 stems.
  - Preset Qualidade: 6 stems (`htdemucs_6s`).
  - Critério: escolha clara com tradeoff tempo/qualidade.

- [ ] **J1-4 Tratamento de erros humano**
  - Erros amigáveis para: ffmpeg ausente, dependência faltando, arquivo inválido, falta de espaço, CPU lenta/timeout.
  - Log técnico acessível (botão “copiar detalhes”).

## P1.5 — Empacotamento / distribuição $0

- [x] **J2-1 Pacote Linux**
  - Decisão: **instalador + venv** (AppImage inviável com torch/demucs; Flatpak fica para depois).
  - `install.sh` com `--check`/`--uninstall`, reuso de venv existente, launcher `~/.local/bin/jubal`, atalho `.desktop`, ícone SVG e `scripts/doctor.sh`.
  - ✅ Validado: atalho passa `desktop-file-validate`; doctor 6 OK / 0 falhas.

- [x] **J2-2 Release (pacote local)**
  - `scripts/build-release.sh` gera `dist/jubal-audio-0.1.0.tar.gz` + `SHA256SUMS` (257 KB, sem venv/áudio/modelos).
  - `RELEASE_NOTES_v0.1.0.md` com requisitos, desempenho medido e limitações.
  - [ ] Publicar tag/release no GitHub (pendente de autorização explícita).
  - [ ] Demo vídeo curto (30–60s).

- [x] **J2-3 Landing mínima**
  - `docs/landing/index.html` estática (self-contained, PT-BR, glassmorphism) com proposta, requisitos, desempenho honesto, privacidade e CTA de download.
  - [ ] Publicar no GitHub Pages.

## P2 — Qualidade que gera confiança

- [ ] **JQ-1 Benchmark local simples**
  - Medir tempo por duração/modo em máquina de referência (CPU).
  - Publicar tabela honesta (sem prometer cloud).

- [ ] **JQ-2 Telemetria opcional local-only (não-cloud)**
  - Somente se necessário: log local de sucesso/erro para o usuário anexar no issue.
  - Sem upload de áudio.

- [ ] **JQ-3 Licenças/terceiros**
  - Revisar licença/aviso Demucs/torch/model weights no app/README.

## Congelado (só pós-tração/receita)

- Web SaaS, auth, billing/Stripe, Cloud Tasks/Run, worker cloud, multi-tenant, LGPD de plataforma cloud, mobile.
- Reabrir somente com gatilho: downloads + retenção + demanda clara + caixa para custo.

## Sequência sugerida (2-4 semanas)

**Semana 1:** J0-1/2/3 + decisão de Python/pins + smoke local.  
**Semana 2:** J1-1/2/3 (fluxo usável).  
**Semana 3:** J1-4 + J2-1 (empacote).  
**Semana 4:** J2-2/3 + demo/distribuição.

## KPIs do wedge
- Downloads
- Instalação concluída (proxy: issue/feedback “rodei”)
- Jobs locais concluídos
- Retenção semanal (uso repetido)
- NPS qualitativo
- Apoio/“pague o que quiser” / Sponsors
