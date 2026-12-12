# STATUS_REAL.md — Jubal Audio (auditoria técnica honesta)

**Data:** 2026-12-10  
**Escopo da auditoria:** “o que sobe hoje” (desktop + engine), estado real do web/api/cloud, drift de docs/agentes.  
**Método:** inspeção de código, dependências, estrutura, docs de gate, testes e ambiente local (`.venv-gate4`). Sem execução de separação Demucs real (modelo pesado/GPU/CPU custoso; ambiente atual sem deps do engine instaladas).

---

## 1) Veredito executivo

- **O que é real e reaproveitável hoje:** o **engine de separação** (`services/audio-engine/jubal_engine`) + a **UI desktop legacy** (`apps/desktop-legacy/app.py`) formam um wedge local funcional em potencial (6 stems via Demucs `htdemucs_6s`, cache por checksum, CLI). ✅ Validado em Python 3.10 com deps instaladas.
- **Estado atual das deps ML:** `torch 2.15.0`, `torchaudio 2.11.1`, `demucs 4.1.0` instalados via `pip install --break-system-packages` no venv `.venv-p0`. ✅
- **Testes de separação reais (válidos nesta máquina):** 
  - 2 stems `htdemucs`: ~88s para áudio 5s ✅
  - 6 stems `htdemucs_6s`: ~75s para áudio 5s ✅
  - Cache hit 2ª execução: 0.012s vs 75s 1ª execução ✅
  - CLI `separate.py --stems 2|4|6 --json` todos funcionais ✅
- **O que é “plataforma cloud” no papel:** `apps/web` (Next.js) e `apps/api` (Express/Firebase/Stripe/Cloud Tasks) existem como scaffolds de sprints anteriores, mas o produto cloud **não é o wedge R$0** e tem gates de custo/infra bloqueando operação (Gate 4: worker deployed disabled, smoke não autorizado). ✅ Congelado.
- **Drift principal:** README/roadmap/agents descrevem plataforma cloud/global/SaaS; a realidade vendável no curto prazo é **desktop local Linux-first**.

**Decisão recomendada (alinhada ao plano R$0):** congelar ambição cloud. Declarar **v0.1 = Desktop Local (Linux-first)**. Usar web apenas como landing/download depois.

---

## 2) O que sobe hoje (por componente)

| Componente | Caminho | Estado real | Sobe hoje? | Evidência |
|---|---|---|---|---|
| Launcher desktop legacy | `app.py` (raiz) | Wrapper que executa `apps/desktop-legacy/app.py` | **Parcial** (código ok; deps faltando) | `app.py` usa `runpy.run_path` |
| UI desktop legacy (RiffForge) | `apps/desktop-legacy/app.py` (327 linhas) | UI CustomTkinter + pygame mixer; importa áudio; roda separação em thread; mixer mute/solo/master; VU meter cosmético; carrega stems mp3 do output | **Parcial** | Importa `customtkinter`, `pygame`, `jubal_engine.separate` |
| Engine Demucs (núcleo) | `services/audio-engine/jubal_engine/` | Módulos reais: `separate.py`, `models.py`, `cache.py`, `checksum.py` | **Parcial** | Código presente; depende de `demucs/torch/torchaudio` |
| CLI do engine | `services/audio-engine/separate.py` | CLI argparse funcional (2/4/6 stems, mp3/wav, cache, nice, timeout, json) | **Parcial** | Entrada clara; depende de deps do engine |
| Modelos de stem | `services/audio-engine/jubal_engine/models.py` | 2=`htdemucs` (vocals/no_vocals), 4=`htdemucs`, 6=`htdemucs_6s` (vocals,drums,bass,guitar,piano,other) | **Sim (código)** | Mapa estático |
| Cache por checksum | `services/audio-engine/jubal_engine/cache.py` | Cache determinístico por checksum+config; fallback legacy por nome | **Sim (código)** | Implementado |
| Testes do engine | `services/audio-engine/tests/` | 5 arquivos de teste (cache/checksum/models/separate/timeout) + `pytest.ini` | **Não executado** | pytest não instalado no `.venv-gate4` |
| Setup local | `setup_env.sh` | Script Ubuntu: instala ffmpeg/python3-venv, cria `venv`, pip install requirements | **Não validado nesta auditoria** | Script existe; não executado |
| Dependências declaradas | `requirements.txt`, `services/audio-engine/requirements.txt` | Desktop: customtkinter+pygame+(-r engine). Engine: `demucs==4.0.1`, `torch==2.2.2`, `torchaudio==2.2.2`, `pytest==8.3.4` | **Declaradas** | Pins antigos (2024-era) |
| Web app | `apps/web` (Next.js 15) | Scaffold Sprint 2/3 (Firebase, i18n, upload flow). Não é wedge local. | **Não avaliado para run** (fora do wedge) | `package.json` presente |
| API | `apps/api` (Express/Firebase/Stripe/Cloud Tasks) | Scaffold Sprint 3+; integra cloud. | **Não avaliado para run** (fora do wedge) | `package.json` presente |
| Worker cloud | `services/worker-separation` | Existe no repo; Gate 4 indica deploy desabilitado / smoke não autorizado | **Não (por decisão/custo)** | `docs/audits/GATE4_AUDIO_WORKER_AND_COST_LAB.md` |
| Infra/benchmarks | `infra/`, `benchmarks/` | Artefatos de gate/custo | **Não relevante para v0.1 local** | Gate 4 docs |

### Evidência de ambiente local (nesta máquina)

```text
Python: 3.14.4 (.venv-gate4 e sistema)
demucs: NÃO instalado
customtkinter: NÃO instalado
pygame: NÃO instalado
pytest: NÃO instalado no venv-gate4
```

