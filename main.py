import sys
import os
import subprocess
import threading
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QFileDialog,
    QTextEdit, QFrame, QCheckBox, QMessageBox,
)
from PySide6.QtCore import Qt, Signal, QObject, QThread
from PySide6.QtGui import QFont, QDragEnterEvent, QDropEvent


# ─── Signals ─────────────────────────────────────────────────────────────────

class Sig(QObject):
    line  = Signal(str)
    done  = Signal(int)   # exit code


# ─── Worker ──────────────────────────────────────────────────────────────────

class BuildWorker(QThread):
    def __init__(self, cmd: list[str], cwd: str):
        super().__init__()
        self.cmd = cmd
        self.cwd = cwd
        self.sig = Sig()

    def run(self):
        try:
            proc = subprocess.Popen(
                self.cmd,
                cwd=self.cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            for line in proc.stdout:
                self.sig.line.emit(line.rstrip())
            proc.wait()
            self.sig.done.emit(proc.returncode)
        except Exception as e:
            self.sig.line.emit(f"[ERROR] {e}")
            self.sig.done.emit(1)


# ─── Drop zone ───────────────────────────────────────────────────────────────

class DropZone(QLabel):
    path_changed = Signal(str)

    def __init__(self, hint="Перетащи .py файл или папку сюда"):
        super().__init__(hint)
        self.setAcceptDrops(True)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumHeight(90)
        self.setCursor(Qt.PointingHandCursor)
        self._path = ""
        self._hint = hint
        self._style(False)

    def _style(self, has: bool):
        if has:
            self.setStyleSheet(
                "border:2px solid #6366f1; border-radius:10px; background:#eef2ff;"
                "color:#4338ca; font-size:13px; padding:12px;"
            )
        else:
            self.setStyleSheet(
                "border:2px dashed #d1d5db; border-radius:10px; background:#f9fafb;"
                "color:#9ca3af; font-size:13px; padding:12px;"
            )

    @property
    def path(self): return self._path

    def _set(self, p: str):
        self._path = p
        name = Path(p).name
        self.setText(f"📄 {name}" if Path(p).is_file() else f"📁 {name}")
        self._style(True)
        self.path_changed.emit(p)

    def clear_path(self):
        self._path = ""
        self.setText(self._hint)
        self._style(False)

    def mousePressEvent(self, _):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выбери .py файл", "", "Python (*.py);;Все файлы (*)"
        )
        if path:
            self._set(path)

    def dragEnterEvent(self, e: QDragEnterEvent):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e: QDropEvent):
        urls = e.mimeData().urls()
        if urls:
            self._set(urls[0].toLocalFile())


# ─── Main window ─────────────────────────────────────────────────────────────

