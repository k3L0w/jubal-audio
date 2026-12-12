#!/usr/bin/env bash
# Jubal Audio — instalador local (Linux).
# Cria/reusa venv, instala launcher em ~/.local/bin e atalho de aplicativo.
#
# Uso:
#   ./install.sh                 # instala
#   ./install.sh --check         # só diagnóstico
#   ./install.sh --venv DIR      # usa venv específico
#   ./install.sh --no-desktop    # instala só o launcher CLI/desktop
#   ./install.sh --uninstall     # remove launcher/atalho/ícone
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_OVERRIDE=""
NO_DESKTOP=0
MODE="install"

usage() {
  sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --check) MODE="check"; shift ;;
    --uninstall) MODE="uninstall"; shift ;;
    --no-desktop) NO_DESKTOP=1; shift ;;
    --venv) VENV_OVERRIDE="${2:-}"; shift 2 ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Opção desconhecida: $1"; usage; exit 1 ;;
  esac
done

if [[ "$MODE" == "check" ]]; then
  exec "$REPO_ROOT/scripts/doctor.sh" ${VENV_OVERRIDE:+--venv "$VENV_OVERRIDE"}
fi

LAUNCHER_DIR="$HOME/.local/bin"
LAUNCHER="$LAUNCHER_DIR/jubal"
APP_DIR="$HOME/.local/share/applications"
ICON_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"
DESKTOP_FILE="$APP_DIR/jubal.desktop"
ICON_FILE="$ICON_DIR/jubal.svg"

if [[ "$MODE" == "uninstall" ]]; then
  rm -f "$LAUNCHER" "$DESKTOP_FILE" "$ICON_FILE"
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
  echo "Jubal removido dos atalhos. (Venv e stems preservados.)"
  exit 0
fi

venv_has_deps() {
  local py="$1/bin/python"
  [[ -x "$py" ]] || return 1
  "$py" - >/dev/null 2>&1 <<'PY'
import importlib.util
mods = ("demucs", "torch", "torchaudio", "customtkinter", "pygame", "numpy")
raise SystemExit(0 if all(importlib.util.find_spec(m) for m in mods) else 1)
PY
}

find_python() {
  for candidate in python3.10 python3.11 python3.12 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
      command -v "$candidate"
      return 0
    fi
  done
  return 1
}

echo "== Jubal Audio — instalação local =="
echo "Repo: $REPO_ROOT"

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "[AVISO] ffmpeg não encontrado. Instale com: sudo apt install ffmpeg"
fi

VENV=""
if [[ -n "$VENV_OVERRIDE" ]]; then
  if venv_has_deps "$VENV_OVERRIDE"; then
    VENV="$VENV_OVERRIDE"
  else
    echo "[ERRO] O venv indicado não tem todas as dependências: $VENV_OVERRIDE"
    exit 1
  fi
else
  for candidate in "$REPO_ROOT/.venv-desktop" "$REPO_ROOT/.venv-p0" "$REPO_ROOT/venv"; do
    if venv_has_deps "$candidate"; then
      VENV="$candidate"
      echo "[OK] Reutilizando venv existente: $VENV"
      break
    fi
  done
fi

if [[ -z "$VENV" ]]; then
  PYTHON_BIN="$(find_python)" || { echo "[ERRO] Python 3.10+ não encontrado."; exit 1; }
  VENV="$REPO_ROOT/.venv-desktop"
  echo "[..] Criando venv em $VENV com $PYTHON_BIN"
  "$PYTHON_BIN" -m venv "$VENV"
  "$VENV/bin/python" -m pip install --upgrade pip
  echo "[..] Instalando dependências (pode demorar e baixar vários GB na 1ª vez)..."
  "$VENV/bin/python" -m pip install -r "$REPO_ROOT/requirements.txt"
fi

if ! venv_has_deps "$VENV"; then
  echo "[ERRO] Dependências incompletas no venv $VENV"
  exit 1
fi

mkdir -p "$LAUNCHER_DIR"
cat > "$LAUNCHER" <<EOF
#!/usr/bin/env bash
cd "$REPO_ROOT"
exec "$VENV/bin/python" "$REPO_ROOT/app.py" "\$@"
EOF
chmod +x "$LAUNCHER"
echo "[OK] Launcher: $LAUNCHER"

if [[ "$NO_DESKTOP" -eq 0 ]]; then
  mkdir -p "$APP_DIR" "$ICON_DIR"
  cp "$REPO_ROOT/packaging/jubal.svg" "$ICON_FILE"
  sed -e "s|@EXEC@|$LAUNCHER|g" -e "s|@ICON@|jubal|g" \
    "$REPO_ROOT/packaging/jubal.desktop.in" > "$DESKTOP_FILE"
  chmod 644 "$DESKTOP_FILE" "$ICON_FILE"
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
  echo "[OK] Atalho: $DESKTOP_FILE"
fi

echo
echo "Instalação concluída."
echo "Abra pelo menu de aplicativos (Jubal Audio) ou rode: jubal"
echo "Diagnóstico: ./install.sh --check"
