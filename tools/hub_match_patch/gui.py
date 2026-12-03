"""Tkinter front end for the Hub v2 match runner.

Adapted in spirit from Scan 3.1 ``tools/gui/match_gui.py`` (Fabien Letouzey,
GPL-3.0-only): a configuration column on the left, a live board and move log on
the right, and a results table.  The implementation is Tkinter-only (no Pillow
or PySide6) and wraps :func:`tools.hub_match.runner.run_match`, so the headless
and GUI paths use identical match, referee and Elo code.

Run from the repository root::

    python -m tools.hub_match gui
"""
from __future__ import annotations

from datetime import datetime
import json
import math
from pathlib import Path
import queue
import threading
import traceback

try:  # Keep the module importable on a Python build without Tk.
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    TK_AVAILABLE = True
except Exception:  # pragma: no cover - depends on the Python distribution
    tk = None
    filedialog = messagebox = ttk = None
    TK_AVAILABLE = False

from tools.testbench import matches
from tools.testbench import start_positions as starts
from tools.testbench.referee import Referee

from . import board as board_drawing
from .book import load_book, parse_seed, require_samples
from .board import (
    BLACK_BODY,
    BLACK_RIM,
    BOARD_PX,
    CELL,
    DARK,
    GOLD,
    LABEL,
    LAST_FROM,
    LAST_TO,
    LIGHT,
    WHITE_BODY,
    WHITE_RIM,
)
from .engines import (
    entrant_from_fields,
    find_default_engine,
    find_referee,
    format_arguments,
    format_parameters,
    parse_arguments,
    preflight_entrants,
    repo_root,
)
from .review import ReviewTab
from .runner import normalize_game, run_match, summarize

# Kept as module-level aliases for callers/tests that imported them from here.
square_to_cell = board_drawing.square_to_cell
_endpoints = board_drawing.endpoints


def _format_elo(value) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float) and math.isinf(value):
        return "+inf" if value > 0 else "-inf"
    return f"{value:+.1f}"


