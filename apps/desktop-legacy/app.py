"""
Legacy desktop mixer — RiffForge v1.3 (frozen reference).

Commercial product: Jubal Audio by VSH (cloud-first).
This app is preserved for local development and UX reference only.
"""

from __future__ import annotations

import math
import os
import random
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import customtkinter as ctk
import pygame
import tkinter as tk
import tkinter.font as tkfont

# Repo root: apps/desktop-legacy/app.py → ../../
REPO_ROOT = Path(__file__).resolve().parents[2]
ENGINE_ROOT = REPO_ROOT / "services" / "audio-engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from jubal_engine.models import LEGACY_STEM_UI, get_stem_config  # noqa: E402
from jubal_engine.separate import separate_audio  # noqa: E402

OUTPUT_ROOT = REPO_ROOT / "backend" / "output"

PRESETS: dict[str, int] = {
    "Rápido (2 stems)": 2,
    "Padrão (4 stems)": 4,
    "Qualidade (6 stems)": 6,
}
DEFAULT_PRESET = "Qualidade (6 stems)"

STEM_UI_FALLBACK: dict[str, dict[str, str]] = {
    "no_vocals": {"name": "🎶 INSTRUMENTAL", "color": "#00ffcc"},
}


def pick_ui_font(root) -> str:
    """Escolhe a fonte mais próxima do estilo Apple disponível no sistema."""
    try:
        families = set(tkfont.families(root))
    except Exception:
        families = set()
    for name in (
        "SF Pro Display",
        "SF Pro Text",
        "SF Pro",
        "Inter",
        "Inter Display",
        "Helvetica Neue",
        "Arial",
    ):
        if name in families:
            return name
    return "Arial"


def get_stem_ui(stem: str) -> dict[str, str]:
    """Return UI metadata for a stem, with PT-BR fallback."""
    if stem in LEGACY_STEM_UI:
        return LEGACY_STEM_UI[stem]
    return STEM_UI_FALLBACK.get(stem, {"name": f"🎵 {stem.upper()}", "color": "#888888"})


# --- Visual system (glass audio player) ------------------------------------
COLOR_BG_TOP = "#071018"
COLOR_BG_BOTTOM = "#130B22"
COLOR_CARD = "#121824"
COLOR_CARD_ALT = "#171C28"
COLOR_STROKE = "#1E2A38"
COLOR_TRACK = "#1E2A38"
COLOR_CYAN = "#00E5FF"
COLOR_CYAN_HOVER = "#5CF2FF"
COLOR_VIOLET = "#7C3AED"
COLOR_TEXT = "#E8F1F5"
COLOR_MUTED = "#7D8CA3"
COLOR_AMBER = "#FFC857"
COLOR_RED = "#FF5C7A"
COLOR_YELLOW = "#FFD166"
COLOR_BTN = "#1A2330"
COLOR_BTN_HOVER = "#243244"

# New accents keep the stem colors readable against the dark glass cards.
STEM_ACCENTS: dict[str, str] = {
    "vocals": "#FF6EC7",
    "drums": "#00E5FF",
    "bass": "#2EE6C8",
    "guitar": "#FFD166",
    "piano": "#9B6CFF",
    "other": "#7C3AED",
    "no_vocals": "#2EE6C8",
}


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)


def _mix_hex(start: str, end: str, amount: float) -> str:
    amount = max(0.0, min(1.0, amount))
    r1, g1, b1 = _hex_to_rgb(start)
    r2, g2, b2 = _hex_to_rgb(end)
    red = round(r1 + (r2 - r1) * amount)
    green = round(g1 + (g2 - g1) * amount)
    blue = round(b1 + (b2 - b1) * amount)
    return f"#{red:02x}{green:02x}{blue:02x}"


def _stem_accent(stem: str, fallback: str) -> str:
    return STEM_ACCENTS.get(stem, fallback)


def _stem_display_name(name: str) -> str:
    """Drop the leading emoji from engine labels for a cleaner UI."""
    parts = name.strip().split(" ", 1)
    if parts and not parts[0].isascii():
        return parts[1] if len(parts) > 1 else parts[0]
    return name.strip()


def make_card(parent, **kwargs) -> ctk.CTkFrame:
    """Create a translucent-looking glass card."""
    options = {
        "fg_color": COLOR_CARD,
        "corner_radius": 18,
        "border_width": 1,
        "border_color": COLOR_STROKE,
    }
    options.update(kwargs)
    return ctk.CTkFrame(parent, **options)


class GradientCanvas(tk.Canvas):
    """Full-window canvas with a subtle petrol-to-violet gradient."""

    def __init__(self, master, **kwargs) -> None:
        super().__init__(
            master,
            highlightthickness=0,
            bd=0,
            bg=COLOR_BG_TOP,
            **kwargs,
        )
        self._drawn_size: tuple[int, int] = (0, 0)
        self.bind("<Configure>", self._draw_gradient)

    def _draw_gradient(self, _event=None) -> None:
        width = self.winfo_width()
        height = self.winfo_height()
        if width < 2 or height < 2 or (width, height) == self._drawn_size:
            return
        self._drawn_size = (width, height)
        self.delete("gradient")
        steps = 64
        for index in range(steps):
            amount = index / max(1, steps - 1)
            y0 = int(height * index / steps)
            y1 = int(height * (index + 1) / steps) + 1
            self.create_rectangle(
                0,
                y0,
                width,
                y1,
                fill=_mix_hex(COLOR_BG_TOP, COLOR_BG_BOTTOM, amount),
                outline="",
                tags="gradient",
            )
        self.tag_lower("gradient")


AUDIO_EXTENSIONS = {
    ".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac",
    ".opus", ".wma", ".aiff", ".aif", ".m4b",
}