class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ExeMaker — Python → EXE")
        self.setMinimumWidth(620)
        self.setStyleSheet("background:#ffffff; font-family:'Segoe UI'; font-size:13px;")

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(14)

        # ── Заголовок ──
        title = QLabel("ExeMaker")
        title.setStyleSheet("font-size:22px; font-weight:700; color:#1e1b4b;")
        sub = QLabel("Упакуй Python-скрипт в .exe с помощью PyInstaller")
        sub.setStyleSheet("color:#6b7280; font-size:12px;")
        root.addWidget(title)
        root.addWidget(sub)

        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color:#e5e7eb;"); root.addWidget(sep)

        # ── Исходник ──
        root.addWidget(QLabel("Исходный файл или скрипт:"))
        self.drop = DropZone()
        self.drop.path_changed.connect(self._on_path)
        root.addWidget(self.drop)

        clr = QPushButton("✕ убрать")
        clr.setStyleSheet("background:transparent;color:#9ca3af;border:none;font-size:11px;")
        clr.clicked.connect(self.drop.clear_path)
        root.addWidget(clr, alignment=Qt.AlignLeft)

        # ── Имя exe ──
        root.addWidget(QLabel("Имя выходного файла (без .exe):"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("my_app")
        self.name_edit.setStyleSheet(
            "border:1px solid #d1d5db; border-radius:6px; padding:7px 10px;"
            "background:#f9fafb;"
        )
        root.addWidget(self.name_edit)

        # ── Папка вывода ──
        root.addWidget(QLabel("Папка для .exe:"))
        out_row = QHBoxLayout()
        self.out_edit = QLineEdit()
        self.out_edit.setPlaceholderText("По умолчанию — рядом со скриптом")
        self.out_edit.setStyleSheet(
            "border:1px solid #d1d5db; border-radius:6px; padding:7px 10px;"
            "background:#f9fafb;"
        )
        out_row.addWidget(self.out_edit)
        pick_out = QPushButton("Обзор")
        pick_out.setFixedWidth(72)
        pick_out.setStyleSheet(
            "border:1px solid #d1d5db; border-radius:6px; padding:6px 10px;"
            "background:#f3f4f6; color:#374151;"
        )
        pick_out.clicked.connect(self._pick_out)
        out_row.addWidget(pick_out)
        root.addLayout(out_row)

        # ── Опции ──
        opts = QHBoxLayout(); opts.setSpacing(20)
        self.cb_onefile  = QCheckBox("--onefile")
        self.cb_windowed = QCheckBox("--windowed (без консоли)")
        self.cb_onefile.setChecked(True)
        self.cb_windowed.setChecked(True)
        for cb in (self.cb_onefile, self.cb_windowed):
            cb.setStyleSheet("color:#374151;")
            opts.addWidget(cb)
        opts.addStretch()
        root.addLayout(opts)

        # ── Дополнительные аргументы ──
        root.addWidget(QLabel("Дополнительные аргументы PyInstaller (необязательно):"))
        self.extra_edit = QLineEdit()
        self.extra_edit.setPlaceholderText('Например: --add-data "data.json;." --icon app.ico')
        self.extra_edit.setStyleSheet(
            "border:1px solid #d1d5db; border-radius:6px; padding:7px 10px;"
            "background:#f9fafb;"
        )
        root.addWidget(self.extra_edit)

        # ── Кнопка ──
        self.build_btn = QPushButton("▶  Собрать EXE")
        self.build_btn.setMinimumHeight(44)
        self.build_btn.setStyleSheet(
            "background:#6366f1; color:white; border:none; border-radius:8px;"
            "font-size:14px; font-weight:600;"
        )
        self.build_btn.setCursor(Qt.PointingHandCursor)
        self.build_btn.clicked.connect(self._build)
        root.addWidget(self.build_btn)

        # ── Лог ──
        root.addWidget(QLabel("Лог:"))
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(160)
        self.log.setStyleSheet(
            "border:1px solid #e5e7eb; border-radius:6px; background:#0f172a;"
            "color:#a5f3fc; font-family:Consolas,monospace; font-size:11px; padding:8px;"
        )
        root.addWidget(self.log)

        self.worker = None

    # ── helpers ──────────────────────────────────────────────────────────────

    def _on_path(self, p: str):
        if not self.name_edit.text().strip():
            self.name_edit.setText(Path(p).stem)

    def _pick_out(self):
        d = QFileDialog.getExistingDirectory(self, "Папка для EXE")
        if d:
            self.out_edit.setText(d)

    def _log(self, text: str):
        self.log.append(text)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())

    # ── build ─────────────────────────────────────────────────────────────────

    def _build(self):
        src = self.drop.path
        if not src:
            QMessageBox.warning(self, "Нет файла", "Сначала выбери .py файл.")
            return

        name = self.name_edit.text().strip() or Path(src).stem
        out_dir = self.out_edit.text().strip() or str(Path(src).parent / "dist")

        cmd = [sys.executable, "-m", "PyInstaller"]
        if self.cb_onefile.isChecked():
            cmd.append("--onefile")
        if self.cb_windowed.isChecked():
            cmd.append("--windowed")
        cmd += ["--distpath", out_dir, "--name", name]

        extra = self.extra_edit.text().strip()
        if extra:
            import shlex
            cmd += shlex.split(extra)

        cmd.append(src)

        self.log.clear()
        self._log(f"$ {' '.join(cmd)}\n")
        self.build_btn.setEnabled(False)
        self.build_btn.setText("⏳ Сборка...")

        self.worker = BuildWorker(cmd, str(Path(src).parent))
        self.worker.sig.line.connect(self._log)
        self.worker.sig.done.connect(self._on_done)
        self.worker.start()

    def _on_done(self, code: int):
        self.build_btn.setEnabled(True)
        self.build_btn.setText("▶  Собрать EXE")
        if code == 0:
            out_dir = self.out_edit.text().strip() or str(Path(self.drop.path).parent / "dist")
            name = self.name_edit.text().strip() or Path(self.drop.path).stem
            exe = Path(out_dir) / f"{name}.exe"
            self._log(f"\n✅ Готово! EXE: {exe}")
            QMessageBox.information(self, "Готово", f"EXE создан:\n{exe}")
        else:
            self._log(f"\n❌ Ошибка (код {code}). Проверь лог выше.")
            QMessageBox.critical(self, "Ошибка", f"PyInstaller завершился с кодом {code}.")


# ─── Entry point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = MainWindow()
    w.show()
    sys.exit(app.exec())