class HubMatchGui:
    def __init__(self, root: "tk.Tk"):
        self.root = root
        self.root.title("Hub v2 match · Elo · Game Review")
        self.root.geometry("1480x980")
        self.root.minsize(1120, 760)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind("<Destroy>", self._on_root_destroy, add="+")
        self.events: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        self.cancel: threading.Event | None = None
        self.result = None
        self.finished: list[dict] = []
        self.engine_rows: list[dict] = []
        self.last_state = None
        self.current_game = None
        self._first_error_seen = False
        self._build()
        self._load_defaults()
        self._refresh_engine_tree()
        self._refresh_anchor_choices()
        self._update_positions_count()
        self.root.after(80, self._drain_events)

    # -- construction -------------------------------------------------------

    def _build(self):
        # Match and Game Review are separate top-level tabs; the Match page is
        # the existing layout unchanged.
        self.tab_notebook = ttk.Notebook(self.root)
        self.tab_notebook.pack(side="top", fill="both", expand=True)
        self.match_page = ttk.Frame(self.tab_notebook)
        self.review_page = ttk.Frame(self.tab_notebook)
        self.tab_notebook.add(self.match_page, text="Match")
        self.tab_notebook.add(self.review_page, text="Game Review")

        header = ttk.Frame(self.match_page, padding=(8, 6, 8, 2))
        header.pack(side="top", fill="x")
        ttk.Label(header, text="Referee:", font=("Segoe UI", 9, "bold")).pack(side="left")
        self.referee_var = tk.StringVar()
        ttk.Entry(header, textvariable=self.referee_var, width=60).pack(
            side="left", padx=(6, 4))
        ttk.Button(header, text="Browse…", command=self._browse_referee).pack(side="left")
        ttk.Label(
            header,
            text="  Rust rules referee (--analysis-json); every move is checked.",
            foreground="#555555").pack(side="left", padx=(8, 0))

        body = ttk.Frame(self.match_page, padding=(8, 4, 8, 4))
        body.pack(side="top", fill="both", expand=True)
        body.columnconfigure(0, weight=0, minsize=580)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left.columnconfigure(0, weight=1)
        right = ttk.Frame(body)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=3)
        right.rowconfigure(1, weight=2)

        self._build_engines(left)
        self._build_positions(left)
        self._build_settings(left)
        self._build_controls(left)
        self._build_board(right)
        self._build_results(right)

        footer = ttk.Frame(self.match_page, padding=(8, 2, 8, 4))
        footer.pack(side="bottom", fill="x")
        self.status_var = tk.StringVar(value="idle")
        ttk.Label(footer, textvariable=self.status_var,
                  foreground="#004a99").pack(side="left")
        self.output_status_var = tk.StringVar(value="")
        ttk.Label(footer, textvariable=self.output_status_var,
                  foreground="#777777").pack(side="right")

        self.review_tab = ReviewTab(
            self.review_page,
            referee_path=self.referee_var.get(),
            finished_provider=lambda: self.finished,
        )

    def _build_engines(self, parent):
        frame = ttk.LabelFrame(parent, text="Engines (first two are A and B)", padding=6)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        columns = ("role", "name", "executable")
        self.engine_tree = ttk.Treeview(frame, columns=columns, show="headings",
                                        height=5, selectmode="browse")
        self.engine_tree.heading("role", text="Role")
        self.engine_tree.heading("name", text="Name")
        self.engine_tree.heading("executable", text="Executable")
        self.engine_tree.column("role", width=45, anchor="center", stretch=False)
        self.engine_tree.column("name", width=130, anchor="w", stretch=False)
        self.engine_tree.column("executable", width=360, anchor="w")
        self.engine_tree.grid(row=0, column=0, columnspan=3, sticky="nsew")
        self.engine_tree.bind("<<TreeviewSelect>>", self._on_engine_select)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.engine_tree.yview)
        self.engine_tree.configure(yscrollcommand=scroll.set)
        scroll.grid(row=0, column=3, sticky="ns")

        buttons = ttk.Frame(frame)
        buttons.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(4, 0))
        ttk.Button(buttons, text="Add engine", command=self._add_engine).pack(side="left")
        ttk.Button(buttons, text="Remove", command=self._remove_engine).pack(
            side="left", padx=4)
        ttk.Button(buttons, text="Load config…", command=self._load_config).pack(
            side="left", padx=(12, 0))
        ttk.Button(buttons, text="Save config…", command=self._save_config).pack(
            side="left", padx=4)

        edit = ttk.Frame(frame)
        edit.grid(row=2, column=0, columnspan=4, sticky="ew", pady=(6, 0))
        edit.columnconfigure(1, weight=1)
        self.edit_name = tk.StringVar()
        self.edit_exe = tk.StringVar()
        self.edit_args = tk.StringVar(value="hub")
        self.edit_cwd = tk.StringVar()
        self.edit_params = tk.StringVar()
        rows = [
            ("Name", self.edit_name, None),
            ("Executable", self.edit_exe, self._browse_executable),
            ("Arguments", self.edit_args, None),
            ("Working dir", self.edit_cwd, self._browse_cwd),
            ("Parameters", self.edit_params, None),
        ]
        for index, (label, variable, browse) in enumerate(rows):
            ttk.Label(edit, text=label).grid(row=index, column=0, sticky="w",
                                             pady=(2 if index else 0, 0))
            ttk.Entry(edit, textvariable=variable).grid(
                row=index, column=1, sticky="ew", padx=(4, 4),
                pady=(2 if index else 0, 0))
            if browse is not None:
                ttk.Button(edit, text="Browse…", command=browse).grid(
                    row=index, column=2, pady=(2 if index else 0, 0))
        ttk.Button(edit, text="Apply to selected engine", command=self._apply_engine).grid(
            row=len(rows), column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Label(
            edit, text="Arguments are space-separated; parameters are key=value; key=value.",
            foreground="#666666").grid(row=len(rows) + 1, column=0, columnspan=3,
                                       sticky="w", pady=(2, 0))

    def _build_positions(self, parent):
        frame = ttk.LabelFrame(parent, text="Start positions (one FEN per line; blank = standard)",
                               padding=6)
        frame.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        frame.columnconfigure(0, weight=1)
        self.positions_text = tk.Text(frame, height=4, width=60, wrap="none",
                                      font=("Consolas", 8))
        self.positions_text.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.positions_text.insert("1.0", "W:W31-50:B1-20\n")
        ttk.Button(frame, text="Load FEN list…",
                   command=self._load_positions).grid(row=1, column=0, sticky="w",
                                                      pady=(4, 0))
        ttk.Button(frame, text="Standard start",
                   command=lambda: self._set_positions("W:W31-50:B1-20\n")).grid(
            row=1, column=1, sticky="w", pady=(4, 0))
        self.positions_count = tk.StringVar(value="1 start position")
        ttk.Label(frame, textvariable=self.positions_count,
                  foreground="#666666").grid(row=2, column=0, columnspan=2, sticky="w")
        # opening book: many balanced starts, of which Samples are drawn at random
        self.book_positions = None
        self.book_var = tk.StringVar(value="No book (using the list above)")
        book_row = ttk.Frame(frame)
        book_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        ttk.Button(book_row, text="Use book…", command=self._load_book).pack(side="left")
        ttk.Button(book_row, text="No book", command=self._clear_book).pack(
            side="left", padx=(6, 0))
        ttk.Label(book_row, textvariable=self.book_var,
                  foreground="#666666").pack(side="left", padx=(8, 0))

    def _build_settings(self, parent):
        frame = ttk.LabelFrame(parent, text="Match settings", padding=6)
        frame.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        frame.columnconfigure(1, weight=1)

        limit = ttk.Frame(frame)
        limit.grid(row=0, column=0, columnspan=2, sticky="w")
        self.limit_kind = tk.StringVar(value="depth")
        ttk.Label(limit, text="Limit").pack(side="left")
        for text, value in (("depth", "depth"), ("move-time (s)", "move-time"),
                            ("clock (s)", "clock")):
            ttk.Radiobutton(limit, text=text, variable=self.limit_kind,
                            value=value).pack(side="left", padx=(8, 0))
        self.limit_value = tk.StringVar(value="2")
        ttk.Entry(limit, textvariable=self.limit_value, width=8).pack(
            side="left", padx=(8, 0))

        counts = ttk.Frame(frame)
        counts.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        for label, attribute, width, default in (
                ("Rounds", "rounds_var", 5, "1"),
                ("Parallel", "parallel_var", 5, "1"),
                ("Seed", "seed_var", 7, "0"),
                ("Samples (0=all)", "samples_var", 6, "0")):
            ttk.Label(counts, text=label).pack(side="left")
            variable = tk.StringVar(value=default)
            setattr(self, attribute, variable)
            ttk.Spinbox(counts, width=width, textvariable=variable).pack(
                side="left", padx=(3, 10))

        shape = ttk.Frame(frame)
        shape.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
        for label, attribute, width, default in (
                ("Max plies", "max_plies_var", 6, "200"),
                ("Response timeout", "timeout_var", 7, "60"),
                ("Increment", "increment_var", 6, "0"),
                ("Clock margin", "margin_var", 6, "0.05")):
            ttk.Label(shape, text=label).pack(side="left")
            variable = tk.StringVar(value=default)
            setattr(self, attribute, variable)
            ttk.Spinbox(shape, width=width, textvariable=variable).pack(
                side="left", padx=(3, 10))

        pair = ttk.Frame(frame)
        pair.grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.gauntlet_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(pair, text="Gauntlet", variable=self.gauntlet_var,
                        command=self._refresh_anchor_choices).pack(side="left")
        ttk.Label(pair, text="Master").pack(side="left", padx=(8, 0))
        self.master_var = tk.StringVar(value="")
        self.master_combo = ttk.Combobox(pair, textvariable=self.master_var,
                                         width=20, state="readonly")
        self.master_combo.pack(side="left", padx=(3, 12))
        ttk.Label(pair, text="Anchor").pack(side="left")
        self.anchor_var = tk.StringVar(value="field")
        self.anchor_combo = ttk.Combobox(pair, textvariable=self.anchor_var,
                                         width=18, state="readonly")
        self.anchor_combo.pack(side="left", padx=(3, 10))
        ttk.Label(pair, text="Prior").pack(side="left")
        self.prior_var = tk.StringVar(value="0.0001")
        ttk.Entry(pair, textvariable=self.prior_var, width=9).pack(side="left", padx=(3, 0))

        failure = ttk.Frame(frame)
        failure.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Label(failure, text="Abort after N consecutive invalid games").pack(
            side="left")
        self.max_invalid_var = tk.StringVar(value="8")
        ttk.Spinbox(failure, width=6, textvariable=self.max_invalid_var).pack(
            side="left", padx=(6, 6))
        ttk.Label(failure, text="0 = never abort", foreground="#666666").pack(
            side="left")

        output = ttk.Frame(frame)
        output.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        output.columnconfigure(1, weight=1)
        ttk.Label(output, text="Output dir").grid(row=0, column=0, sticky="w")
        self.output_var = tk.StringVar(value=str(self._default_output()))
        ttk.Entry(output, textvariable=self.output_var).grid(
            row=0, column=1, sticky="ew", padx=(4, 4))
        ttk.Button(output, text="Browse…", command=self._browse_output).grid(
            row=0, column=2)

    def _build_controls(self, parent):
        frame = ttk.Frame(parent)
        frame.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        frame.columnconfigure(2, weight=1)
        self.start_button = ttk.Button(frame, text="Start", command=self._start)
        self.start_button.grid(row=0, column=0)
        self.stop_button = ttk.Button(frame, text="Stop", command=self._stop,
                                      state="disabled")
        self.stop_button.grid(row=0, column=1, padx=(4, 0))
        self.review_button = ttk.Button(
            frame, text="Review last finished game",
            command=self._review_last_finished)
        self.review_button.grid(row=0, column=3, padx=(16, 0))
        ttk.Label(frame, text="(opens the Game Review tab)",
                  foreground="#666666").grid(row=0, column=4, padx=(6, 0))

    def _build_board(self, parent):
        frame = ttk.LabelFrame(parent, text="Live board", padding=6)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(0, weight=1)
        self.board = tk.Canvas(frame, width=BOARD_PX, height=BOARD_PX,
                               highlightthickness=0, bg="#222222")
        self.board.grid(row=0, column=0, sticky="nw")
        info = ttk.Frame(frame)
        info.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        info.columnconfigure(0, weight=1)
        info.rowconfigure(4, weight=1)
        self.game_var = tk.StringVar(value="no game yet")
        self.side_var = tk.StringVar(value="")
        self.last_var = tk.StringVar(value="")
        ttk.Label(info, textvariable=self.game_var,
                  font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w")
        ttk.Label(info, textvariable=self.side_var).grid(row=1, column=0, sticky="w")
        ttk.Label(info, textvariable=self.last_var,
                  foreground="#666666").grid(row=2, column=0, sticky="w")
        ttk.Label(info, text="Moves").grid(row=3, column=0, sticky="nw", pady=(8, 0))
        self.move_text = tk.Text(info, width=26, height=16, wrap="none",
                                 font=("Consolas", 9), state="disabled")
        self.move_text.grid(row=4, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(info, orient="vertical", command=self.move_text.yview)
        self.move_text.configure(yscrollcommand=scroll.set)
        scroll.grid(row=4, column=1, sticky="ns")

    def _build_results(self, parent):
        notebook = ttk.Notebook(parent)
        notebook.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        self.notebook = notebook

        standings = ttk.Frame(notebook)
        standings.columnconfigure(0, weight=1)
        standings.rowconfigure(0, weight=1)
        columns = ("rank", "name", "games", "wdl", "score", "elo", "ci",
                   "matchup", "cluster")
        self.standings_tree = ttk.Treeview(standings, columns=columns,
                                           show="headings", height=8)
        headings = {"rank": "#", "name": "Engine", "games": "Games",
                    "wdl": "W/D/L", "score": "Score %", "elo": "Elo vs field",
                    "ci": "95% CI (analytic)", "matchup": "Matchup Elo",
                    "cluster": "95% CI (cluster)"}
        widths = {"rank": 32, "name": 150, "games": 48, "wdl": 66,
                  "score": 62, "elo": 70, "ci": 150, "matchup": 72,
                  "cluster": 150}
        for column in columns:
            self.standings_tree.heading(column, text=headings[column])
            self.standings_tree.column(
                column, width=widths[column],
                anchor="w" if column == "name" else "center")
        self.standings_tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(standings, orient="vertical",
                               command=self.standings_tree.yview)
        self.standings_tree.configure(yscrollcommand=scroll.set)
        scroll.grid(row=0, column=1, sticky="ns")
        notebook.add(standings, text="Standings")

        pairings = ttk.Frame(notebook)
        pairings.columnconfigure(0, weight=1)
        pairings.rowconfigure(0, weight=1)
        self.pairings_text = tk.Text(pairings, height=8, wrap="none",
                                     font=("Consolas", 8), state="disabled")
        self.pairings_text.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(pairings, orient="vertical",
                               command=self.pairings_text.yview)
        self.pairings_text.configure(yscrollcommand=scroll.set)
        scroll.grid(row=0, column=1, sticky="ns")
        notebook.add(pairings, text="Pairings")

        log = ttk.Frame(notebook)
        log.columnconfigure(0, weight=1)
        log.rowconfigure(0, weight=1)
        self.log_text = tk.Text(log, height=8, wrap="none",
                                font=("Consolas", 8), state="disabled")
        self.log_text.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(log, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scroll.set)
        scroll.grid(row=0, column=1, sticky="ns")
        notebook.add(log, text="Event log")

    # -- defaults and engine editing ---------------------------------------

    def _default_output(self):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        return str(repo_root() / "tools" / "hub_match" / "runs" / stamp)

    def _load_defaults(self):
        try:
            engine = find_default_engine()
        except FileNotFoundError:
            engine = ""
        self.engine_rows = [
            {"name": "A", "executable": engine, "arguments": "hub",
             "cwd": "", "parameters": ""},
            {"name": "B", "executable": engine, "arguments": "hub",
             "cwd": "", "parameters": ""},
        ]
        try:
            self.referee_var.set(find_referee())
        except FileNotFoundError:
            self.referee_var.set("")
        self._refresh_engine_tree()
        self.engine_tree.selection_set("0")
        self._on_engine_select()
        if getattr(self, "review_tab", None) is not None:
            self.review_tab.set_referee_path(self.referee_var.get())
            self.review_tab.set_engine_defaults({
                "executable": engine,
                "arguments": "hub",
                "cwd": "",
            })

    def _refresh_engine_tree(self):
        for item in self.engine_tree.get_children():
            self.engine_tree.delete(item)
        for index, row in enumerate(self.engine_rows):
            role = "A" if index == 0 else "B" if index == 1 else "N"
            self.engine_tree.insert("", "end", iid=str(index),
                                    values=(role, row["name"], row["executable"]))
        self._refresh_anchor_choices()

    def _selected_engine(self):
        selection = self.engine_tree.selection()
        return int(selection[0]) if selection else None

    def _on_engine_select(self, _event=None):
        index = self._selected_engine()
        if index is None or not 0 <= index < len(self.engine_rows):
            return
        row = self.engine_rows[index]
        self.edit_name.set(row["name"])
        self.edit_exe.set(row["executable"])
        self.edit_args.set(row["arguments"])
        self.edit_cwd.set(row["cwd"])
        self.edit_params.set(row["parameters"])

    def _apply_engine(self) -> bool:
        index = self._selected_engine()
        if index is None:
            return True
        name = self.edit_name.get().strip()
        if not name:
            messagebox.showerror("Engine", "Engine name must not be empty.")
            return False
        try:
            parse_arguments(self.edit_args.get())
            from .engines import parse_parameters
            parse_parameters(self.edit_params.get())
        except ValueError as exc:
            messagebox.showerror("Engine", str(exc))
            return False
        self.engine_rows[index] = {
            "name": name,
            "executable": self.edit_exe.get().strip(),
            "arguments": self.edit_args.get().strip() or "hub",
            "cwd": self.edit_cwd.get().strip(),
            "parameters": self.edit_params.get().strip(),
        }
        self._refresh_engine_tree()
        self.engine_tree.selection_set(str(index))
        return True

    def _add_engine(self):
        if not self._apply_engine():
            return
        index = len(self.engine_rows)
        self.engine_rows.append({"name": f"Engine {index + 1}", "executable": "",
                                 "arguments": "hub", "cwd": "", "parameters": ""})
        self._refresh_engine_tree()
        self.engine_tree.selection_set(str(index))
        self._on_engine_select()

    def _remove_engine(self):
        index = self._selected_engine()
        if index is None:
            return
        if len(self.engine_rows) <= 2:
            messagebox.showinfo("Engines", "At least engine A and engine B are required.")
            return
        del self.engine_rows[index]
        self._refresh_engine_tree()
        if self.engine_rows:
            self.engine_tree.selection_set("0")
            self._on_engine_select()

    def _browse_executable(self):
        path = filedialog.askopenfilename(
            title="Engine executable",
            filetypes=[("Executables", "*.exe"), ("All files", "*.*")])
        if path:
            self.edit_exe.set(path)

    def _browse_cwd(self):
        path = filedialog.askdirectory(title="Engine working directory")
        if path:
            self.edit_cwd.set(path)

    def _load_config(self):
        path = filedialog.askopenfilename(
            title="Engine configuration", filetypes=[("JSON", "*.json"), ("All files", "*.*")])
        if not path:
            return
        try:
            entrants = matches.load_config(path)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            messagebox.showerror("Engine config", str(exc))
            return
        self.engine_rows = [{
            "name": entrant.name,
            "executable": entrant.profile.executable,
            "arguments": format_arguments(entrant.profile.arguments),
            "cwd": entrant.profile.cwd or "",
            "parameters": format_parameters(entrant.parameters),
        } for entrant in entrants]
        self._refresh_engine_tree()
        self.engine_tree.selection_set("0")
        self._on_engine_select()
        self._refresh_anchor_choices()

    def _save_config(self):
        if not self._apply_engine():
            return
        path = filedialog.asksaveasfilename(
            title="Save engine configuration", defaultextension=".json",
            filetypes=[("JSON", "*.json")])
        if not path:
            return
        engines = []
        for row in self.engine_rows:
            engines.append({
                "name": row["name"],
                "executable": row["executable"],
                "arguments": list(parse_arguments(row["arguments"])),
                "cwd": row["cwd"] or None,
                "parameters": _parameters_text(row["parameters"]),
            })
        data = {"version": 1, "engines": engines}
        try:
            with open(path, "w", encoding="utf-8") as out:
                json.dump(data, out, indent=2)
                out.write("\n")
        except OSError as exc:
            messagebox.showerror("Save config", str(exc))

    # -- positions / referee / output --------------------------------------

    def _set_positions(self, text):
        self.positions_text.delete("1.0", "end")
        self.positions_text.insert("1.0", text)
        self._update_positions_count()

    def _load_positions(self):
        path = filedialog.askopenfilename(
            title="FEN list", filetypes=[("Text", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8-sig")
            starts.parse_text(text)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Positions", str(exc))
            return
        self._set_positions(text)
        self._update_positions_count()

    def _update_positions_count(self):
        try:
            items = self._collect_positions()
            self.positions_count.set(f"{len(items)} start position(s)")
        except ValueError:
            self.positions_count.set("invalid FEN list")

    def _load_book(self):
        path = filedialog.askopenfilename(
            title="Opening book (FEN list)", filetypes=[("Text", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            items = load_book(path)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Book", str(exc))
            return
        self.book_positions = items
        self.book_var.set(f"Book: {Path(path).name}, {len(items)} positions "
                          "(set Samples; Seed 'random' = new openings each run)")
        self._update_positions_count()

    def _clear_book(self):
        self.book_positions = None
        self.book_var.set("No book (using the list above)")
        self._update_positions_count()

    def _collect_positions(self):
        if self.book_positions:
            return self.book_positions
        text = self.positions_text.get("1.0", "end").strip()
        return starts.parse_text(text) if text else [starts.position()]

    def _browse_referee(self):
        path = filedialog.askopenfilename(
            title="Referee executable",
            filetypes=[("Executables", "*.exe"), ("All files", "*.*")])
        if path:
            self.referee_var.set(path)

    def _browse_output(self):
        path = filedialog.askdirectory(title="Output directory")
        if path:
            self.output_var.set(str(Path(path) / datetime.now().strftime("%Y%m%d-%H%M%S")))

    def _refresh_anchor_choices(self):
        names = [row["name"] for row in self.engine_rows if row["name"].strip()]
        self.anchor_combo["values"] = ["field"] + names
        self.master_combo["values"] = [""] + names
        if self.anchor_var.get() not in self.anchor_combo["values"]:
            self.anchor_var.set("field")
        if self.master_var.get() not in self.master_combo["values"]:
            self.master_var.set(names[0] if names else "")

    # -- run ---------------------------------------------------------------

    def _collect_engines(self):
        if not self._apply_engine():
            raise ValueError("engine editor contains invalid fields")
        entrants = []
        for row in self.engine_rows:
            entrants.append(entrant_from_fields(
                row["name"], row["executable"], arguments=row["arguments"],
                cwd=row["cwd"] or None, parameters=row["parameters"]))
        preflight_entrants(entrants)
        return entrants

    def _collect_limits(self):
        kind = self.limit_kind.get()
        try:
            value = float(self.limit_value.get())
        except ValueError as exc:
            raise ValueError("limit value must be a number") from exc
        depth = int(round(value)) if kind == "depth" else None
        if kind == "depth" and depth < 1:
            raise ValueError("depth must be positive")
        limits = matches.MatchLimits(
            depth=depth,
            move_time=value if kind == "move-time" else None,
            clock=value if kind == "clock" else None,
            increment=float(self.increment_var.get()),
            max_plies=int(self.max_plies_var.get()),
            response_timeout=float(self.timeout_var.get()),
            clock_margin=float(self.margin_var.get()),
        )
        return limits

    def _start(self):
        if self.worker is not None and self.worker.is_alive():
            return
        try:
            entrants = self._collect_engines()
            limits = self._collect_limits()
            referee_path = self.referee_var.get().strip()
            if not referee_path:
                referee_path = find_referee()
            if not Path(referee_path).is_file():
                raise FileNotFoundError(f"referee not found: {referee_path}")
            positions = self._collect_positions()
            rounds = int(self.rounds_var.get())
            parallel = int(self.parallel_var.get())
            seed = parse_seed(self.seed_var.get())
            self.seed_var.set(str(seed))  # show the seed actually used, so a run can be repeated
            samples = int(self.samples_var.get())
            require_samples(positions, samples, from_book=bool(self.book_positions))
            prior = float(self.prior_var.get())
            anchor = self.anchor_var.get().strip() or "field"
            master = self.master_var.get().strip() if self.gauntlet_var.get() else None
            max_consecutive_invalid = int(self.max_invalid_var.get())
            if rounds < 1 or parallel < 1 or samples < 0:
                raise ValueError("rounds/parallel must be positive; samples must be >= 0")
            if max_consecutive_invalid < 0:
                raise ValueError("abort threshold must be zero or positive")
            if prior <= 0:
                raise ValueError("prior must be positive")
            output = Path(self.output_var.get().strip())
            if not output.is_absolute():
                output = (Path.cwd() / output).resolve()
            if output.exists():
                raise FileExistsError(f"output directory already exists: {output}")
        except (ValueError, OSError, FileNotFoundError) as exc:
            messagebox.showerror("Start", str(exc))
            return

        self.finished = []
        self.result = None
        self.current_game = None
        self._first_error_seen = False
        if getattr(self, "review_tab", None) is not None:
            # The review tab defaults to the last match engine, but keeps a
            # manually edited executable.
            first = entrants[0]
            self.review_tab.set_engine_defaults({
                "executable": first.profile.executable,
                "arguments": format_arguments(first.profile.arguments),
                "cwd": first.profile.cwd or "",
            })
        self.events = queue.Queue()
        self.cancel = threading.Event()
        self._clear_board()
        self._clear_moves()
        self._clear_results()
        self._set_status("starting…")
        self.output_status_var.set(str(output))
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")

        referee = Referee(referee_path)
        settings = {
            "entrants": entrants, "referee": referee, "limits": limits,
            "positions": positions, "rounds": rounds, "parallel": parallel,
            "master": master, "anchor": anchor, "seed": seed,
            "samples": samples, "output": output, "prior": prior,
            "max_consecutive_invalid": max_consecutive_invalid,
            "names": [entrant.name for entrant in entrants],
        }
        self._settings = settings
        self.worker = threading.Thread(target=self._run_worker, args=(settings,),
                                       daemon=True)
        self.worker.start()

    def _run_worker(self, settings):
        try:
            result = run_match(
                settings["entrants"], settings["referee"], settings["limits"],
                positions=settings["positions"], rounds=settings["rounds"],
                parallel=settings["parallel"], master=settings["master"],
                anchor=settings["anchor"], seed=settings["seed"],
                samples=settings["samples"], output=settings["output"],
                cancel=self.cancel, on_event=self.events.put,
                prior=settings["prior"],
                max_consecutive_invalid=settings["max_consecutive_invalid"],
            )
            self.events.put({"type": "hub-done", "result": result})
        except Exception as exc:  # noqa: BLE001 - displayed in the GUI
            self.events.put({"type": "hub-failed", "error": str(exc),
                             "traceback": traceback.format_exc()})

    def _stop(self):
        if self.cancel is not None:
            self.cancel.set()
            self.stop_button.configure(state="disabled")
            self._set_status("stopping…")

    def _review_last_finished(self):
        if not self.finished:
            messagebox.showinfo(
                "Game Review",
                "No finished game in this match yet.\n"
                "Finish a game, or load a games.json report in the "
                "Game Review tab.")
            return
        self.tab_notebook.select(self.review_page)
        self.review_tab.load_match_games(self.finished)

    def _on_root_destroy(self, event):
        # Direct root.destroy() (tests, embedding code) must still stop the
        # review pump and any analysis process; WM_DELETE_WINDOW is not the
        # only teardown path.
        if event.widget is self.root and getattr(self, "review_tab", None) is not None:
            self.review_tab.close()

    def _on_close(self):
        if self.worker is not None and self.worker.is_alive():
            if not messagebox.askyesno("Quit", "A match is running. Stop it and quit?"):
                return
            self.cancel.set()
        if getattr(self, "review_tab", None) is not None:
            self.review_tab.close()
        self.root.destroy()

    # -- events ------------------------------------------------------------

    def _drain_events(self):
        try:
            while True:
                self._handle_event(self.events.get_nowait())
        except queue.Empty:
            pass
        self.root.after(80, self._drain_events)

    def _handle_event(self, event):
        kind = event.get("type")
        if kind == "position":
            self.last_state = event.get("state")
            self._render_state(self.last_state, event.get("moves", []))
            self._show_moves(event.get("moves", []), self.last_state)
        elif kind == "game-started":
            self.current_game = event
            self.game_var.set(
                f"[{event.get('game')}/{event.get('total')}] "
                f"{event.get('white')} vs {event.get('black')} · "
                f"{event.get('position_name', '')}")
            self._clear_moves()
            self._append_log(
                f"start {event.get('game')}: {event.get('white')} vs "
                f"{event.get('black')} from {event.get('position_name', '')}")
        elif kind == "thinking":
            self._set_status(f"{event.get('engine')} thinking… (ply {event.get('ply')})")
        elif kind == "search-info":
            fields = event.get("fields", {})
            detail = " ".join(f"{key}={fields[key]}" for key in
                              ("depth", "score", "nodes", "time") if key in fields)
            self._set_status(f"{event.get('engine')}: {detail}")
        elif kind == "game-finished":
            record = normalize_game(event["record"])
            self.finished.append(record)
            if getattr(self, "review_tab", None) is not None:
                self.review_tab.add_finished_game(record)
            self._append_log(
                f"finish {record.get('game')}: {record.get('result')} "
                f"({record.get('termination')})")
            errors = record.get("errors") or []
            if errors:
                first = errors[0]
                message = (f"{first.get('kind')}: {first.get('message')}")
                self._append_log(f"  error at game {record.get('game')}: {message}")
                if not self._first_error_seen:
                    self._first_error_seen = True
                    self._set_status(
                        f"first error at game {record.get('game')}: {message}")
            self._update_live_standings()
        elif kind == "hub-done":
            self._finish(event["result"])
        elif kind == "hub-failed":
            self._finish_error(event.get("error", "unknown error"),
                               event.get("traceback", ""))
        else:
            self._append_log(str(event))

    def _finish(self, result):
        self.result = result
        self.worker = None
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self._update_standings(result.summary)
        self._update_pairings(result.summary)
        summary = result.summary
        if summary.get("aborted"):
            first = summary.get("first_invalid_error") or {}
            detail = summary.get("abort_reason") or "match aborted"
            if first:
                detail += (" | first error: {}: {} (game {})".format(
                    first.get("kind"), first.get("message"), first.get("game")))
            self._set_status("ABORTED: " + detail)
            self._append_log("ABORTED: " + detail)
            messagebox.showwarning("Match aborted", detail)
        else:
            self._set_status(
                f"finished: {summary['games_scored']} scored, "
                f"{summary['games_invalid']} invalid; "
                f"n_effective {summary.get('n_effective')} across "
                f"{summary.get('position_clusters')} position clusters")
            first = summary.get("first_invalid_error")
            if first:
                self._append_log(
                    "first invalid game {}: {}: {}".format(
                        first.get("game"), first.get("kind"),
                        first.get("message")))
        self.output_status_var.set(str(result.output or "no output directory"))

    def _finish_error(self, error, detail):
        self.worker = None
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self._set_status(f"failed: {error}")
        self._append_log("ERROR: " + error)
        if detail:
            self._append_log(detail)
        messagebox.showerror("Match failed", error)

    # -- rendering ---------------------------------------------------------

    def _set_status(self, text):
        self.status_var.set(text)

    def _clear_board(self):
        board_drawing.draw_board(self.board)
        self.side_var.set("")

    def _render_state(self, state, moves=None):
        if not state or not state.get("hub"):
            self._clear_board()
            return
        hub = state["hub"]
        moves = list(moves or state.get("moves") or [])
        board_drawing.draw_board(self.board, hub=hub,
                                 last_move=moves[-1] if moves else None)
        turn = "White" if hub[0] == "W" else "Black"
        self.side_var.set(f"{turn} to move · {state.get('outcome', 'ongoing')}")
        if moves:
            from_square, to_square = _endpoints(moves[-1])
            self.last_var.set(f"last move: {moves[-1]}"
                              + (f"  ({from_square}-{to_square})" if from_square else ""))

    def _draw_piece(self, cx, cy, piece):
        board_drawing.draw_piece(self.board, cx, cy, piece)

    def _show_moves(self, moves, state):
        self.move_text.configure(state="normal")
        self.move_text.delete("1.0", "end")
        start_black = bool(state and state.get("hub", "W")[0] == "B")
        for index, move in enumerate(moves[-200:]):
            ply = index + (1 if start_black else 0)
            number = ply // 2 + 1
            prefix = f"{number:>3}." if ply % 2 == 0 else "    "
            self.move_text.insert("end", f"{prefix} {move}\n")
        self.move_text.see("end")
        self.move_text.configure(state="disabled")

    def _clear_moves(self):
        self.move_text.configure(state="normal")
        self.move_text.delete("1.0", "end")
        self.move_text.configure(state="disabled")
        self.last_var.set("")

    def _update_live_standings(self):
        if not self.finished:
            return
        names = self._settings["names"]
        try:
            summary = summarize(
                self.finished, names,
                anchor=self._settings.get("anchor", "field"),
                prior=self._settings["prior"], z=1.96,
                seed=self._settings.get("seed", 0),
                bootstrap_samples=0)
        except ValueError:
            return
        self._update_standings(summary)
        self._update_pairings(summary)

    def _clear_results(self):
        for item in self.standings_tree.get_children():
            self.standings_tree.delete(item)
        self.pairings_text.configure(state="normal")
        self.pairings_text.delete("1.0", "end")
        self.pairings_text.configure(state="disabled")

    def _update_standings(self, summary):
        for item in self.standings_tree.get_children():
            self.standings_tree.delete(item)
        definition = summary.get("elo_definition") or {}
        self.standings_tree.heading(
            "elo", text=definition.get("standings_label", "Elo vs field"))
        self.standings_tree.heading(
            "matchup", text="Matchup Elo")
        for row in summary["standings"]:
            interval = row.get("elo_ci95")
            ci = ("n/a" if interval is None
                  else f"{_format_elo(interval[0])} .. {_format_elo(interval[1])}")
            cluster_interval = row.get("elo_ci95_cluster")
            cluster = ("n/a" if cluster_interval is None
                       else f"{_format_elo(cluster_interval[0])} .. "
                            f"{_format_elo(cluster_interval[1])}")
            score = row.get("score_percent")
            self.standings_tree.insert(
                "", "end",
                values=(row.get("rank") or "-", row["name"], row["games"],
                        f"{row['wins']}/{row['draws']}/{row['losses']}",
                        "n/a" if score is None else f"{score:.1f}%",
                        _format_elo(row.get("elo")), ci,
                        _format_elo(row.get("matchup_elo")), cluster))

    def _update_pairings(self, summary):
        self.pairings_text.configure(state="normal")
        self.pairings_text.delete("1.0", "end")
        for pair in summary["pairings"]:
            interval = pair.get("elo_ci95")
            ci = ("n/a" if interval is None
                  else f"{_format_elo(interval[0])} .. {_format_elo(interval[1])}")
            cluster_interval = pair.get("elo_ci95_cluster")
            cluster = ("n/a" if cluster_interval is None
                       else f"{_format_elo(cluster_interval[0])} .. "
                            f"{_format_elo(cluster_interval[1])}")
            score = pair.get("score_percent")
            self.pairings_text.insert(
                "end",
                f"{pair['a']} vs {pair['b']}: "
                f"{pair.get('wins_a', 0)}/{pair.get('draws', 0)}/"
                f"{pair.get('wins_b', 0)}  "
                f"score {'n/a' if score is None else f'{score:.1f}%'}  "
                f"Elo {_format_elo(pair.get('elo'))}  "
                f"CI {ci}  cluster CI {cluster}"
                f"  (n_eff {pair.get('n_effective')}, "
                f"{pair.get('position_clusters')} positions)\n")
        self.pairings_text.configure(state="disabled")

    def _append_log(self, line):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", line.rstrip() + "\n")
        if int(self.log_text.index("end-1c").split(".")[0]) > 2000:
            self.log_text.delete("1.0", "500.0")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")


def _parameters_text(text):
    from .engines import parse_parameters
    return parse_parameters(text)


def launch() -> int:
    """Launch the GUI; returns 0 on a normal close and 2 with no display/Tk."""
    if not TK_AVAILABLE:
        print("Tkinter is not available in this Python installation.")
        return 2
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(f"cannot open a display: {exc}")
        return 2
    try:
        ttk.Style(root).theme_use("vista")
    except tk.TclError:
        pass
    HubMatchGui(root)
    root.mainloop()
    return 0