class FileBrowserDialog(tk.Toplevel):
    """Navegador de arquivos/pastas embutido (não depende do diálogo nativo)."""

    def __init__(self, master, *, title: str, initial_dir: str, mode: str = "file") -> None:
        super().__init__(master)
        self.title(title)
        self.geometry("760x560")
        self.configure(bg="#12121a")
        self.mode = mode
        self.result: str | None = None
        self._items: list[tuple[Path, bool]] = []

        current = Path(initial_dir).expanduser()
        self._current = current if current.is_dir() else Path.home()

        self.transient(master)
        self.grab_set()

        top = tk.Frame(self, bg="#12121a")
        top.pack(fill="x", padx=10, pady=8)

        tk.Button(top, text="⬆ Subir", command=self.go_up, bg="#2a2a38", fg="white").pack(side="left")
        tk.Button(top, text="🏠 Home", command=self.go_home, bg="#2a2a38", fg="white").pack(side="left", padx=(6, 10))

        self.path_var = tk.StringVar(master=self, value=str(self._current))
        entry = tk.Entry(top, textvariable=self.path_var, bg="#1c1c26", fg="white", insertbackground="white")
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda _e: self.go_to_entry())
        tk.Button(top, text="Ir", command=self.go_to_entry, bg="#7000ff", fg="white").pack(side="left", padx=(6, 0))

        mid = tk.Frame(self, bg="#12121a")
        mid.pack(fill="both", expand=True, padx=10)
        scroll = tk.Scrollbar(mid)
        scroll.pack(side="right", fill="y")
        self.listbox = tk.Listbox(
            mid, bg="#1c1c26", fg="white", selectbackground="#7000ff",
            activestyle="none", yscrollcommand=scroll.set,
        )
        self.listbox.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.listbox.yview)
        self.listbox.bind("<Double-Button-1>", self.on_double_click)
        self.listbox.bind("<Return>", self.on_enter)

        bottom = tk.Frame(self, bg="#12121a")
        bottom.pack(fill="x", padx=10, pady=8)
        self.show_all = tk.BooleanVar(master=self, value=False)
        tk.Checkbutton(
            bottom, text="Mostrar todos os arquivos", variable=self.show_all,
            command=self.refresh, bg="#12121a", fg="#b8b8c8", selectcolor="#1c1c26",
            activebackground="#12121a", activeforeground="white",
        ).pack(side="left")
        tk.Button(bottom, text="Cancelar", command=self.cancel, bg="#2a2a38", fg="white").pack(side="right")
        select_text = "Usar esta pasta" if mode == "directory" else "Selecionar"
        tk.Button(bottom, text=select_text, command=self.on_select_button, bg="#00ffcc", fg="black").pack(side="right", padx=(0, 8))

        self.status = tk.Label(self, text="", bg="#12121a", fg="#ffcc66")
        self.status.pack(fill="x", padx=10, pady=(0, 6))

        self.refresh()
        self.listbox.focus_set()

    # --- navegação -----------------------------------------------------
    def navigate(self, target: Path) -> None:
        try:
            target = target.expanduser().resolve()
        except Exception:
            return
        if not target.is_dir():
            self.status.config(text=f"Pasta inválida: {target}")
            return
        self._current = target
        self.path_var.set(str(target))
        self.refresh()

    def go_up(self) -> None:
        self.navigate(self._current.parent)

    def go_home(self) -> None:
        self.navigate(Path.home())

    def go_to_entry(self) -> None:
        raw = self.path_var.get().strip()
        if not raw:
            return
        self.navigate(Path(raw))

    # --- listagem ------------------------------------------------------
    def refresh(self) -> None:
        self.status.config(text="")
        self.listbox.delete(0, tk.END)
        self._items = []
        entries: list[tuple[Path, bool]] = []

        try:
            for entry in os.scandir(self._current):
                try:
                    is_dir = entry.is_dir(follow_symlinks=False)
                except OSError:
                    continue
                path = Path(entry.path)
                if is_dir:
                    entries.append((path, True))
                else:
                    if self.mode == "directory":
                        continue
                    if not self.show_all.get() and path.suffix.lower() not in AUDIO_EXTENSIONS:
                        continue
                    entries.append((path, False))
        except PermissionError:
            self.status.config(text=f"Sem permissão para ler: {self._current}")
            return
        except OSError as exc:
            self.status.config(text=f"Erro ao abrir pasta: {exc}")
            return

        entries.sort(key=lambda item: (not item[1], item[0].name.lower()))

        if self._current.parent != self._current:
            self.listbox.insert(tk.END, "📁 ..")
            self._items.append((self._current.parent, True))

        for path, is_dir in entries:
            prefix = "📁" if is_dir else "🎵"
            self.listbox.insert(tk.END, f"{prefix} {path.name}")
            self._items.append((path, is_dir))

    # --- seleção -------------------------------------------------------
    def _selected_item(self) -> tuple[Path, bool] | None:
        selection = self.listbox.curselection()
        if not selection:
            return None
        index = selection[0]
        if index >= len(self._items):
            return None
        return self._items[index]

    def on_double_click(self, _event=None) -> None:
        item = self._selected_item()
        if not item:
            return
        path, is_dir = item
        if is_dir:
            self.navigate(path)
        elif self.mode == "file":
            self.finish(str(path))

    def on_enter(self, _event=None) -> None:
        self.on_double_click()

    def on_select_button(self) -> None:
        if self.mode == "directory":
            self.finish(str(self._current))
            return
        item = self._selected_item()
        if not item:
            self.status.config(text="Selecione um arquivo de áudio (duplo clique).")
            return
        path, is_dir = item
        if is_dir:
            self.navigate(path)
        else:
            self.finish(str(path))

    def finish(self, value: str) -> None:
        self.result = value
        self.destroy()

    def cancel(self) -> None:
        self.result = None
        self.destroy()


