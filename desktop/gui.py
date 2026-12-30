import json
import logging
import os
import queue
import threading
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
import pymupdf
from dotenv import set_key

from app.core.config import get_settings
from app.services import translator
from app.services.engine import GLOSSARY_FILE, load_glossary, translate_document


class Stopped(BaseException):
    """BaseException so page error handling does not swallow it."""


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Amharic PDF Translator")
        self.geometry("660x680")
        self.source, self.font, self.pages, self.worker = None, None, 0, None
        self.out_dir = Path("output").resolve()
        self.events = queue.Queue()
        self.resume, self.stop = threading.Event(), threading.Event()

        ctk.CTkLabel(self, text="English → Amharic (አማርኛ)", font=("", 22, "bold")).pack(pady=10)
        self.file_label = self._button("Choose PDF", self.pick_file)
        self.out_label = self._button("Output folder", self.pick_out, str(self.out_dir))
        self.font_label = self._button("Font (.ttf)", self.pick_font, "Built-in Ethiopic font")

        self.key = ctk.CTkEntry(self, width=600, show="•", placeholder_text="Gemini API key")
        self.key.insert(0, os.getenv("GEMINI_API_KEY", ""))
        self.key.pack(pady=5)

        row = ctk.CTkFrame(self)
        row.pack(pady=5)
        self.first, self.last = ctk.CTkEntry(row, width=70), ctk.CTkEntry(row, width=70)
        for label, entry, value in (("From page", self.first, "1"), ("To", self.last, "5")):
            ctk.CTkLabel(row, text=label).pack(side="left", padx=6)
            entry.insert(0, value)
            entry.pack(side="left")
        self.full = ctk.CTkCheckBox(row, text="Full document")
        self.full.pack(side="left", padx=12)

        self.ocr = ctk.CTkCheckBox(self, text="OCR scanned pages (needs Tesseract)")
        self.replace = ctk.CTkCheckBox(self, text="Write Amharic over scanned page images")
        self.ocr.pack(pady=3)
        self.replace.pack(pady=3)

        buttons = ctk.CTkFrame(self)
        buttons.pack(pady=8)
        self.start_button = ctk.CTkButton(buttons, text="Start", command=self.start)
        self.pause_button = ctk.CTkButton(buttons, text="Pause", command=self.pause)
        for b in (self.start_button, self.pause_button,
                  ctk.CTkButton(buttons, text="Stop", command=self.cancel),
                  ctk.CTkButton(buttons, text="Edit glossary", command=self.glossary)):
            b.configure(width=130)
            b.pack(side="left", padx=4)

        self.bar = ctk.CTkProgressBar(self, width=600)
        self.bar.set(0)
        self.bar.pack(pady=6)
        self.status = ctk.CTkLabel(self, text="Ready")
        self.status.pack()
        self.log = ctk.CTkTextbox(self, width=600, height=130)
        self.log.pack(pady=6)
        ctk.CTkButton(self, text="Open output folder", command=self.open_out).pack(pady=4)
        self.after(200, self.poll)

    def _button(self, text, command, value="No file selected"):
        ctk.CTkButton(self, text=text, command=command).pack(pady=(6, 0))
        label = ctk.CTkLabel(self, text=value, wraplength=600)
        label.pack()
        return label

    def pick_file(self):
        path = filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])
        if not path:
            return
        try:
            with pymupdf.open(path) as doc:
                if doc.needs_pass:
                    raise ValueError("Password-protected PDFs are not supported.")
                self.pages = len(doc)
        except Exception as exc:
            messagebox.showerror("Cannot open PDF", str(exc))
            return
        self.source = Path(path)
        self.file_label.configure(text=f"{self.source.name} ({self.pages} pages)")

    def pick_out(self):
        path = filedialog.askdirectory()
        if path:
            self.out_dir = Path(path)
            self.out_label.configure(text=path)

    def pick_font(self):
        path = filedialog.askopenfilename(filetypes=[("Font", "*.ttf *.otf")])
        if path:
            self.font = Path(path)
            self.font_label.configure(text=self.font.name)

    def glossary(self):
        load_glossary()  # creates the file on first use
        self.open_path(GLOSSARY_FILE.resolve())

    def open_out(self):
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.open_path(self.out_dir)

    def open_path(self, path):
        if hasattr(os, "startfile"):
            os.startfile(path)
        else:
            messagebox.showinfo("Location", str(path))

    def start(self):
        if self.worker and self.worker.is_alive():
            return
        try:
            first, last = (1, self.pages) if self.full.get() else (int(self.first.get()), int(self.last.get()))
            if not self.source or not 1 <= first <= last <= self.pages:
                raise ValueError("Choose a PDF and a valid page range.")
            key = self.key.get().strip()
            if not key:
                raise ValueError("Enter your Gemini API key.")
            load_glossary()
        except ValueError as exc:
            messagebox.showerror("Check settings", str(exc))
            return
        set_key(".env", "GEMINI_API_KEY", key)
        os.environ["GEMINI_API_KEY"] = key
        get_settings.cache_clear()
        translator._client.cache_clear()
        self.stop.clear()
        self.resume.set()
        self.pause_button.configure(text="Pause")
        self.bar.set(0)
        self.status.configure(text=f"Translating page {first}…")
        options = dict(font=self.font, ocr=bool(self.ocr.get()), replace_image_text=bool(self.replace.get()))
        args = (self.source, self.out_dir, first, last, options)
        self.worker = threading.Thread(target=self.run, args=args, daemon=True)
        self.worker.start()

    def run(self, source, out_dir, first, last, options):
        def checkpoint():
            self.resume.wait()
            if self.stop.is_set():
                raise Stopped

        def progress(done):
            self.events.put(("progress", done / (last - first + 1), f"Page {first + done - 1} of {last} done"))

        try:
            target = translate_document(source, out_dir, first, last, checkpoint=checkpoint,
                                        progress=progress, **options)
            report = json.loads(target.with_suffix(".report.json").read_text("utf-8"))
            note = "Finished with failed pages (still English)" if report["failed"] else "Finished"
            self.events.put(("end", f"{note}: {target}", json.dumps(report, ensure_ascii=False, indent=1)))
        except Stopped:
            self.events.put(("end", "Stopped. Start again to resume from the cache.", ""))
        except Exception as exc:
            logging.exception("Translation failed")
            self.events.put(("end", "Failed. Fix the error and press Start to resume.", str(exc)))

    def poll(self):
        while not self.events.empty():
            kind, a, b = self.events.get()
            if kind == "progress":
                self.bar.set(a)
                self.status.configure(text=b)
            else:
                self.status.configure(text=a, wraplength=600)
                self.log.insert("end", b + "\n")
        self.after(200, self.poll)

    def pause(self):
        if self.resume.is_set():
            self.resume.clear()
            self.pause_button.configure(text="Resume")
        else:
            self.resume.set()
            self.pause_button.configure(text="Pause")

    def cancel(self):
        self.stop.set()
        self.resume.set()
