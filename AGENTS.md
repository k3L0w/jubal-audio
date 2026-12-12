# AGENTS.md — Jubal (fase Wedge Desktop Local v0.1)

> **Regra de realidade (2026-12-10):** Jubal está em modo **R$0 / desktop-local-first**.  
> Cloud/web/billing/mobile estão **CONGELADOS** até tração + receita.  
> Não criar trabalho de SaaS/cloud sem gate explícito de tração.

## Missão desta fase
Entregar o **Jubal Desktop Local v0.1 (Linux-first)**: separar áudio em 2/4/6 stems no PC do músico, offline, sem upload, sem custo por uso.

## Fonte de verdade
- `STATUS_REAL.md` — estado real auditado (o que sobe hoje).
- `docs/BACKLOG_WEDGE_DESKTOP_V01.md` — backlog enxuto do wedge.
- `services/audio-engine/` — engine real (Demucs).
- `apps/desktop-legacy/` — UI desktop reaproveitável.

## Agentes ativos (wedge)

| Agente | Responsabilidade | Entregáveis |
|---|---|---|
| **WEDGE_ORCHESTRATOR** | Priorizar, cortar escopo, sequenciar P0/P1/P2, manter foco R$0 | decisões, backlog, critérios de aceite |
| **DESKTOP_ENGINEER** | UI/UX do app local (CustomTkinter/pygame ou evolução), fluxo importar→separar→tocar→exportar | app usável sem terminal |
| **AUDIO_ENGINE_ENGINEER** | Engine Demucs, cache, presets, performance local, compatibilidade ffmpeg/torch | separação confiável, CLI, diagnósticos |
| **PACKAGING_RELEASE** | setup.sh/doctor, AppImage/Flatpak/.desktop, release GitHub, checksums | instalação reproduzível |
| **QA_LOCAL** | smoke tests, matriz Linux, casos de erro, validação de UX | evidência de “funciona na máquina limpa” |
| **DOCS_GROWTH** | README honesto, demo, landing estática, canais $0, licença/terceiros | distribuição e prova |

## Agentes congelados (não usar nesta fase)
Os agentes em `agents/*` (26 perfis cloud/SaaS: billing, stripe, cloud infra, auth, mobile, etc.) são **legado de planejamento cloud**. Manter arquivados para a Fase J3 (pós-tração/receita). Não orientar decisões do v0.1 por eles.

## Regras de execução

### Engenharia
- Mudança pequena, testável, reversível.
- Não quebrar o CLI do engine (`services/audio-engine/separate.py`).
- Não adicionar dependência cloud/SaaS.
- Preferir caminhos locais e offline.
- Pins de ML: alterar com cuidado e smoke test.

### Produto/UX
- Usuário final = músico, não dev.
- Mensagens honestas de progresso/erro.
- PT-BR primeiro na UI; EN opcional depois.
- Sem prometer parity com Moises.

### Segurança/privacidade
- Áudio do usuário fica local por padrão.
- Sem telemetria remota no v0.1 (logs locais apenas).
- Não commitar áudio, modelos, outputs, segredos.

### Git
- Branches pequenas (`feat/`, `fix/`, `chore/`, `docs/`).
- Não commitar `venv/`, `.venv*`, `backend/output/*`, modelos, arquivos grandes.
- Validar antes de merge: smoke local + testes unitários do engine quando aplicável.

## Definition of Ready (tarefa)
- Problema claro.
- Impacto no usuário músico.
- Critério de aceite testável.
- Sem dependência cloud.

## Definition of Done (tarefa)
- Funciona localmente (ou limitação documentada).
- Sem regressão no fluxo importar→separar→tocar.
- Docs atualizadas (`STATUS_REAL.md`/README/backlog) quando necessário.
- Evidência: comando, screenshot ou descrição de smoke.

## Roteamento rápido
- **Bug no split/cache/modelo** → AUDIO_ENGINE_ENGINEER + QA_LOCAL
- **UI/travamento/fluxo** → DESKTOP_ENGINEER + QA_LOCAL
- **Instalação/empacote/release** → PACKAGING_RELEASE + QA_LOCAL
- **Mensagem/README/demo** → DOCS_GROWTH + WEDGE_ORCHESTRATOR
- **Escopo creep cloud** → WEDGE_ORCHESTRATOR (dizer não)
