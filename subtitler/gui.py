import logging
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from logging.handlers import QueueHandler
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .asr import ASR_SERVICES
from .errors import SubtitlerError
from .log import ConsoleFormatter, setup_logging
from .pipeline import Job, run
from .services import Service
from .settings import load_env, load_state, save_env, save_state
from .translate import TRANSLATE_SERVICES

logger = logging.getLogger(__name__)

TARGET_LANGUAGES = ["zh", "en", "ja", "ko", "fr", "de", "es"]
SOURCE_FILETYPES = [
    (
        "视频 / 音频 / 字幕",
        "*.mp4 *.mkv *.webm *.mov *.avi *.flv *.mp3 *.m4a *.wav *.flac *.aac *.ogg *.opus *.srt",
    ),
    ("所有文件", "*.*"),
]


class _LogEvents(QueueHandler):
    """worker 线程不能碰 Tk 控件，日志先进队列，由主线程的 after 轮询取出。"""

    def enqueue(self, record: logging.LogRecord) -> None:
        # prepare() 已把格式化后的整行放进 record.msg
        self.queue.put(("log", record.msg))


class _ServiceCombo(ttk.Combobox):
    def __init__(self, master, services: dict[str, Service], selected: str | None):
        super().__init__(
            master, state="readonly", values=[s.label for s in services.values()]
        )
        self.services = list(services.values())
        names = [s.name for s in self.services]
        self.current(names.index(selected) if selected in names else 0)

    @property
    def service(self) -> Service:
        return self.services[self.current()]


