# Jubal Audio v0.1.0 — Desktop Local (Linux)

**Data:** 2026-12-12  
**Tipo:** primeira release do wedge desktop local (R$0, offline, sem cloud).

## O que é

Jubal Audio separa músicas em **2, 4 ou 6 stems** no seu computador usando Demucs (`htdemucs` / `htdemucs_6s`), com cache local por checksum e interface desktop em PT-BR.

**Privacidade:** o áudio não sai da máquina. Sem login, sem upload, sem assinatura.

## Destaques

- Stems de 6 faixas: vocais, bateria, baixo, guitarra, teclado/piano, outros.
- Fluxo completo: importar → escolher preset → separar → tocar/mutar/solo → exportar.
- Cache por checksum: reimportar o mesmo áudio no mesmo modo é instantâneo.
- Timer de processamento e status honesto (inclui aviso de 1ª execução).
- Player com pausar/retomar, waveform visual e mixer por stem.
- Diálogo de arquivos embutido (não depende do seletor nativo do sistema).

## Instalação (Linux)

```bash
tar -xzf jubal-audio-0.1.0.tar.gz
cd jubal-audio-0.1.0   # nome da pasta extraída
./install.sh
```

O instalador:

1. reutiliza venv válido existente (`.venv-desktop`, `.venv-p0` ou `venv`), se houver;
2. caso contrário cria `.venv-desktop` e instala dependências (download pesado na 1ª vez);
3. cria o launcher `~/.local/bin/jubal`;
4. instala o atalho “Jubal Audio” no menu de aplicativos e o ícone.

Diagnóstico: `./install.sh --check`  
Desinstalar atalhos: `./install.sh --uninstall` (venv e stems são preservados).

## Requisitos

- Linux (testado em KDE Plasma / Ubuntu-like).
- Python 3.10–3.12.
- `ffmpeg` no sistema (`sudo apt install ffmpeg`).
- Espaço em disco: ~5 GB para dependências + modelos, além do espaço dos stems.
- CPU: funciona; GPU NVIDIA opcional acelera bastante.

## Desempenho medido (CPU, referência)

- Máquina de teste: notebook (CPU-only).
- Música de **8 min 37 s**, preset **Qualidade (6 stems)**: **30 min 43 s**.
- Mesmo áudio em 2 stems: ~41 min em uma execução anterior (variação depende da carga da máquina).
- Cache hit: conclusão em **segundos**.

> Expectativa honesta: CPU-only é lento. Para testes rápidos, use clipes curtos e o preset Rápido (2 stems).

## Limitações conhecidas

- UI desktop Linux-first; Windows/macOS ainda não empacotados.
- `htdemucs_6s` é mais fraco em vocais que o modelo de 4 stems; a qualidade varia por música.
- Sem AppImage/Flatpak nesta versão (instalador + venv).
- Sem cancelamento de job em andamento.
- Primeira execução baixa o modelo Demucs e pode demorar.

## Estrutura do pacote

```text
app.py                     # launcher desktop
apps/desktop-legacy/       # UI
services/audio-engine/     # engine Demucs + CLI
install.sh                 # instalador Linux
packaging/                 # ícone + .desktop
scripts/doctor.sh          # diagnóstico
scripts/build-release.sh   # gera este tarball
docs/landing/              # landing estática
STATUS_REAL.md             # estado real auditado
```

## Verificação

```bash
sha256sum -c SHA256SUMS
```

## Licença

MIT (`LICENSE`). Demucs é MIT (Meta AI Research). Pesos de modelo são baixados em runtime e não são distribuídos neste pacote.