def format_duration(seconds: float) -> str:
    """Formata segundos em texto curto PT-BR (ex.: 41 min 25 s)."""
    if seconds is None:
        return "tempo desconhecido"
    total = int(round(float(seconds)))
    if total < 1:
        return "menos de 1 s"
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours} h {minutes:02d} min"
    if minutes:
        return f"{minutes} min {secs:02d} s"
    return f"{secs} s"


def format_error_message(exc: Exception) -> str:
    """Return a friendly PT-BR message for common separation errors."""
    raw = f"{exc}"
    lower = raw.lower()
    if isinstance(exc, ModuleNotFoundError):
        missing = getattr(exc, "name", None) or raw
        return (
            "Dependências de separação não instaladas "
            f"(módulo ausente: {missing}). "
            "Rode o setup_env.sh ou instale demucs/torch."
        )
    if "no module named" in lower and ("demucs" in lower or "torch" in lower):
        return (
            "Dependências de separação não instaladas (demucs/torch). "
            "Rode o setup_env.sh ou instale demucs/torch."
        )
    if "ffmpeg" in lower or "ffprobe" in lower:
        return (
            "FFmpeg não encontrado. Instale o FFmpeg no sistema "
            "(ex.: sudo apt install ffmpeg)."
        )
    return raw


