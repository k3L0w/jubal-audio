# Jubal Audio (Desktop Local v0.1)

**Separação de stems com IA no seu PC — offline, privado, custo zero por uso.**

> Status real (2026-12-10): **Wedge Desktop Local (Linux-first)**. Web/cloud estão congelados até tração/receita. Veja `STATUS_REAL.md`.

## O que é

Jubal é um app desktop local para músicos que querem separar músicas em stems (2/4/6) usando Demucs, sem enviar áudio para nuvem.

- **Diferencial:** 6 stems (`htdemucs_6s`), local-first, privacidade, PT-BR, sem assinatura.
- **Público:** músicos, produtores e estudo/ensaio.
- **Plataforma alvo v0.1:** Linux (Ubuntu/Ubuntu Studio) primeiro; Windows/Mac depois.

## O que funciona hoje (validado)

- Engine de separação: `services/audio-engine/jubal_engine` (Demucs 2/4/6, cache por checksum, CLI).
- UI desktop: `apps/desktop-legacy/app.py` (CustomTkinter + pygame) — importar, separar, tocar, mute/solo/master, exportar.
- Smoke real validado: 2 e 6 stems em música de 8 min 37 s; export conferido por md5; cache hit na 2ª execução.
- Desempenho medido (CPU): 6 stems ≈ **30 min 43 s** para 8 min 37 s de áudio.

## Limitações conhecidas (honestas)

- Instalação pesada (torch/demucs/ffmpeg) e download de modelo na 1ª execução.
- Sem AppImage/Flatpak nesta versão: instalador + venv.
- CPU-only é lento; GPU NVIDIA opcional acelera.
- `htdemucs_6s` é mais fraco em vocais que o modelo de 4 stems.
- Cloud/web (`apps/web`, `apps/api`) existem como scaffold histórico, mas **não são o produto v0.1**.

## Instalar (Linux)

```bash
tar -xzf jubal-audio-0.1.0.tar.gz
cd jubal-audio-0.1.0
./install.sh
```

O instalador reutiliza um venv válido existente, ou cria `.venv-desktop` e instala as dependências; cria o launcher `~/.local/bin/jubal` e o atalho “Jubal Audio” no menu.

```bash
./install.sh --check      # diagnóstico (ffmpeg, venv, módulos, disco)
./install.sh --uninstall  # remove atalhos (venv/stems preservados)
```

## Rodar localmente (dev)

```bash
git clone https://github.com/k3L0w/jubal-audio.git
cd jubal-audio
python3.10 -m venv .venv-desktop
source .venv-desktop/bin/activate
pip install -U pip
pip install -r requirements.txt
python app.py
```

CLI (headless):

```bash
python services/audio-engine/separate.py --input <arquivo.mp3> --output backend/output --stems 6 --json
```

## Demo (40s)

<video src="docs/demo/jubal-demo.mp4" controls muted playsinline width="860"></video>

> Demo real do app em Linux (captura de interface). Separação real já validada no J1 (6 stems, 8 min 37 s em CPU).

## Release

- Pacote: [GitHub Releases](https://github.com/k3L0w/jubal-audio/releases/latest) (`jubal-audio-0.1.0.tar.gz` + `SHA256SUMS`)
- Notas: `RELEASE_NOTES_v0.1.0.md`
- Gerar pacote local: `./scripts/build-release.sh` (saída em `dist/`)
- Landing: https://k3l0w.github.io/jubal-audio/

## Estrutura

```text
jubal-audio/
├── app.py                     # launcher desktop
├── apps/desktop-legacy/       # UI desktop local (CustomTkinter)
├── services/audio-engine/     # engine Demucs + CLI + testes
├── install.sh                 # instalador Linux
├── packaging/                 # ícone + .desktop
├── scripts/                   # doctor + build-release
├── docs/demo/                 # demo em vídeo
├── docs/landing/              # landing estática
├── STATUS_REAL.md             # estado real auditado
└── RELEASE_NOTES_v0.1.0.md
```

## Roadmap de verdade

- **J0 (feito):** auditoria + validação estrutural/engine.
- **J1 (feito):** UX vendável + presets + export + erros amigáveis + timer; smoke real 6 stems validado.
- **J2 (em andamento):** instalador Linux + atalho/ícone + release v0.1.0 + landing.
- **J3 (pós-tração/receita):** reavaliar cloud/web com limites de custo.

Backlog: `docs/BACKLOG_WEDGE_DESKTOP_V01.md`.

## Licença e terceiros

MIT (ver `LICENSE`). Demucs é da Meta (MIT). Pesos de modelo são baixados em runtime e não devem ser commitados.

## Origem

Evolução do protótipo local “RiffForge” (Antonio Pereira / VSH). Nome comercial atual: **Jubal Audio**.
