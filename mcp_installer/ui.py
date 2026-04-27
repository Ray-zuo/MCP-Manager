from __future__ import annotations

import contextlib
import ctypes
import io
import os
import sys
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__
from .adapters import remove_claude, remove_codex
from .cli import install_for_clients, resolve_server, status_command
from .doctor import print_doctor
from .manifest import ServerSpec, load_manifest


COLORS = {
    "bg": "#0d1117",
    "panel": "#111827",
    "panel_2": "#1d2735",
    "card": "#161f2d",
    "card_hover": "#1d2939",
    "text": "#eef2f7",
    "muted": "#aeb8c8",
    "faint": "#7c8798",
    "line": "#2c384a",
    "accent": "#3b82f6",
    "accent_2": "#2dd4bf",
    "danger": "#ff6b6b",
    "input": "#0b1220",
}

FONT_UI = "Microsoft YaHei UI"
FONT_MONO = "Cascadia Mono"


def enable_high_dpi() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


class ScrollFrame(tk.Frame):
    def __init__(self, parent: tk.Widget, **kwargs: object) -> None:
        super().__init__(parent, **kwargs)
        self.canvas = tk.Canvas(self, bg=COLORS["bg"], highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=COLORS["bg"])
        self.window = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.inner.bind("<Configure>", self._on_frame_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _on_frame_configure(self, _event: tk.Event) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self.window, width=event.width)

    def _on_mousewheel(self, event: tk.Event) -> None:
        if self.winfo_ismapped():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")


class MCPManagerApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"MCP Manager {__version__}")
        self.geometry("1320x900")
        self.minsize(1160, 800)
        self.configure(bg=COLORS["bg"])
        self._apply_display_scaling()

        self.servers = load_manifest()
        self.selected: dict[str, tk.BooleanVar] = {}
        self.placeholder_vars: dict[str, dict[str, tk.StringVar]] = {}
        self.cards: dict[str, tk.Frame] = {}
        self.busy = False

        self.client_var = tk.StringVar(value="both")
        self.scope_var = tk.StringVar(value="user")
        self.project_dir_var = tk.StringVar(value=os.getcwd())
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.render_cards())

        self._configure_styles()
        self._build_layout()
        self.render_cards()
        self.log("MCP Manager 已就绪。请选择 MCP，填写必要参数，然后点击安装。")

    def _apply_display_scaling(self) -> None:
        try:
            scaling = self.winfo_fpixels("1i") / 72.0
            self.tk.call("tk", "scaling", max(1.0, scaling))
        except tk.TclError:
            pass

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TCombobox", fieldbackground=COLORS["input"], background=COLORS["input"], foreground=COLORS["text"], bordercolor=COLORS["line"], lightcolor=COLORS["line"], darkcolor=COLORS["line"])
        style.configure("Vertical.TScrollbar", background=COLORS["panel_2"], troughcolor=COLORS["bg"], bordercolor=COLORS["bg"], arrowcolor=COLORS["muted"])

    def _build_layout(self) -> None:
        root = tk.Frame(self, bg=COLORS["bg"])
        root.pack(fill="both", expand=True)

        sidebar = tk.Frame(root, bg=COLORS["panel"], width=350)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=COLORS["panel"], height=92)
        brand.pack(fill="x", padx=24, pady=(24, 8))
        brand.pack_propagate(False)
        tk.Label(brand, text="MCP Manager", fg=COLORS["text"], bg=COLORS["panel"], font=(FONT_UI, 22, "bold"), anchor="w").pack(fill="x")
        tk.Label(
            brand,
            text="Codex / Claude MCP\n管理面板",
            fg=COLORS["muted"],
            bg=COLORS["panel"],
            font=(FONT_UI, 10),
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(4, 0))

        self._section_label(sidebar, "目标客户端")
        self._radio(sidebar, "全部", self.client_var, "both")
        self._radio(sidebar, "Codex", self.client_var, "codex")
        self._radio(sidebar, "Claude Code", self.client_var, "claude")

        self._section_label(sidebar, "Claude 配置范围")
        scope_box = ttk.Combobox(sidebar, textvariable=self.scope_var, values=["user", "local", "project"], state="readonly")
        scope_box.pack(fill="x", padx=22, pady=(0, 12))

        self._section_label(sidebar, "项目目录")
        project_row = tk.Frame(sidebar, bg=COLORS["panel"])
        project_row.pack(fill="x", padx=22, pady=(0, 16))
        self._entry(project_row, self.project_dir_var).pack(side="left", fill="x", expand=True)
        self._button(project_row, "...", self.choose_project_dir, width=4).pack(side="left", padx=(8, 0))

        self._section_label(sidebar, "搜索 MCP")
        self._entry(sidebar, self.search_var).pack(fill="x", padx=22, pady=(0, 18))

        self._button(sidebar, "安装选中 MCP", self.install_selected, accent=True).pack(fill="x", padx=22, pady=(0, 10))
        self._button(sidebar, "移除选中 MCP", self.remove_selected, danger=True).pack(fill="x", padx=22, pady=(0, 10))
        self._button(sidebar, "检查环境", self.run_doctor).pack(fill="x", padx=22, pady=(0, 10))
        self._button(sidebar, "查看已配置", self.show_status).pack(fill="x", padx=22, pady=(0, 10))
        self._button(sidebar, "推荐基础套餐", self.select_essentials).pack(fill="x", padx=22, pady=(12, 10))
        self._button(sidebar, "清空选择", self.clear_selection).pack(fill="x", padx=22, pady=(0, 10))

        tk.Label(sidebar, text=f"v{__version__}", fg=COLORS["faint"], bg=COLORS["panel"], font=(FONT_UI, 9)).pack(side="bottom", anchor="w", padx=24, pady=18)

        main = tk.Frame(root, bg=COLORS["bg"])
        main.pack(side="left", fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)

        top = tk.Frame(main, bg=COLORS["bg"])
        top.grid(row=0, column=0, sticky="ew", padx=24, pady=(22, 12))
        tk.Label(top, text="MCP 应用库", fg=COLORS["text"], bg=COLORS["bg"], font=(FONT_UI, 22, "bold")).pack(side="left")
        self.count_label = tk.Label(top, text="", fg=COLORS["muted"], bg=COLORS["bg"], font=(FONT_UI, 10))
        self.count_label.pack(side="left", padx=14)

        self.paned = tk.PanedWindow(main, orient="vertical", bg=COLORS["bg"], sashwidth=8, sashrelief="flat", bd=0, showhandle=True, handlepad=0, handlesize=42)
        self.paned.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 20))

        list_pane = tk.Frame(self.paned, bg=COLORS["bg"])
        self.scroll = ScrollFrame(list_pane, bg=COLORS["bg"])
        self.scroll.pack(fill="both", expand=True)

        log_panel = tk.Frame(self.paned, bg=COLORS["panel"], height=260)
        tk.Label(log_panel, text="运行日志", fg=COLORS["text"], bg=COLORS["panel"], font=(FONT_UI, 11, "bold")).pack(anchor="w", padx=16, pady=(12, 0))
        log_body = tk.Frame(log_panel, bg="#090f1a")
        log_body.pack(fill="both", expand=True, padx=14, pady=10)
        self.log_text = tk.Text(log_body, bg="#090f1a", fg=COLORS["muted"], insertbackground=COLORS["text"], relief="flat", height=8, font=(FONT_MONO, 9), wrap="word", padx=10, pady=8)
        self.log_scrollbar = ttk.Scrollbar(log_body, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=self.log_scrollbar.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        self.log_scrollbar.pack(side="right", fill="y")

        self.paned.add(list_pane, minsize=260, stretch="always")
        self.paned.add(log_panel, minsize=150, stretch="never")
        self.after(100, self._set_initial_log_height)

    def _set_initial_log_height(self) -> None:
        try:
            height = self.paned.winfo_height()
            if height > 0:
                self.paned.sash_place(0, 0, max(280, height - 260))
        except tk.TclError:
            pass

    def _section_label(self, parent: tk.Widget, text: str) -> None:
        tk.Label(parent, text=text, fg=COLORS["faint"], bg=COLORS["panel"], font=(FONT_UI, 8, "bold")).pack(anchor="w", padx=24, pady=(12, 8))

    def _radio(self, parent: tk.Widget, text: str, variable: tk.StringVar, value: str) -> None:
        tk.Radiobutton(
            parent,
            text=text,
            variable=variable,
            value=value,
            fg=COLORS["text"],
            bg=COLORS["panel"],
            selectcolor=COLORS["panel_2"],
            activeforeground=COLORS["text"],
            activebackground=COLORS["panel"],
            font=(FONT_UI, 10),
            anchor="w",
        ).pack(fill="x", padx=22, pady=2)

    def _entry(self, parent: tk.Widget, variable: tk.StringVar, show: str | None = None) -> tk.Entry:
        return tk.Entry(parent, textvariable=variable, show=show or "", bg=COLORS["input"], fg=COLORS["text"], insertbackground=COLORS["text"], relief="flat", font=(FONT_UI, 10), width=1)

    def _button(self, parent: tk.Widget, text: str, command: object, accent: bool = False, danger: bool = False, width: int | None = None) -> tk.Button:
        color = COLORS["accent"] if accent else COLORS["danger"] if danger else COLORS["panel_2"]
        return tk.Button(
            parent,
            text=text,
            command=command,
            width=width or 0,
            bg=color,
            fg="white" if accent or danger else COLORS["text"],
            activebackground=color,
            activeforeground="white",
            relief="flat",
            font=(FONT_UI, 10, "bold" if accent else "normal"),
            padx=10,
            pady=8,
            cursor="hand2",
        )

    def render_cards(self) -> None:
        query = self.search_var.get().strip().lower()
        for child in self.scroll.inner.winfo_children():
            child.destroy()
        shown = 0
        for server in self.servers:
            haystack = " ".join([server.id, server.name, server.description, " ".join(server.tags)]).lower()
            if query and query not in haystack:
                continue
            self._server_card(server).pack(fill="x", pady=8)
            shown += 1
        self.count_label.config(text=f"显示 {shown} / 共 {len(self.servers)} 个")

    def _server_card(self, server: ServerSpec) -> tk.Frame:
        self.selected.setdefault(server.id, tk.BooleanVar(value=False))
        is_selected = self.selected[server.id].get()
        card_bg = COLORS["card_hover"] if is_selected else COLORS["card"]
        line_color = COLORS["accent"] if is_selected else COLORS["line"]
        card = tk.Frame(self.scroll.inner, bg=card_bg, highlightthickness=1, highlightbackground=line_color)
        card.bind("<Configure>", lambda event, item=server: self._resize_card_text(item, event.width))
        card.columnconfigure(1, weight=1)
        card.columnconfigure(2, minsize=230)
        self.cards[server.id] = card
        self.placeholder_vars.setdefault(server.id, {})

        check = tk.Checkbutton(
            card,
            variable=self.selected[server.id],
            bg=card_bg,
            fg=COLORS["accent_2"],
            selectcolor=COLORS["accent"],
            activebackground=card_bg,
            activeforeground=COLORS["accent_2"],
            highlightthickness=0,
            command=self.render_cards,
        )
        check.grid(row=0, column=0, rowspan=4, sticky="nw", padx=(12, 8), pady=16)

        title = tk.Label(card, text=server.name, fg=COLORS["text"], bg=card_bg, font=(FONT_UI, 14, "bold"), anchor="w")
        title.grid(row=0, column=1, sticky="w", pady=(14, 0))
        badge_text = f"推荐 {self._stars(server.recommendation)}  |  {server.transport.upper()}"
        badge = tk.Label(card, text=badge_text, fg=COLORS["accent_2"], bg=card_bg, font=(FONT_UI, 9, "bold"), anchor="e")
        badge.grid(row=0, column=2, sticky="e", padx=18, pady=(16, 0))
        tag_text = " / ".join(server.tags)
        tags = tk.Label(card, text=tag_text, fg=COLORS["faint"], bg=card_bg, font=(FONT_UI, 9), anchor="e")
        tags.grid(row=1, column=2, sticky="ne", padx=18, pady=(6, 4))
        description = tk.Label(card, text=server.description, fg=COLORS["muted"], bg=card_bg, font=(FONT_UI, 10), wraplength=620, justify="left", anchor="w")
        description.grid(row=1, column=1, sticky="ew", pady=(6, 4), padx=(0, 18))

        note_label = None
        if server.notes:
            note_label = tk.Label(card, text=server.notes, fg=COLORS["faint"], bg=card_bg, font=(FONT_UI, 9), wraplength=620, justify="left", anchor="w")
            note_label.grid(row=2, column=1, columnspan=2, sticky="ew", padx=(0, 18))

        placeholders = server.placeholders()
        if placeholders:
            fields = tk.Frame(card, bg=card_bg)
            fields.grid(row=3, column=1, columnspan=2, sticky="ew", pady=(8, 14), padx=(0, 16))
            fields.columnconfigure(1, weight=1)
            for idx, name in enumerate(placeholders):
                self.placeholder_vars[server.id].setdefault(name, tk.StringVar(value=self._default_value(name)))
                tk.Label(fields, text=name, fg=COLORS["faint"], bg=card_bg, font=(FONT_UI, 8, "bold"), width=28, anchor="w").grid(row=idx, column=0, sticky="w", pady=3, padx=(0, 10))
                show = "*" if "KEY" in name or "TOKEN" in name else None
                self._entry(fields, self.placeholder_vars[server.id][name], show=show).grid(row=idx, column=1, sticky="ew", pady=3)
        else:
            tk.Frame(card, bg=card_bg, height=12).grid(row=3, column=1, sticky="ew")
        card._text_labels = [description, note_label]  # type: ignore[attr-defined]
        return card

    def _resize_card_text(self, server: ServerSpec, width: int) -> None:
        card = self.cards.get(server.id)
        if not card:
            return
        wrap = max(340, min(760, width - 430))
        for label in getattr(card, "_text_labels", []):
            if label:
                label.configure(wraplength=wrap)

    def _stars(self, value: int) -> str:
        value = max(1, min(5, value))
        return "★" * value + "☆" * (5 - value)

    def _default_value(self, name: str) -> str:
        if os.environ.get(name):
            return os.environ[name]
        if name == "MCP_FS_ROOT":
            return str(Path.home())
        return ""

    def choose_project_dir(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.project_dir_var.get() or os.getcwd())
        if selected:
            self.project_dir_var.set(selected)

    def select_essentials(self) -> None:
        essentials = {"memory", "filesystem", "context7", "playwright", "chrome-devtools", "excel", "sequential-thinking"}
        if self.search_var.get():
            self.search_var.set("")
        for server_id, var in self.selected.items():
            var.set(server_id in essentials)
        self.render_cards()
        self.update_idletasks()
        self.scroll.canvas.yview_moveto(0)
        selected_names = [server.name for server in self.servers if server.id in essentials]
        self.log("已选择推荐基础套餐：" + "、".join(selected_names))

    def clear_selection(self) -> None:
        for var in self.selected.values():
            var.set(False)
        self.render_cards()
        self.log("已清空选择。")

    def selected_servers(self) -> list[ServerSpec]:
        return [server for server in self.servers if self.selected.get(server.id) and self.selected[server.id].get()]

    def collect_values(self, server: ServerSpec) -> dict[str, str]:
        values: dict[str, str] = {}
        for name in server.placeholders():
            value = self.placeholder_vars.get(server.id, {}).get(name, tk.StringVar()).get().strip()
            if not value:
                raise ValueError(f"{server.name} 需要填写 {name}。")
            values[name] = value
        return values

    def install_selected(self) -> None:
        servers = self.selected_servers()
        if not servers:
            messagebox.showinfo("MCP Manager", "请至少选择一个 MCP。")
            return

        def task() -> int:
            status = 0
            for server in servers:
                resolved = resolve_server(server, self.collect_values(server), interactive_mode=False)
                status |= install_for_clients(
                    resolved,
                    self.client_var.get(),
                    self.scope_var.get(),
                    Path(self.project_dir_var.get()),
                    use_cli=True,
                    dry_run=False,
                )
            return status

        self.run_task("正在安装选中的 MCP...", task)

    def remove_selected(self) -> None:
        servers = self.selected_servers()
        if not servers:
            messagebox.showinfo("MCP Manager", "请至少选择一个 MCP。")
            return
        if not messagebox.askyesno("移除 MCP", "确定从所选客户端中移除这些 MCP 吗？"):
            return

        def task() -> int:
            status = 0
            for server in servers:
                if self.client_var.get() in ("codex", "both"):
                    print(f"\n正在从 Codex 移除 {server.id}...")
                    status |= remove_codex(server.id, use_cli=True, dry_run=False)
                if self.client_var.get() in ("claude", "both"):
                    print(f"\n正在从 Claude Code ({self.scope_var.get()}) 移除 {server.id}...")
                    status |= remove_claude(server.id, scope=self.scope_var.get(), project_dir=Path(self.project_dir_var.get()), use_cli=True, dry_run=False)
            return status

        self.run_task("正在移除选中的 MCP...", task)

    def run_doctor(self) -> None:
        self.run_task("正在检查运行环境...", lambda: print_doctor(fix=False, dry_run=False))

    def show_status(self) -> None:
        self.run_task("正在读取已配置 MCP...", lambda: status_command(self.client_var.get(), dry_run=False))

    def run_task(self, title: str, func: object) -> None:
        if self.busy:
            messagebox.showinfo("MCP Manager", "已有任务正在运行，请稍候。")
            return
        self.busy = True
        self.log(title)

        def worker() -> None:
            buffer = io.StringIO()
            code = 1
            try:
                with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
                    code = int(func())
            except Exception as exc:  # noqa: BLE001 - show actionable GUI errors.
                print(f"ERROR: {exc}", file=buffer)
                code = 1
            output = buffer.getvalue().strip()
            self.after(0, lambda: self.finish_task(code, output))

        threading.Thread(target=worker, daemon=True).start()

    def finish_task(self, code: int, output: str) -> None:
        self.busy = False
        if output:
            self.log(output)
        self.log("完成。" if code == 0 else f"执行结束，退出码 {code}。")
        if code != 0:
            messagebox.showwarning("MCP Manager", "任务执行时遇到错误，请查看运行日志。")

    def log(self, text: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", text.rstrip() + "\n\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")


def run_app() -> int:
    try:
        enable_high_dpi()
        app = MCPManagerApp()
        app.mainloop()
        return 0
    except tk.TclError as exc:
        print(f"无法启动图形界面: {exc}")
        return 1