class LegacyDesktopApp(ctk.CTk):
    """RiffForge-era desktop UI wired to the extracted Jubal separation engine."""

    def __init__(self) -> None:
        super().__init__()

        self.font_family = pick_ui_font(self)

        self.title("Jubal Audio — Desktop Local v0.1")
        self.geometry("860x740")
        self.minsize(820, 680)
        self.configure(fg_color=COLOR_BG_TOP)

        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)

        self.master_gain = 1.0
        self.solo_track: str | None = None
        self.muted_tracks: set[str] = set()
        self.stem_mode: int = PRESETS[DEFAULT_PRESET]
        self.stem_configs: dict[str, dict[str, str]] = {}

        self.channels: dict[str, pygame.mixer.Channel] = {}
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.vu_meters: dict[str, ctk.CTkProgressBar] = {}
        self.volume_sliders: dict[str, ctk.CTkSlider] = {}
        self.mute_buttons: dict[str, ctk.CTkButton] = {}
        self.solo_buttons: dict[str, ctk.CTkButton] = {}

        self.selected_path = ""
        self.song_name = ""
        self.output_dir = OUTPUT_ROOT
        self.last_output_dir: Path | None = None
        self.last_result = None
        self._sep_start: float | None = None
        self._is_processing = False
        self._progress_pct: float = 0.0
        self._paused = False
        self._wave_phase = 0.0

        # Full-window backdrop. Widgets are direct children of this canvas so
        # the gradient remains visible between the glass cards.
        self.bg_canvas = GradientCanvas(self)
        self.bg_canvas.pack(fill="both", expand=True)

        self._build_ui()
        self.rebuild_mixer(self.stem_mode)
        self.update_vu_loop()
        self._animate_waveform()

    # --- visual construction -------------------------------------------
    def _build_ui(self) -> None:
        self._build_header()
        self._build_mode_card()
        self._build_status_card()
        self._build_transport_card()
        # Reserve the footer at the bottom before the expandable mixer.
        self._build_actions()
        self._build_mixer_card()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self.bg_canvas, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(10, 1))

        brand = ctk.CTkFrame(header, fg_color="transparent")
        brand.pack(side="left")
        ctk.CTkLabel(
            brand,
            text="JUBAL",
            font=("Impact", 40, "italic"),
            text_color=COLOR_CYAN,
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand,
            text="DESKTOP LOCAL  •  v0.1",
            font=(self.font_family, 10, "bold"),
            text_color=COLOR_MUTED,
            height=14,
        ).pack(anchor="w", pady=(0, 2))

        badge = ctk.CTkFrame(
            header,
            fg_color="#0C2028",
            corner_radius=999,
            border_width=1,
            border_color="#18414C",
        )
        badge.pack(side="right", pady=(14, 0))
        self.badge_label = ctk.CTkLabel(
            badge,
            text="● OFFLINE  •  6 STEMS",
            font=(self.font_family, 10, "bold"),
            text_color=COLOR_CYAN,
            height=14,
        )
        self.badge_label.pack(padx=14, pady=7)

    def _build_mode_card(self) -> None:
        self.mode_frame = make_card(self.bg_canvas)
        self.mode_frame.pack(fill="x", padx=18, pady=(2, 4))

        inner = ctk.CTkFrame(self.mode_frame, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=12)

        left = ctk.CTkFrame(inner, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            left,
            text="MODO DE SEPARAÇÃO",
            font=(self.font_family, 9, "bold"),
            text_color=COLOR_MUTED,
            height=14,
        ).pack(anchor="w")

        row = ctk.CTkFrame(left, fg_color="transparent")
        row.pack(fill="x", pady=(4, 0))

        self.mode_selector = ctk.CTkOptionMenu(
            row,
            values=list(PRESETS.keys()),
            command=self.on_mode_change,
            fg_color=COLOR_CARD_ALT,
            button_color="#21384A",
            button_hover_color=COLOR_CYAN,
            text_color=COLOR_TEXT,
            dropdown_fg_color=COLOR_CARD_ALT,
            dropdown_hover_color="#23364A",
            dropdown_text_color=COLOR_TEXT,
            font=(self.font_family, 11, "bold"),
            width=210,
            height=32,
            corner_radius=10,
        )
        self.mode_selector.set(DEFAULT_PRESET)
        self.mode_selector.pack(side="left")

        self.mode_hint = ctk.CTkLabel(
            row,
            text="6 stems: voz, bateria, baixo, guitarra, teclado, outros",
            text_color=COLOR_MUTED,
            font=(self.font_family, 10),
            anchor="w",
            justify="left",
            wraplength=330,
            height=16,
        )
        self.mode_hint.pack(side="left", padx=(14, 0), fill="x", expand=True)

        self.select_button = ctk.CTkButton(
            inner,
            text="IMPORTAR ÁUDIO",
            command=self.select_file,
            fg_color=COLOR_CYAN,
            hover_color=COLOR_CYAN_HOVER,
            text_color="#041016",
            font=(self.font_family, 12, "bold"),
            width=180,
            height=44,
            corner_radius=12,
        )
        self.select_button.pack(side="right", padx=(14, 0))

    def _build_status_card(self) -> None:
        card = make_card(self.bg_canvas, corner_radius=16)
        card.pack(fill="x", padx=18, pady=4)

        self.progress_bar = ctk.CTkProgressBar(
            card,
            height=6,
            corner_radius=3,
            progress_color=COLOR_CYAN,
            fg_color=COLOR_TRACK,
        )
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", padx=16, pady=(13, 7))

        self.status_label = ctk.CTkLabel(
            card,
            text="Status: Pronto",
            text_color=COLOR_CYAN,
            font=(self.font_family, 11, "bold"),
            anchor="center",
            justify="center",
            wraplength=780,
            height=34,
        )
        self.status_label.pack(fill="x", padx=16, pady=(0, 8))

    def _build_transport_card(self) -> None:
        card = make_card(self.bg_canvas)
        card.pack(fill="x", padx=18, pady=4)

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=12)

        left = ctk.CTkFrame(inner, fg_color="transparent")
        left.pack(side="left")

        ctk.CTkLabel(
            left,
            text="TRANSPORTE",
            font=(self.font_family, 9, "bold"),
            text_color=COLOR_MUTED,
            height=14,
        ).pack(anchor="w")

        self.master_btns = ctk.CTkFrame(left, fg_color="transparent")
        self.master_btns.pack(pady=(4, 0))

        self.play_button, _ = self._transport_control(
            self.master_btns,
            "\u25B6\uFE0E",
            "TOCAR",
            self._on_play_clicked,
            fg_color=COLOR_CYAN,
            hover_color=COLOR_CYAN_HOVER,
            text_color="#041016",
            border_color=COLOR_CYAN,
        )
        self.pause_button, self.pause_caption = self._transport_control(
            self.master_btns,
            "\u275A\u275A",
            "PAUSAR",
            self._toggle_pause,
            fg_color=COLOR_BTN,
            hover_color=COLOR_BTN_HOVER,
            text_color=COLOR_CYAN,
            border_color="#2A4050",
            glyph_size=13,
        )
        self.stop_button, _ = self._transport_control(
            self.master_btns,
            "\u25A0",
            "PARAR",
            self._on_stop_clicked,
            fg_color="#2A1620",
            hover_color="#3A1E2A",
            text_color=COLOR_RED,
            border_color="#5A2A3A",
            glyph_size=15,
        )

        wave = ctk.CTkFrame(inner, fg_color="transparent")
        wave.pack(side="left", fill="both", expand=True, padx=(22, 0))

        wave_header = ctk.CTkFrame(wave, fg_color="transparent")
        wave_header.pack(fill="x")
        ctk.CTkLabel(
            wave_header,
            text="WAVEFORM",
            font=(self.font_family, 9, "bold"),
            text_color=COLOR_MUTED,
            height=14,
        ).pack(side="left")
        ctk.CTkLabel(
            wave_header,
            text="MONITOR VISUAL",
            font=(self.font_family, 9),
            text_color="#4B5E73",
            height=14,
        ).pack(side="right")

        self.waveform_canvas = tk.Canvas(
            wave,
            height=50,
            bg=COLOR_CARD,
            highlightthickness=0,
            bd=0,
        )
        self.waveform_canvas.pack(fill="both", expand=True, pady=(4, 0))
        self.waveform_canvas.bind("<Configure>", lambda _event: self._draw_waveform())

    def _transport_control(
        self,
        parent,
        glyph: str,
        caption: str,
        command,
        *,
        fg_color: str,
        hover_color: str,
        text_color: str,
        border_color: str,
        glyph_size: int = 18,
    ) -> tuple[ctk.CTkButton, ctk.CTkLabel]:
        holder = ctk.CTkFrame(parent, fg_color="transparent")
        holder.pack(side="left", padx=5)

        button = ctk.CTkButton(
            holder,
            text=glyph,
            command=command,
            width=54,
            height=54,
            corner_radius=999,
            fg_color=fg_color,
            hover_color=hover_color,
            text_color=text_color,
            border_width=1,
            border_color=border_color,
            font=(self.font_family, glyph_size, "bold"),
        )
        button.pack()

        caption_label = ctk.CTkLabel(
            holder,
            text=caption,
            font=(self.font_family, 9, "bold"),
            text_color=COLOR_MUTED,
            height=12,
        )
        caption_label.pack(pady=(3, 0))
        return button, caption_label

    def _build_mixer_card(self) -> None:
        self.mixer_frame = make_card(self.bg_canvas)
        self.mixer_frame.pack(fill="both", expand=True, padx=18, pady=(6, 4))

        header = ctk.CTkFrame(self.mixer_frame, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(10, 4))

        ctk.CTkLabel(
            header,
            text="MIXER",
            font=(self.font_family, 12, "bold"),
            text_color=COLOR_TEXT,
            height=18,
        ).pack(side="left")
        ctk.CTkLabel(
            header,
            text="M  silencia  •  S  isola",
            font=(self.font_family, 9),
            text_color=COLOR_MUTED,
            height=14,
        ).pack(side="left", padx=(10, 0))

        self.master_strip = ctk.CTkFrame(header, fg_color="transparent")
        self.master_strip.pack(side="right")
        ctk.CTkLabel(
            self.master_strip,
            text="MASTER",
            font=(self.font_family, 9, "bold"),
            text_color=COLOR_CYAN,
            height=14,
        ).pack(side="left", padx=(0, 8))

        self.master_slider = ctk.CTkSlider(
            self.master_strip,
            from_=0,
            to=1,
            width=160,
            height=14,
            progress_color=COLOR_CYAN,
            fg_color=COLOR_TRACK,
            button_color="#E6FAFF",
            button_hover_color="#FFFFFF",
            command=lambda value: self.update_master_volume(value),
        )
        self.master_slider.set(1.0)
        self.master_slider.pack(side="left")

        self.scroll_frame = ctk.CTkScrollableFrame(
            self.mixer_frame,
            width=780,
            height=200,
            corner_radius=12,
            fg_color="transparent",
            scrollbar_fg_color=COLOR_CARD,
            scrollbar_button_color="#26384A",
            scrollbar_button_hover_color=COLOR_CYAN,
        )
        self.scroll_frame.pack(fill="both", expand=True, padx=10, pady=(2, 10))

    def _build_actions(self) -> None:
        footer = make_card(self.bg_canvas, corner_radius=16)
        footer.pack(side="bottom", fill="x", padx=18, pady=(2, 10))

        self.actions_frame = ctk.CTkFrame(footer, fg_color="transparent")
        self.actions_frame.pack(fill="x", padx=12, pady=9)

        self.open_folder_btn = ctk.CTkButton(
            self.actions_frame,
            text="ABRIR PASTA DE SAÍDA",
            command=self.open_output_folder,
            fg_color=COLOR_BTN,
            hover_color=COLOR_BTN_HOVER,
            border_width=1,
            border_color=COLOR_STROKE,
            text_color=COLOR_TEXT,
            font=(self.font_family, 10, "bold"),
            width=205,
            height=34,
            corner_radius=10,
            state="disabled",
        )
        self.open_folder_btn.pack(side="left")

        self.export_btn = ctk.CTkButton(
            self.actions_frame,
            text="EXPORTAR STEMS...",
            command=self.export_stems,
            fg_color="#0D2630",
            hover_color="#123A47",
            border_width=1,
            border_color="#1C5664",
            text_color=COLOR_CYAN,
            font=(self.font_family, 10, "bold"),
            width=190,
            height=34,
            corner_radius=10,
            state="disabled",
        )
        self.export_btn.pack(side="left", padx=(10, 0))

        ctk.CTkLabel(
            self.actions_frame,
            text="100% LOCAL  •  SEM UPLOAD",
            font=(self.font_family, 9, "bold"),
            text_color=COLOR_MUTED,
            height=14,
        ).pack(side="right")

    # --- transport / decorative feedback -------------------------------
    def _on_play_clicked(self) -> None:
        self._paused = False
        self._update_pause_button()
        try:
            pygame.mixer.unpause()
        except Exception:
            pass
        self.play_all()

    def _on_stop_clicked(self) -> None:
        self._paused = False
        self._update_pause_button()
        self.stop_all()

    def _toggle_pause(self) -> None:
        if not self.sounds:
            self.status_label.configure(
                text="Status: Nenhum stem carregado para pausar.",
                text_color=COLOR_AMBER,
            )
            return
        if self._paused:
            try:
                pygame.mixer.unpause()
            except Exception:
                pass
            self._paused = False
            self.status_label.configure(
                text="Status: Sessão retomada",
                text_color=COLOR_CYAN,
            )
        else:
            if not pygame.mixer.get_busy():
                self.status_label.configure(
                    text="Status: Nada em reprodução no momento.",
                    text_color=COLOR_AMBER,
                )
                return
            try:
                pygame.mixer.pause()
            except Exception:
                pass
            self._paused = True
            self.status_label.configure(
                text="Status: Sessão pausada",
                text_color=COLOR_AMBER,
            )
        self._update_pause_button()

    def _update_pause_button(self) -> None:
        button = getattr(self, "pause_button", None)
        caption = getattr(self, "pause_caption", None)
        if button is None or caption is None:
            return
        if self._paused:
            button.configure(
                text="\u25B6\uFE0E",
                font=("Arial", 18, "bold"),
                fg_color=COLOR_AMBER,
                hover_color="#FFD98A",
                text_color="#0B0F14",
                border_color=COLOR_YELLOW,
            )
            caption.configure(text="RETOMAR")
        else:
            button.configure(
                text="\u275A\u275A",
                font=("Arial", 13, "bold"),
                fg_color=COLOR_BTN,
                hover_color=COLOR_BTN_HOVER,
                text_color=COLOR_CYAN,
                border_color="#2A4050",
            )
            caption.configure(text="PAUSAR")

    def _animate_waveform(self) -> None:
        try:
            playing = bool(self.sounds) and pygame.mixer.get_busy() and not self._paused
            if playing:
                self._wave_phase += 0.28
            self._draw_waveform(playing)
            self.after(120, self._animate_waveform)
        except tk.TclError:
            pass

    def _draw_waveform(self, playing: bool | None = None) -> None:
        canvas = getattr(self, "waveform_canvas", None)
        if canvas is None or not canvas.winfo_exists():
            return
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width < 40 or height < 12:
            return
        if playing is None:
            playing = bool(self.sounds) and pygame.mixer.get_busy() and not self._paused

        canvas.delete("wave")
        middle = height / 2
        canvas.create_line(0, middle, width, middle, fill="#243244", tags="wave")

        bar_width = 5
        gap = 4
        count = max(12, width // (bar_width + gap))
        usable = count * bar_width + (count - 1) * gap
        x = (width - usable) / 2

        for index in range(count):
            if playing:
                envelope = (
                    0.30
                    + 0.55 * abs(math.sin(index * 0.47 + self._wave_phase))
                    + random.uniform(-0.08, 0.12)
                )
            else:
                envelope = 0.12 + 0.20 * abs(math.sin(index * 0.42))
            envelope = max(0.08, min(1.0, envelope))
            bar_height = max(3, int((height - 8) * envelope))
            color = _mix_hex(COLOR_CYAN, COLOR_VIOLET, index / max(1, count - 1))
            canvas.create_rectangle(
                x,
                middle - bar_height / 2,
                x + bar_width,
                middle + bar_height / 2,
                fill=color,
                outline="",
                tags="wave",
            )
            x += bar_width + gap

    def _update_badge(self) -> None:
        if not hasattr(self, "badge_label"):
            return
        stems = len(self.stem_configs) if self.stem_configs else self.stem_mode
        self.badge_label.configure(text=f"● OFFLINE  •  {stems} STEMS")

    def on_mode_change(self, preset_name: str) -> None:
        mode = PRESETS.get(preset_name, 6)
        if mode == self.stem_mode:
            return
        if self._is_processing:
            # Keep UI consistent while a separation is running.
            self._set_mode_selector_for_mode(self.stem_mode)
            self.status_label.configure(
                text="Status: aguarde a separação atual terminar antes de trocar o modo.",
                text_color=COLOR_AMBER,
            )
            return
        self.rebuild_mixer(mode)
        self.mode_selector.set(preset_name)
        self.status_label.configure(
            text=f"Status: Pronto (modo {mode} stems)", text_color=COLOR_CYAN
        )

    def _set_mode_selector_for_mode(self, mode: int) -> None:
        for name, value in PRESETS.items():
            if value == mode:
                self.mode_selector.set(name)
                return

    def _mode_hint_text(self, mode: int) -> str:
        hints = {
            2: "2 stems: voz e instrumental (mais rápido)",
            4: "4 stems: voz, bateria, baixo, outros (equilíbrio)",
            6: "6 stems: voz, bateria, baixo, guitarra, teclado, outros",
        }
        return hints.get(mode, f"{mode} stems")

    def rebuild_mixer(self, mode: int) -> None:
        """Rebuild mixer strips for the selected stem mode."""
        self.stop_all_silent()
        self._paused = False
        self._update_pause_button()
        self.stem_mode = mode
        config = get_stem_config(mode)
        self.stem_configs = {stem: get_stem_ui(stem) for stem in config.stems}

        # Reset state tied to previous stems.
        self.solo_track = None
        self.muted_tracks.clear()
        self.sounds.clear()
        self.channels.clear()
        self.vu_meters.clear()
        self.volume_sliders.clear()
        self.mute_buttons.clear()
        self.solo_buttons.clear()
        self.last_result = None
        self.last_output_dir = None

        # Recreate pygame channels for the new mode (plus a small margin).
        pygame.mixer.set_num_channels(max(12, len(self.stem_configs) + 2))
        for index, stem in enumerate(self.stem_configs.keys()):
            self.channels[stem] = pygame.mixer.Channel(index)

        # Clear existing strip widgets.
        for child in self.scroll_frame.winfo_children():
            child.destroy()

        for stem, ui_cfg in self.stem_configs.items():
            self.create_mixer_strip(stem, ui_cfg)

        self.mode_hint.configure(text=self._mode_hint_text(mode))
        self._update_badge()
        # Buttons may not exist during __init__ (rebuild is called before they are created).
        if hasattr(self, "open_folder_btn"):
            self.open_folder_btn.configure(state="disabled")
        if hasattr(self, "export_btn"):
            self.export_btn.configure(state="disabled")

    def create_mixer_strip(self, stem: str, config: dict[str, str]) -> None:
        accent = _stem_accent(stem, config["color"])

        strip = ctk.CTkFrame(
            self.scroll_frame,
            fg_color=COLOR_CARD_ALT,
            corner_radius=14,
            border_width=1,
            border_color=COLOR_STROKE,
        )
        strip.pack(fill="x", pady=4, padx=2)

        inner = ctk.CTkFrame(strip, fg_color="transparent")
        inner.pack(fill="x", padx=12, pady=7)

        accent_bar = ctk.CTkFrame(
            inner,
            width=4,
            height=30,
            corner_radius=999,
            fg_color=accent,
        )
        accent_bar.pack(side="left", padx=(0, 10))
        accent_bar.pack_propagate(False)

        ctk.CTkLabel(
            inner,
            text=_stem_display_name(config["name"]),
            text_color=accent,
            font=(self.font_family, 11, "bold"),
            width=112,
            anchor="w",
        ).pack(side="left")

        btn_frame = ctk.CTkFrame(inner, fg_color="transparent")
        btn_frame.pack(side="right")

        mute_btn = ctk.CTkButton(
            btn_frame,
            text="M",
            width=32,
            height=32,
            corner_radius=9,
            fg_color=COLOR_BTN,
            hover_color=COLOR_BTN_HOVER,
            border_width=1,
            border_color=COLOR_STROKE,
            text_color=COLOR_TEXT,
            font=(self.font_family, 11, "bold"),
            command=lambda s=stem: self.toggle_mute(s),
        )
        mute_btn.pack(side="left", padx=3)
        self.mute_buttons[stem] = mute_btn

        solo_btn = ctk.CTkButton(
            btn_frame,
            text="S",
            width=32,
            height=32,
            corner_radius=9,
            fg_color=COLOR_BTN,
            hover_color=COLOR_BTN_HOVER,
            border_width=1,
            border_color=COLOR_STROKE,
            text_color=COLOR_TEXT,
            font=(self.font_family, 11, "bold"),
            command=lambda s=stem: self.toggle_solo(s),
        )
        solo_btn.pack(side="left", padx=3)
        self.solo_buttons[stem] = solo_btn

        vu = ctk.CTkProgressBar(
            inner,
            width=8,
            height=34,
            orientation="vertical",
            progress_color=accent,
            fg_color="#0B1018",
            corner_radius=999,
        )
        vu.set(0)
        vu.pack(side="right", padx=(0, 12))
        self.vu_meters[stem] = vu

        slider = ctk.CTkSlider(
            inner,
            from_=0,
            to=1,
            height=14,
            corner_radius=999,
            progress_color=COLOR_CYAN,
            fg_color=COLOR_TRACK,
            button_color="#E6FAFF",
            button_hover_color="#FFFFFF",
            command=lambda value, s=stem: self.update_volume(s, value),
        )
        slider.set(1.0)
        slider.pack(side="left", fill="x", expand=True, padx=(4, 12))
        self.volume_sliders[stem] = slider

    def select_file(self) -> None:
        if self._is_processing:
            return
        initial = getattr(self, "_last_browse_dir", os.path.expanduser("~"))
        dialog = FileBrowserDialog(
            self,
            title="Selecionar áudio para separar",
            initial_dir=initial,
            mode="file",
        )
        self.wait_window(dialog)
        path = dialog.result
        if not path:
            return
        self.selected_path = path
        self._last_browse_dir = os.path.dirname(path)
        self.song_name = os.path.splitext(os.path.basename(path))[0]
        self.start_processing_thread()

    def start_processing_thread(self) -> None:
        self._is_processing = True
        self.select_button.configure(state="disabled")
        self.mode_selector.configure(state="disabled")
        self.open_folder_btn.configure(state="disabled")
        self.export_btn.configure(state="disabled")
        self.progress_bar.set(0)
        self.status_label.configure(
            text=(
                f"Status: Separando em {self.stem_mode} stems "
                "(pode demorar na 1ª vez — baixando modelo)..."
            ),
            text_color=COLOR_AMBER,
        )
        self._sep_start = time.monotonic()
        self._progress_pct = 0.0
        self._tick_elapsed()
        threading.Thread(target=self.run_separation, daemon=True).start()

    def _tick_elapsed(self) -> None:
        """Atualiza o status com tempo decorrido enquanto separa."""
        if not self._is_processing or self._sep_start is None:
            return
        elapsed = time.monotonic() - self._sep_start
        pct = int(self._progress_pct * 100)
        suffix = f" {pct}%" if pct > 0 else ""
        self.status_label.configure(
            text=(
                f"Status: Separando em {self.stem_mode} stems{suffix} — "
                f"decorrido {format_duration(elapsed)}..."
            ),
            text_color=COLOR_AMBER,
        )
        self.after(1000, self._tick_elapsed)

    def run_separation(self) -> None:
        def on_progress(value: float) -> None:
            clamped = max(0.0, min(1.0, float(value)))
            self._progress_pct = clamped
            self.after(0, lambda v=clamped: self.progress_bar.set(v))

        try:
            result = separate_audio(
                self.selected_path,
                self.output_dir,
                stem_mode=self.stem_mode,
                mp3=True,
                nice_level=10,
                progress_callback=on_progress,
                song_name=self.song_name,
            )
        except Exception as exc:  # noqa: BLE001 - show friendly error in UI
            print("[Jubal] Erro na separação:", repr(exc))
            friendly = format_error_message(exc)
            self.after(0, lambda msg=friendly: self._on_separation_error(msg))
            return

        if result.success:
            self.after(0, lambda r=result: self._on_separation_success(r))
        else:
            message = result.error or "Falha desconhecida na separação."
            print("[Jubal] Separação falhou:", message)
            friendly = format_error_message(RuntimeError(message))
            # If formatter didn't recognize it, show the engine message.
            if friendly == str(RuntimeError(message)):
                friendly = message
            self.after(0, lambda msg=friendly: self._on_separation_error(msg))

    def _on_separation_error(self, message: str) -> None:
        self._is_processing = False
        self._sep_start = None
        self._progress_pct = 0.0
        self.progress_bar.set(0)
        self.status_label.configure(
            text=f"Status: Erro — {message[:220]}",
            text_color=COLOR_RED,
        )
        self.select_button.configure(state="normal")
        self.mode_selector.configure(state="normal")

    def _on_separation_success(self, result) -> None:
        self._is_processing = False
        self.last_result = result
        self.last_output_dir = Path(result.output_dir)
        elapsed = result.duration_sec
        if elapsed is None and self._sep_start is not None:
            elapsed = time.monotonic() - self._sep_start

        if result.cache_hit:
            status = "Status: Concluído (do cache, instantâneo)."
        else:
            status = f"Status: Concluído em {format_duration(elapsed)}."

        self._sep_start = None
        self._progress_pct = 0.0

        self.status_label.configure(text=status, text_color=COLOR_CYAN)
        self.progress_bar.set(1)
        self.select_button.configure(state="normal")
        self.mode_selector.configure(state="normal")
        self.open_folder_btn.configure(state="normal")
        self.export_btn.configure(state="normal")
        self.load_sounds(self.last_output_dir)

    def load_sounds(self, stem_directory: Path) -> None:
        self.sounds.clear()
        missing: list[str] = []
        for stem in self.stem_configs:
            file_path = stem_directory / f"{stem}.mp3"
            if file_path.is_file():
                try:
                    self.sounds[stem] = pygame.mixer.Sound(str(file_path))
                except Exception as exc:  # noqa: BLE001
                    print(f"[Jubal] Falha ao carregar {file_path}: {exc}")
                    missing.append(stem)
            else:
                missing.append(stem)
        if missing:
            self.status_label.configure(
                text=(
                    self.status_label.cget("text")
                    + f" (avisos: stems ausentes: {', '.join(missing)})"
                ),
                text_color=COLOR_AMBER,
            )

    def open_output_folder(self) -> None:
        target = self.last_output_dir
        if target is None:
            self.status_label.configure(
                text="Status: Nenhuma pasta de saída disponível ainda.",
                text_color=COLOR_AMBER,
            )
            return
        target.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform.startswith("linux"):
                subprocess.Popen(["xdg-open", str(target)])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(target)])
            elif os.name == "nt":
                os.startfile(str(target))  # type: ignore[attr-defined]
            else:
                self.status_label.configure(
                    text=f"Status: Pasta de saída: {target}",
                    text_color=COLOR_CYAN,
                )
                return
            self.status_label.configure(
                text=f"Status: Pasta aberta: {target}",
                text_color=COLOR_CYAN,
            )
        except Exception as exc:  # noqa: BLE001
            print("[Jubal] Falha ao abrir pasta:", repr(exc))
            self.status_label.configure(
                text=f"Status: Não foi possível abrir a pasta. Caminho: {target}",
                text_color=COLOR_AMBER,
            )

    def export_stems(self) -> None:
        if self.last_output_dir is None:
            self.status_label.configure(
                text="Status: Nenhum stem para exportar ainda.",
                text_color=COLOR_AMBER,
            )
            return
        initial = getattr(self, "_last_export_dir", os.path.expanduser("~"))
        dialog = FileBrowserDialog(
            self,
            title="Escolha a pasta para exportar os stems",
            initial_dir=initial,
            mode="directory",
        )
        self.wait_window(dialog)
        dest = dialog.result
        if not dest:
            return
        self._last_export_dir = dest
        dest_path = Path(dest)
        try:
            dest_path.mkdir(parents=True, exist_ok=True)
            exported = 0
            for stem in self.stem_configs:
                src = self.last_output_dir / f"{stem}.mp3"
                if src.is_file():
                    shutil.copy2(src, dest_path / src.name)
                    exported += 1
            if exported == 0:
                self.status_label.configure(
                    text="Status: Nenhum arquivo de stem encontrado para exportar.",
                    text_color=COLOR_AMBER,
                )
            else:
                self.status_label.configure(
                    text=f"Status: {exported} stem(s) exportado(s) para {dest_path}.",
                    text_color=COLOR_CYAN,
                )
        except Exception as exc:  # noqa: BLE001
            print("[Jubal] Falha ao exportar stems:", repr(exc))
            self.status_label.configure(
                text=f"Status: Erro ao exportar stems — {str(exc)[:180]}",
                text_color=COLOR_RED,
            )

    def update_master_volume(self, value: float) -> None:
        self.master_gain = float(value)
        for stem in self.stem_configs:
            slider = self.volume_sliders.get(stem)
            if slider is not None:
                self.update_volume(stem, slider.get())

    def toggle_mute(self, stem: str) -> None:
        if stem not in self.mute_buttons:
            return
        if stem in self.muted_tracks:
            self.muted_tracks.remove(stem)
            self.mute_buttons[stem].configure(
                fg_color=COLOR_BTN,
                text_color=COLOR_TEXT,
            )
        else:
            self.muted_tracks.add(stem)
            self.mute_buttons[stem].configure(
                fg_color=COLOR_RED,
                text_color="#0B0F14",
            )
        slider = self.volume_sliders.get(stem)
        if slider is not None:
            self.update_volume(stem, slider.get())

    def toggle_solo(self, stem: str) -> None:
        if stem not in self.solo_buttons:
            return
        if self.solo_track == stem:
            self.solo_track = None
            self.solo_buttons[stem].configure(
                fg_color=COLOR_BTN,
                text_color=COLOR_TEXT,
            )
        else:
            if self.solo_track and self.solo_track in self.solo_buttons:
                self.solo_buttons[self.solo_track].configure(
                    fg_color=COLOR_BTN,
                    text_color=COLOR_TEXT,
                )
            self.solo_track = stem
            self.solo_buttons[stem].configure(
                fg_color=COLOR_YELLOW,
                text_color="#0B0F14",
            )
        for item in self.stem_configs:
            slider = self.volume_sliders.get(item)
            if slider is not None:
                self.update_volume(item, slider.get())

    def update_volume(self, stem: str, value: float) -> None:
        channel = self.channels.get(stem)
        if not channel:
            return
        if self.solo_track:
            final_vol = float(value) * self.master_gain if stem == self.solo_track else 0
        else:
            final_vol = (
                0 if stem in self.muted_tracks else float(value) * self.master_gain
            )
        channel.set_volume(final_vol)

    def update_vu_loop(self) -> None:
        if pygame.mixer.get_busy():
            for stem, channel in self.channels.items():
                vu = self.vu_meters.get(stem)
                if vu is None:
                    continue
                if channel.get_busy() and channel.get_volume() > 0:
                    level = channel.get_volume() * random.uniform(0.7, 1.0)
                    vu.set(level)
                else:
                    vu.set(0)
        else:
            for vu in self.vu_meters.values():
                vu.set(0)
        self.after(50, self.update_vu_loop)

    def stop_all_silent(self) -> None:
        try:
            pygame.mixer.stop()
        except Exception:
            pass

    def play_all(self) -> None:
        if not self.sounds:
            self.status_label.configure(
                text="Status: Nenhum stem carregado. Importe e separe um áudio primeiro.",
                text_color=COLOR_AMBER,
            )
            return
        pygame.mixer.stop()
        for stem, sound in self.sounds.items():
            channel = self.channels.get(stem)
            if channel is None:
                continue
            channel.play(sound)
            slider = self.volume_sliders.get(stem)
            if slider is not None:
                self.update_volume(stem, slider.get())
        self.status_label.configure(text="Status: Sessão em reprodução", text_color=COLOR_CYAN)

    def stop_all(self) -> None:
        pygame.mixer.stop()
        self.status_label.configure(text="Status: Sessão parada", text_color=COLOR_CYAN)


def main() -> None:
    os.chdir(REPO_ROOT)
    app = LegacyDesktopApp()
    app.mainloop()


if __name__ == "__main__":
    main()