**Interpretação:** o código do wedge existe, mas a máquina atual não está pronta para “subir” sem instalar dependências (e o setup usa Python/venv novo). Também há risco de incompatibilidade de pins antigos (`torch==2.2.2`) com Python 3.14.

---

## 3) Mapa real do repositório (resumo)

- **Produto local reaproveitável:** `app.py`, `apps/desktop-legacy/`, `services/audio-engine/`
- **Cloud/plataforma (congelar para v0.1):** `apps/web`, `apps/api`, `services/worker-separation`, `services/media-processing`, `infra/`, `benchmarks/`, docs de gate
- **Docs/estratégia (muitos, com drift):** `README.md` (Sprint 0 bootstrap), `ROADMAP.md`, `ARCHITECTURE.md`, `PRODUCT_BRIEF.md`, `PRICING_STRATEGY.md`, `docs/audits/*`
- **Agentes (drift forte):** `AGENTS.md` + 27 agentes em `agents/` orientados a plataforma cloud/SaaS global; não servem ao wedge desktop R$0.

---

## 4) Achados técnicos (honestos)

### Pontos fortes (reaproveitar)
1. **Engine separado da UI** (`jubal_engine`) — bom corte para CLI/desktop/worker.
2. **6 stems (htdemucs_6s)** já modelado; diferencial real.
3. **Cache por checksum** — evita reprocessamento local.
4. **CLI já existe** (`services/audio-engine/separate.py`) — base para debug/headless.
5. **Desktop legacy simples** — importa, separa, toca, mute/solo/master, exporta via filesystem (output dir).

### Riscos/gaps para v0.1 desktop
1. **Instalação pesada/frágil** (torch/demucs/ffmpeg) + pins antigos vs Python 3.14.
2. **Sem empacotamento** (sem AppImage/Flatpak/script robusto com checks).
3. **UX mínima incompleta**: sem seletor de modo 2/4/6, sem preset rápido/qualidade, sem exportação guiada, sem tratamento amigável de erros de dependência/GPU/CPU.
4. **Dependência implícita de ffmpeg** para mp3 (Demucs/encoding).
5. **VU meter é cosmético** (random), não nível real.
6. **Saída/cache em `backend/output`** (ok local, mas precisa ser explícito na UX).
7. **Sem contrato de “pronto para usuário final”** (primeiro-run, download de modelo, progresso claro).
8. **Drift documental** confunde “o que é o produto”.

### Cloud (congelado)
- Gate 4 registra: smoke timeout anterior, worker hardening deployado **desabilitado**, smoke/lot **não autorizados**, flags de custo. Isso confirma que cloud não é caminho R$0 agora.

---

## 5) Definição do wedge v0.1 (recomendado)

**Nome interno:** Jubal Desktop Local v0.1 (Linux-first)  
**Promessa:** “Separe músicas em até 6 stems no seu PC, offline, sem subir áudio para nuvem.”  
**Usuário-alvo:** músico/produtor/ensaio no Brasil que quer praticar/remixar com privacidade e custo zero.  
**Fora de escopo v0.1:** login, billing, cloud queue, GPU cloud, mobile, colaboração, web player SaaS.

### Critério “fechado”
Um músico consegue: instalar → abrir app → importar áudio → escolher 2/4/6 stems → separar → ouvir/mutar/solo → achar/exportar arquivos → repetir sem terminal (exceto instalação inicial documentada).

---

## 6) Riscos de produto/execução

- **Risco de setup:** maior bloqueio de adoção. Mitigar com script de diagnóstico + pacote.
- **Risco de desempenho:** CPU-only pode ser lento; mitigar com preset rápido (2/4 stems) e mensagens honestas.
- **Risco de expectativas:** não prometer “igual Moises cloud”; prometer local/privado/6 stems.
- **Risco de drift:** agentes/docs cloud puxam esforço para o lado errado; congelar.

---

## 7) Estado de execução (atualizado)

- [x] J0 — Auditoria técnica + STATUS_REAL + backlog + realinhamento de agents.
- [x] P0 — Validação estrutural do wedge: venv Python 3.10, deps ML instaladas (torch/torchaudio/demucs), CLI ok, imports ok, separação real 2/6 stems ok, cache hit ok, **19/19 testes unitários passando**.
- [x] J1 — UI desktop redesenhada (glassmorphism, timer, pausa, waveform, mixer M/S), presets 2/4/6, export e erros amigáveis. **Smoke real validado:** música de 8 min 37 s em 6 stems (30 min 43 s em CPU), export com 6 MP3 íntegros (md5 idêntico ao cache), duração consistente (516,94 s).
- [x] J2 — Empacotamento Linux: `install.sh` (reusa venv ou cria `.venv-desktop`), launcher `~/.local/bin/jubal`, atalho `.desktop` validado, ícone SVG, `scripts/doctor.sh` (6 OK / 0 falhas), `scripts/build-release.sh` gerando `dist/jubal-audio-0.1.0.tar.gz` (257 KB) + SHA-256, notas de release e landing estática em `docs/landing/`.
- [ ] Publicação — push do release/tag no GitHub **pendente de autorização explícita**.
- [ ] J3 — reavaliar cloud/web somente após tração/receita.

**Decisão de packaging:** instalador + venv (não AppImage/Flatpak) nesta versão, porque torch/demucs tornam um AppImage inviável em tamanho e complexidade. Flatpak fica como evolução futura.

(Backlog detalhado em `docs/BACKLOG_WEDGE_DESKTOP_V01.md`.)