class App(tk.Tk):
    def __init__(self, log_file: Path):
        super().__init__()
        self.title("字幕生成")
        self.log_file = log_file
        self.running = False
        self.events: queue.Queue = queue.Queue()
        handler = _LogEvents(self.events)
        handler.setLevel(logging.INFO)
        handler.setFormatter(ConsoleFormatter())
        logging.getLogger().addHandler(handler)

        self._build(load_state())
        self._sync_translate()
        self.after(100, self._poll)

    def _build(self, state: dict) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        frame = ttk.Frame(self, padding=12)
        frame.grid(sticky="nsew")
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(6, weight=1)
        pad = {"padx": 4, "pady": 3}

        self.source = tk.StringVar()
        ttk.Label(frame, text="输入源").grid(row=0, column=0, sticky="w", **pad)
        source_entry = ttk.Entry(frame, textvariable=self.source, width=60)
        source_entry.grid(row=0, column=1, sticky="ew", **pad)
        source_button = ttk.Button(frame, text="浏览…", command=self._pick_source)
        source_button.grid(row=0, column=2, **pad)

        self.output_dir = tk.StringVar(value=state.get("output_dir") or os.getcwd())
        ttk.Label(frame, text="输出目录").grid(row=1, column=0, sticky="w", **pad)
        output_entry = ttk.Entry(frame, textvariable=self.output_dir)
        output_entry.grid(row=1, column=1, sticky="ew", **pad)
        output_button = ttk.Button(frame, text="浏览…", command=self._pick_output)
        output_button.grid(row=1, column=2, **pad)

        ttk.Label(frame, text="转写服务").grid(row=2, column=0, sticky="w", **pad)
        self.asr = _ServiceCombo(frame, ASR_SERVICES, state.get("asr"))
        self.asr.grid(row=2, column=1, sticky="w", **pad)

        self.translate_on = tk.BooleanVar(value=state.get("translate", False))
        toggle = ttk.Checkbutton(
            frame, text="翻译", variable=self.translate_on, command=self._sync_translate
        )
        group = ttk.LabelFrame(frame, labelwidget=toggle, padding=8)
        group.grid(row=3, column=0, columnspan=3, sticky="ew", pady=8)

        ttk.Label(group, text="翻译服务").grid(row=0, column=0, **pad)
        self.translator = _ServiceCombo(
            group, TRANSLATE_SERVICES, state.get("translator")
        )
        self.translator.grid(row=0, column=1, **pad)
        self.translator.bind("<<ComboboxSelected>>", self._reset_model)

        ttk.Label(group, text="目标语言").grid(row=0, column=2, **pad)
        self.target = tk.StringVar(value=state.get("target") or TARGET_LANGUAGES[0])
        target_box = ttk.Combobox(
            group, textvariable=self.target, values=TARGET_LANGUAGES, width=12
        )
        target_box.grid(row=0, column=3, **pad)

        ttk.Label(group, text="翻译模型").grid(row=0, column=4, **pad)
        saved_model = state.get("translate_model")
        self.model = tk.StringVar(
            value=saved_model
            if saved_model is not None
            else self.translator.service.default_model or ""
        )
        model_entry = ttk.Entry(group, textvariable=self.model, width=20)
        model_entry.grid(row=0, column=5, **pad)

        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(0, 6))
        settings_button = ttk.Button(buttons, text="设置…", command=self._open_settings)
        settings_button.pack(side="left")
        start_button = ttk.Button(buttons, text="开始", command=self._start)
        start_button.pack(side="right")

        self.progress = ttk.Progressbar(frame, mode="determinate")
        self.progress.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(0, 6))

        log_frame = ttk.Frame(frame)
        log_frame.grid(row=6, column=0, columnspan=3, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log = tk.Text(
            log_frame, height=14, wrap="word", state="disabled", font="TkDefaultFont"
        )
        self.log.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(log_frame, command=self.log.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.log.configure(yscrollcommand=scrollbar.set)

        self.inputs = [
            source_entry,
            source_button,
            output_entry,
            output_button,
            self.asr,
            toggle,
            settings_button,
            start_button,
        ]
        self.translate_inputs = [self.translator, target_box, model_entry]

    def _sync_translate(self) -> None:
        enabled = self.translate_on.get() and not self.running
        for w in self.translate_inputs:
            w.state(["!disabled"] if enabled else ["disabled"])

    def _set_running(self, running: bool) -> None:
        self.running = running
        for w in self.inputs:
            w.state(["disabled"] if running else ["!disabled"])
        self._sync_translate()
        if running:
            self.progress.configure(mode="indeterminate")
            self.progress.start(15)
        else:
            # 停下的 indeterminate 条会在左端留一个色块，像卡住了；切回 determinate 清空
            self.progress.stop()
            self.progress.configure(mode="determinate", value=0)

    def _reset_model(self, _event=None) -> None:
        self.model.set(self.translator.service.default_model or "")

    def _pick_source(self) -> None:
        path = filedialog.askopenfilename(parent=self, filetypes=SOURCE_FILETYPES)
        if path:
            self.source.set(path)

    def _pick_output(self) -> None:
        path = filedialog.askdirectory(parent=self, initialdir=self.output_dir.get())
        if path:
            self.output_dir.set(path)

    def _open_settings(self) -> None:
        SettingsDialog(self)

    def _start(self) -> None:
        source = self.source.get().strip()
        if not source:
            messagebox.showwarning(
                "缺少输入", "请填写视频链接或选择文件。", parent=self
            )
            return
        translate_to = None
        if self.translate_on.get():
            translate_to = self.target.get().strip()
            if not translate_to:
                messagebox.showwarning("缺少输入", "请填写目标语言。", parent=self)
                return

        output_dir = self.output_dir.get().strip() or os.getcwd()
        job = Job(
            source=source,
            output_dir=Path(output_dir),
            asr=self.asr.service.name,
            translate_to=translate_to,
            translator=self.translator.service.name,
            translate_model=self.model.get().strip() or None,
        )
        try:
            save_state(
                {
                    "output_dir": output_dir,
                    "asr": job.asr,
                    "translate": self.translate_on.get(),
                    "translator": job.translator,
                    "target": self.target.get().strip(),
                    "translate_model": self.model.get().strip(),
                }
            )
        except OSError as e:
            logger.warning("Could not save GUI state: %s", e)

        self._clear_log()
        self._set_running(True)
        threading.Thread(target=self._work, args=(job,), daemon=True).start()

    def _work(self, job: Job) -> None:
        logger.debug("Job: %s", job)
        try:
            self.events.put(("done", run(job)))
        except SubtitlerError as e:
            logger.error("%s", e)
            self.events.put(("error", str(e)))
        except Exception as e:
            logger.error(
                "Unexpected error: %s: %s (details: %s)",
                type(e).__name__,
                e,
                self.log_file,
            )
            logger.debug("Traceback:", exc_info=True)
            self.events.put(
                (
                    "error",
                    f"意外错误：{type(e).__name__}: {e}\n\n详情见日志：{self.log_file}",
                )
            )

    def _poll(self) -> None:
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "log":
                    self._append_log(payload)
                else:
                    self._finish(kind, payload)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _finish(self, kind: str, payload) -> None:
        self._set_running(False)
        self.bell()
        self.deiconify()
        self.lift()
        # 单独 lift 在 Windows 上抢不到前台，临时置顶一下
        self.attributes("-topmost", True)
        self.after_idle(self.attributes, "-topmost", False)
        if kind == "done":
            if messagebox.askyesno(
                "完成", f"字幕已保存：\n{payload}\n\n打开所在文件夹？", parent=self
            ):
                _reveal(payload)
        else:
            messagebox.showerror("出错了", payload, parent=self)

    def _append_log(self, line: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.configure(state="disabled")
        self.log.see("end")

    def _clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")


class SettingsDialog(tk.Toplevel):
    def __init__(self, master: tk.Misc):
        super().__init__(master)
        self.title("设置")
        self.transient(master)
        self.resizable(False, False)
        self.vars: dict[str, tk.StringVar] = {}
        self.secret_entries: list[ttk.Entry] = []

        body = ttk.Frame(self, padding=12)
        body.grid(sticky="nsew")
        body.columnconfigure(0, weight=1)

        tabs = ttk.Notebook(body)
        tabs.grid(row=0, column=0, columnspan=3, sticky="nsew")
        for title, services in (("转写", ASR_SERVICES), ("翻译", TRANSLATE_SERVICES)):
            page = ttk.Frame(tabs, padding=8)
            page.columnconfigure(0, weight=1)
            tabs.add(page, text=title)
            for service in services.values():
                if service.fields:
                    self._card(page, service).grid(sticky="ew", pady=4)

        self.show_keys = tk.BooleanVar()
        ttk.Checkbutton(
            body, text="显示 key", variable=self.show_keys, command=self._toggle_keys
        ).grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Button(body, text="保存", command=self._save).grid(
            row=1, column=1, padx=4, pady=(8, 0)
        )
        ttk.Button(body, text="取消", command=self.destroy).grid(
            row=1, column=2, pady=(8, 0)
        )

        self.bind("<Escape>", lambda _e: self.destroy())
        self.grab_set()

    def _card(self, parent: tk.Misc, service: Service) -> ttk.LabelFrame:
        card = ttk.LabelFrame(parent, text=service.label, padding=8)
        card.columnconfigure(1, weight=1)
        row = 0
        for f in service.fields:
            var = tk.StringVar(value=os.environ.get(f.env, ""))
            self.vars[f.env] = var
            # 每张卡片是独立的 grid，固定标签宽度才能让各卡片的输入框左边对齐
            ttk.Label(card, text=f.label, width=10).grid(
                row=row, column=0, sticky="w", padx=(0, 8)
            )
            entry = ttk.Entry(
                card, textvariable=var, width=56, show="*" if f.secret else ""
            )
            entry.grid(row=row, column=1, sticky="ew", pady=2)
            if f.secret:
                self.secret_entries.append(entry)
            row += 1
            if f.hint:
                ttk.Label(card, text=f.hint).grid(row=row, column=1, sticky="w")
                row += 1
        return card

    def _toggle_keys(self) -> None:
        show = "" if self.show_keys.get() else "*"
        for entry in self.secret_entries:
            entry.configure(show=show)

    def _save(self) -> None:
        try:
            save_env({env: var.get() for env, var in self.vars.items()})
        except OSError as e:
            messagebox.showerror("保存失败", str(e), parent=self)
            return
        self.destroy()


def _reveal(path: Path) -> None:
    if sys.platform == "win32":
        # explorer 只认 /select,"路径" 这种写法，列表传参会被整体加引号而失效
        subprocess.Popen(f'explorer /select,"{path}"')
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path.parent)])


def main() -> None:
    if sys.platform == "win32":
        import ctypes

        # 不声明 DPI 感知时 Windows 会把整个窗口位图放大，高分屏上发虚
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    load_env()
    log_file = setup_logging()
    logger.debug("Log file: %s", log_file)
    App(log_file).mainloop()
