#!/usr/bin/env bash
# Jubal Audio — diagnóstico local do wedge desktop.
# Uso: ./scripts/doctor.sh [--venv CAMINHO]
set -u

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="${1:-}"
if [[ "${VENV:-}" == "--venv" ]]; then
  VENV="${2:-}"
fi
if [[ -z "$VENV" ]]; then
  for candidate in "$REPO_ROOT/.venv-desktop" "$REPO_ROOT/.venv-p0" "$REPO_ROOT/venv"; do
    if [[ -x "$candidate/bin/python" ]]; then VENV="$candidate"; break; fi
  done
fi

ok=0
warn=0
fail=0

pass() { echo "  [OK]   $1"; ok=$((ok+1)); }
warnf() { echo "  [AVISO] $1"; warn=$((warn+1)); }
failf() { echo "  [FALHA] $1"; fail=$((fail+1)); }

echo "== Jubal Audio — doctor =="
echo "Repo: $REPO_ROOT"
echo

echo "-- Sistema --"
if command -v ffmpeg >/dev/null 2>&1; then
  pass "ffmpeg: $(ffmpeg -version 2>/dev/null | head -1 | cut -d' ' -f1-3)"
else
  failf "ffmpeg ausente. Instale: sudo apt install ffmpeg"
fi
if command -v ffprobe >/dev/null 2>&1; then pass "ffprobe presente"; else warnf "ffprobe ausente (alguns recursos de validação ficam limitados)"; fi
if command -v xdg-open >/dev/null 2>&1; then pass "xdg-open presente"; else warnf "xdg-open ausente (botão 'abrir pasta' usará fallback)"; fi

echo
echo "-- Python / venv --"
if [[ -n "$VENV" && -x "$VENV/bin/python" ]]; then
  PY_VER="$("$VENV/bin/python" --version 2>&1)"
  pass "venv: $VENV ($PY_VER)"
  "$VENV/bin/python" - <<'PY'
import importlib.util, sys
missing = []
for mod in ("demucs", "torch", "torchaudio", "customtkinter", "pygame", "numpy"):
    if importlib.util.find_spec(mod) is None:
        missing.append(mod)
if missing:
    print("  [FALHA] módulos ausentes: " + ", ".join(missing))
    sys.exit(1)
print("  [OK]   módulos de separação e UI presentes")
PY
  if [[ $? -ne 0 ]]; then fail=$((fail+1)); else ok=$((ok+1)); fi
else
  failf "nenhum venv utilizável encontrado (procurei .venv-desktop, .venv-p0, venv). Rode ./install.sh"
fi

echo
echo "-- Disco --"
AVAIL_KB="$(df -Pk "$REPO_ROOT" | awk 'NR==2 {print $4}')"
AVAIL_GB=$((AVAIL_KB / 1024 / 1024))
if [[ "$AVAIL_GB" -ge 10 ]]; then
  pass "espaço livre: ${AVAIL_GB} GiB"
elif [[ "$AVAIL_GB" -ge 4 ]]; then
  warnf "espaço livre: ${AVAIL_GB} GiB (modelos + stems podem ocupar vários GiB)"
else
  failf "espaço livre: ${AVAIL_GB} GiB (insuficiente para modelos/stems)"
fi

echo
echo "Resumo: $ok OK, $warn aviso(s), $fail falha(s)"
if [[ "$fail" -gt 0 ]]; then
  exit 1
fi
exit 0
