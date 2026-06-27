from gtts import gTTS
import customtkinter as ctk
import threading
import random
import os
from tkinter import messagebox
import subprocess
from pygame import mixer
import time

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")
filename = "temp.mp3"


WORDS_FILE = "saved_words.txt"
DEFAULT_WORDS = [
    "Necessary",
    "Stationary",
    "Separate",
    "Affect",
    "Embarrassed",
    "Complement",
    "Accommodation",
    "Rhythm"
]


# ---------- BULLETPROOF AUDIO SETUP ----------
# 1. Driver Selection
if os.name == 'nt':
    # We try directx first, but if it causes issues, we'll let it fallback safely
    os.environ['SDL_AUDIODRIVER'] = 'directx'
else:
    os.environ['SDL_AUDIODRIVER'] = 'alsa'

# 2. Layered Initialization (Keeps trying until it finds a working system)
try:
    # Try high-quality standard setup with chosen driver
    mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
except Exception:
    try:
        # If that fails on Windows, clear the driver lock and try standard WASAPI
        if os.name == 'nt':
            os.environ['SDL_AUDIODRIVER'] = 'wasapi'
        mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
    except Exception:
        try:
            # If still failing, strip out custom frequencies and force a generic init
            mixer.init()
        except Exception as e:
            print(f"Critical Audio Error: {e}")

def play_audio(text, accent):
    tld = "co.uk" if accent == "british" else "com"
    filename = "temp.mp3"

    # Generate the speech file
    try:
        gTTS(text, lang="en", tld=tld).save(filename)

        # Explicitly make sure the file exists before loading
        if os.path.exists(filename):
            mixer.music.load(filename)
            mixer.music.play()

            while mixer.music.get_busy():
                time.sleep(0.1)

            mixer.music.unload()
            
            # Tiny delay to give Windows time to completely let go of the file
            time.sleep(0.1)
        return True
    except Exception as e:
        with open("error.txt", "w") as error:
            error.write(str(e))
        return False

def load_saved_words():
    if os.path.exists(WORDS_FILE):
        with open(WORDS_FILE, "r", encoding="utf-8") as f:
            words = [line.strip() for line in f if line.strip()]
            if words:
                return words
    return DEFAULT_WORDS

def save_words(words):
    with open(WORDS_FILE, "w", encoding="utf-8") as f:
        for w in words:
            f.write(w + "\n")

def load_wrong_words():
    if os.path.exists("Wrong_Words.txt"):
        with open("Wrong_Words.txt", "r", encoding="utf-8") as f:
            words = [line.strip() for line in f if line.strip()]
            return list(dict.fromkeys(words))  # remove duplicates, keep order
    return []

class ConfirmDialog(ctk.CTkToplevel):
    def __init__(self, parent, title, message, icon=None):
        super().__init__(parent)

        self.result = False

        self.title(title)
        self.geometry("340x170")
        self.resizable(False, False)
        self.transient(parent)

        text = f"{icon} {message}" if icon else message

        label = ctk.CTkLabel(
            self,
            text=text,
            wraplength=300,
            font=("Segoe UI", 14),
            justify="center"
        )
        label.pack(padx=20, pady=(25, 15))

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(pady=(0, 20))

        ctk.CTkButton(
            btns, text="Confirm", width=120,
            fg_color="#ef4444", hover_color="#dc2626",
            command=self._confirm
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            btns, text="Cancel", width=120,
            command=self._cancel
        ).pack(side="left", padx=6)

        self.after(10, lambda: self._center_and_modal(parent))

    def _confirm(self):
        self.result = True
        self.destroy()

    def _cancel(self):
        self.destroy()

    def _center_and_modal(self, parent):
        self.update_idletasks()

        x = parent.winfo_x() + (parent.winfo_width() - self.winfo_width()) // 2
        y = parent.winfo_y() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")

        self.grab_set()
        self.focus()

class InfoDialog(ctk.CTkToplevel):
    def __init__(self, parent, title, message, icon=None):
        super().__init__(parent)

        self.title(title)
        self.geometry("320x160")
        self.resizable(False, False)
        self.transient(parent)

        text = f"{icon} {message}" if icon else message

        label = ctk.CTkLabel(
            self,
            text=text,
            wraplength=280,
            font=("Segoe UI", 14),
            justify="center"
        )
        label.pack(padx=20, pady=(25, 15))

        button = ctk.CTkButton(self, text="OK", width=100, command=self.destroy)
        button.pack(pady=(0, 20))

        # 🔑 defer positioning + modal grab
        self.after(10, lambda: self._center_and_modal(parent))

    def _center_and_modal(self, parent):
        self.update_idletasks()

        pw = parent.winfo_width()
        ph = parent.winfo_height()
        px = parent.winfo_x()
        py = parent.winfo_y()

        w = self.winfo_width()
        h = self.winfo_height()

        x = px + (pw - w) // 2
        y = py + (ph - h) // 2

        self.geometry(f"+{x}+{y}")

        self.grab_set()
        self.focus()



# ---------- APP ----------
class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Spelling & Listening Trainer")
        self.geometry("680x740")
        self.resizable(False, False)
        self.session_finished = False

        # STATE
        self.words = []
        self.index = 0
        self.current = ""
        self.correct = 0
        self.wrong = 0
        self.audio_playing = False
        self.paused = False
        self.after_job = None

        # OPTIONS
        self.mode = ctk.StringVar(value="type")
        self.accent = ctk.StringVar(value="british")
        self.order = ctk.StringVar(value="normal")
        self.pause_time = ctk.StringVar(value="2")

        # HEADER BAR
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(20, 10), padx=20)

        ctk.CTkLabel(
            header,
            text="🎧 Spelling & Listening Trainer",
            font=("Segoe UI", 26, "bold")
        ).pack()

        ctk.CTkButton(
            header,
            text="About",
            width=72,
            height=30,
            font=("Segoe UI", 15),
            fg_color="transparent",
            hover_color="#1f2937",
            text_color="#93c5fd",
            command=self.show_about
        ).pack(side="right")

        ctk.CTkButton(
            header,
            text="Donate",
            width=75,
            height=33,
            font=("Segoe UI", 18),
            fg_color="transparent",
            hover_color="#1f2937",
            text_color="#93c5fd",
            command=self.show_donate
        ).pack(side = "right")

        ctk.CTkButton(
            header,
            text="Contact",
            width=73,
            height=31,
            font=("Segoe UI", 16),
            fg_color="transparent",
            hover_color="#1f2937",
            text_color="#93c5fd",
            command=self.show_contact
        ).pack(side = "right")

        # 🔥 REMINDING DISPLAY
        self.remind_label = ctk.CTkLabel(
            header,
            text=f"🔥 Make sure you practice everyday",
            font=("Segoe UI", 14, "bold"),
            text_color="#f97316"
        )
        self.remind_label.pack(pady=(6, 0))

        # CARD
        self.card = ctk.CTkFrame(self, corner_radius=20)
        self.card.pack(padx=30, pady=10, fill="both", expand=True)

        # OPTIONS
        self.opt = ctk.CTkFrame(self.card)
        self.opt.pack(pady=10)

        self.make_option("Mode", self.mode, ["type", "listen", "wrong words"], 0)
        self.make_option("Accent", self.accent, ["british", "american"], 1)


        # LISTEN SETTINGS
        self.listen_frame = ctk.CTkFrame(self.card)
        ctk.CTkLabel(self.listen_frame, text="Pause after audio (sec):").pack(side="left", padx=6)
        ctk.CTkEntry(self.listen_frame, width=60, textvariable=self.pause_time).pack(side="left")

        # START BUTTON
        self.start_btn = ctk.CTkButton(
            self.card, text="▶ Start",
            height=45, font=("Segoe UI", 16, "bold"),
            command=self.start
        )
        self.start_btn.pack(pady=(10, 8))

        # RESET BUTTON ROW
        self.reset_row = ctk.CTkFrame(self.card)
        self.reset_row.pack(pady=(0, 10))

        # RESET BUTTON
        self.reset_btn = ctk.CTkButton(
            self.reset_row,
            text="🔄 Reset Words",
            height=35,
            command=self.reset_words
        )
        self.reset_btn.pack(side="left", padx=6)

        # RELOAD BUTTON
        self.reload_btn = ctk.CTkButton(
            self.reset_row,
            text="♻️ Reload Saved Words",
            height=35,
            command=self.reload_saved_words
        )
        self.reload_btn.pack(side="left", padx=6)

        # Shuffle
        self.shuffle_btn = ctk.CTkButton(
            self.reset_row,
            text="🔀 Shuffle Words",
            height=40,
            font=("Segoe UI", 14, "bold"),
            command=self.shuffle_words
        )
        self.shuffle_btn.pack(anchor="w", pady=10, padx=25)

        # 🆕 WORD INPUT BOX
        self.word_input_title = ctk.CTkLabel(
            self.card,
            text="✍️ Enter your own words (one per line):",
            font=("Segoe UI", 14, "bold")
        )
        self.word_input_title.pack(anchor="w", padx=20)

        self.word_input = ctk.CTkTextbox(
            self.card,
            height=120,
            width=560,
            font=("Segoe UI", 14)
        )
        self.word_input.pack(pady=(6, 14))
        saved = load_saved_words()
        self.word_input.insert("1.0", "\n".join(saved))

        # INFO
        self.counter = ctk.CTkLabel(self.card, text="", font=("Segoe UI", 14))
        self.counter.pack()

        self.word_label = ctk.CTkLabel(self.card, text="", font=("Segoe UI", 34, "bold"))
        self.word_label.pack(pady=20)

        self.entry = ctk.CTkEntry(self.card, width=320, height=45, font=("Segoe UI", 18))

        self.result = ctk.CTkLabel(self.card, text="", font=("Segoe UI", 18, "bold"))
        self.result.pack(pady=8)

        # MAIN PROGRESS BAR
        self.progress = ctk.CTkProgressBar(
            self,
            width=420,
            height=8,
            progress_color="#60a5fa",  # bright bar
            fg_color="#0f172a",
            corner_radius=10
        )
        self.progress.pack(pady=(0, 4))
        self.progress.set(0)

        self.progress_text = ctk.CTkLabel(self, text="0%")
        self.progress_text.pack()
        self.glow_pulse()

        # BUTTONS
        self.btns = ctk.CTkFrame(self.card)
        self.submit_btn = ctk.CTkButton(self.btns, text="✔ Submit", width=120, command=self.check)
        self.replay_btn = ctk.CTkButton(self.btns, text="🔊 Replay", width=120, command=self.replay)
        self.pause_btn = ctk.CTkButton(self.btns, text="⏸ Pause", width=120, command=self.toggle_pause)

    def shuffle_words(self):
        text = self.word_input.get("1.0", "end").strip()
        words = [w.strip() for w in text.splitlines() if w.strip()]

        if not words:
            return

        random.shuffle(words)

        self.word_input.delete("1.0", "end")
        self.word_input.insert("1.0", "\n".join(words))

    def load_words_into_textbox(self):
        """Load correct words into the input box based on mode"""
        self.word_input.delete("1.0", "end")

        if self.mode.get() == "wrong words":
            words = load_wrong_words()
            if words:
                self.word_input.insert("1.0", "\n".join(words))
            else:
                self.word_input.insert("1.0", "")
                InfoDialog(
                    self,
                    "No Wrong Words",
                    "No wrong words found yet.\nPractice first!\nTo practice change mode to type.",
                    icon="ℹ️"
                )
        else:
            saved = load_saved_words()
            self.word_input.insert("1.0", "\n".join(saved))

    def reset_words(self):
        dialog = ConfirmDialog(
            self,
            "Reset Words",
            "Are you sure you want to reset to the default word list?",
            icon="⚠️"
        )
        self.wait_window(dialog)

        if not dialog.result:
            return

        # Reset textbox
        self.word_input.delete("1.0", "end")
        self.word_input.insert("1.0", "\n".join(DEFAULT_WORDS))

        # Save defaults immediately
        save_words(DEFAULT_WORDS)

        InfoDialog(
            self,
            "Reset Complete",
            "Word list has been reset to the default words.",
            icon="🔄"
        )

    def reload_saved_words(self):
        saved = load_saved_words()

        self.word_input.delete("1.0", "end")
        self.word_input.insert("1.0", "\n".join(saved))

        InfoDialog(
            self,
            "Reloaded",
            "Saved word list has been reloaded successfully.",
            icon="♻️"
        )

    # ---------- UI ----------
    def make_option(self, label, var, values, col):
        ctk.CTkLabel(self.opt, text=label).grid(row=0, column=col)
        ctk.CTkOptionMenu(
            self.opt, variable=var, values=values,
            command=self.on_mode_change if label == "Mode" else None
        ).grid(row=1, column=col, padx=12)

    def on_mode_change(self, value):
        if value == "listen":
            self.listen_frame.pack(pady=(5, 10), before=self.start_btn)
        else:
            self.listen_frame.pack_forget()

        # 🔑 NEW: update textbox content immediately
        self.load_words_into_textbox()

    def show_about(self):
        about = ctk.CTkToplevel(self)
        about.title("About")
        about.geometry("380x340")
        about.resizable(False, False)
        about.transient(self)

        ctk.CTkLabel(
            about,
            text="🎧 Spelling & Listening Trainer",
            font=("Segoe UI", 18, "bold")
        ).pack(pady=(25, 8))

        ctk.CTkLabel(
            about,
            text="Version: 3.0.0",
            font=("Segoe UI", 14)
        ).pack(pady=(0, 15))

        ctk.CTkLabel(
            about,
            text=(
                "An application to practice\n"
                "spelling and listening skills\n"
                "using your own custom words.\n\n"
                "Built with Python & CustomTkinter"
            ),
            font=("Segoe UI", 13),
            justify="center"
        ).pack(pady=10)

        ctk.CTkLabel(
            about,
            text="Built by 🌟Lin Bhone Pyae@Alfred🌟",
            font = ("Segoe UI", 20),
            justify = "center"
        ).pack(pady=11)

        ctk.CTkButton(
            about,
            text="OK",
            width=100,
            command=about.destroy
        ).pack(pady=(10, 20))

        about.after(10, lambda: self._center_and_focus(about))

    def show_donate(self):
        donate = ctk.CTkToplevel(self)
        donate.title("Donate please🙏")
        donate.geometry("950x550")
        donate.resizable(False, False)
        donate.transient(self)

        ctk.CTkLabel(
            donate,
            text="🎧 Spelling & Listening Trainer DONATE PLEASE🙏",
            font=("Segoe UI", 18, "bold")
        ).pack(pady=(25, 8))

        ctk.CTkLabel(
            donate,
            text="Version: 3.0.0",
            font=("Segoe UI", 14)
        ).pack(pady=(0, 15))

        ctk.CTkLabel(
            donate,
            text=(
                'When I first created "Spelling Bee" App, my goal was to solve a problem we all face.\n'
                "After months of late nights, coding, and testing, I built an app that genuinely makes english be learnt much easier.\n\n"
                "I want to keep this app 100% free and ad-free so anyone can use it without interruption:\n"
                "You can help keep this project alive by making a secure donation today.\n"
                "If you can't support financially, sharing the app with your friends and leaving a positive review is just as valuable.\n\n"
                "Thank you for being a part of this journey\n"
                "True community is built on the simple belief that we are stronger together❤️ ❤️ ❤️ "
            ),
            font=("Segoe UI", 17),
            justify="center"
        ).pack(pady=10)

        ctk.CTkLabel(
            donate,
            text=(
                "KBZ Pay: 092014073\n"
                "AYA Pay: 092014073\n"
            ),
            font = ("Segoe UI", 20),
            justify = "center"
        ).pack(pady=11)

        ctk.CTkButton(
            donate,
            text="OK",
            width=100,
            command=donate.destroy
        ).pack(pady=(10, 20))

        donate.after(10, lambda: self._center_and_focus(donate))

    def show_contact(self):
        contact = ctk.CTkToplevel(self)
        contact.title("Contact")
        contact.geometry("500x300")
        contact.resizable(False, False)
        contact.transient(self)

        ctk.CTkLabel(
            contact,
            text="Contact📞📞📞 for 🎧 Spelling & Listening Trainer",
            font=("Segoe UI", 18, "bold")
        ).pack(pady=(25, 8))

        ctk.CTkLabel(
            contact,
            text="Version: 3.0.0",
            font=("Segoe UI", 14)
        ).pack(pady=(0, 15))

        ctk.CTkLabel(
            contact,
            text="Contact PHONE NUMBER: 092014073",
            font = ("Segoe UI", 20),
            justify = "center"
        ).pack(pady=10)

        ctk.CTkLabel(
            contact,
            text="README: Contact only if BIG ISSUES or PROBLEMS",
            font = ("Segoe UI", 20),
            justify = "center"
        ).pack(pady=11)

        ctk.CTkButton(
            contact,
            text="OK",
            width=100,
            command=contact.destroy
        ).pack(pady=(10, 20))

        contact.after(10, lambda: self._center_and_focus(contact))

    def _center_and_focus(self, win):
        win.update_idletasks()

        x = self.winfo_x() + (self.winfo_width() - win.winfo_width()) // 2
        y = self.winfo_y() + (self.winfo_height() - win.winfo_height()) // 2

        win.geometry(f"+{x}+{y}")

        try:
            win.grab_set()
        except Exception:
            pass

        win.focus()

    # ---------- START ----------
    def start(self):
        self.session_finished = False
        self.index = self.correct = self.wrong = 0
        self.listen_frame.pack_forget()
        self.progress.set(0)
        self.progress_text.configure(text="0%")

        # 🆕 GET WORDS FROM INPUT BOX
        text = self.word_input.get("1.0", "end").strip()
        if text:
            self.words = [w.strip().lower() for w in text.splitlines() if w.strip()]
        else:
            self.words = DEFAULT_WORDS.copy()

        if not self.words:
            messagebox.showerror("Error", "Please enter at least one word.")
            return

        save_words(self.words)
        self.toast("💾 Words saved")

        self.opt.pack_forget()
        self.reset_row.pack_forget()
        self.start_btn.pack_forget()
        self.word_input.pack_forget()
        self.btns.pack(pady=10)
        self.counter.pack()
        self.word_label.pack(pady=20)
        self.result.pack(pady=8)

        if self.mode.get() != "listen":
            self.entry.pack(pady=10)
            self.submit_btn.pack(side="left", padx=8)
            self.replay_btn.pack(side="left", padx=8)
            self.entry.bind("<Return>", lambda e: self.check())
        else:
            self.replay_btn.pack(side="left", padx=8)
            self.pause_btn.pack(side="left", padx=8)

        self.next_word()

    # ---------- FLOW ----------
    def next_word(self):
        if self.index >= len(self.words):
            self.progress.set(1)
            self.progress_text.configure(text="100%")

            acc = int((self.correct / len(self.words)) * 100)

            finished = ctk.CTkToplevel(self)
            finished.title("Finished 🎉")
            finished.geometry("360x250")
            finished.resizable(False, False)
            finished.transient(self)

            # 🚫 Disable window close button
            finished.protocol("WM_DELETE_WINDOW", lambda: None)

            ctk.CTkLabel(
                finished,
                text="🏆 Session Complete!",
                font=("Segoe UI", 20, "bold")
            ).pack(pady=(25, 10))

            ctk.CTkLabel(
                finished,
                text=f"🔥 Practice everyday to be more perfect",
                font=("Segoe UI", 15, "bold"),
                text_color="#f97316"
            ).pack(pady=(0, 10))

            ctk.CTkLabel(
                finished,
                text=f"✅ Correct: {self.correct}\n❌ Wrong: {self.wrong}\n🎯 Accuracy: {acc}%",
                font=("Segoe UI", 15),
                justify="center"
            ).pack(pady=10)

            ctk.CTkButton(
                finished,
                text="🔁 Restart",
                height=42,
                font=("Segoe UI", 15, "bold"),
                command=lambda: (finished.destroy(), self.restart_app())
            ).pack(pady=(20, 0))

            finished.grab_set()
            finished.focus()

            return

        self.current = self.words[self.index]
        self.counter.configure(text=f"{self.index + 1} / {len(self.words)}")
        self.word_label.configure(text="Listen 👂" if self.mode.get() == "listen" else "Type ⌨️")
        self.entry.delete(0, "end")
        self.result.configure(text="")
        value = (self.index + 1) / len(self.words)
        percent = int(((self.index + 1) / len(self.words)) * 100)
        self.progress_text.configure(text=f"{percent}%")

        self.play()

    # ---------- TOAST ----------
    def toast(self, text, duration=1500):
        toast = ctk.CTkLabel(
            self,
            text=text,
            corner_radius=10,
            fg_color="#1e293b",
            text_color="white",
            font=("Segoe UI", 13)
        )
        toast.place(relx=0.5, rely=0.92, anchor="center")
        self.after(duration, toast.destroy)

    def glow_pulse(self):
        if not hasattr(self, "glow_on"):
            self.glow_on = True

        color1 = "#3b82f6"
        color2 = "#93c5fd"

        self.progress.configure(
            progress_color=color1 if self.glow_on else color2
        )

        self.glow_on = not self.glow_on
        self.after(500, self.glow_pulse)

    # ---------- AUDIO ----------
    def play(self):
        if self.audio_playing or self.paused:
            return

        def task():
            self.audio_playing = True
            self.replay_btn.configure(state="disabled")
            if not play_audio(self.current, self.accent.get()):
                InfoDialog(
                    self,
                    "NO internet connection or other problems",
                    "Connect to internet to get VOICE and could be other problems too",
                    icon="⚠️"
                ) 

            self.audio_playing = False
            self.replay_btn.configure(state="normal")

            if self.mode.get() == "listen" and not self.paused:
                self.after_job = self.after(2000, self.auto_next)

        threading.Thread(target=task, daemon=True).start()

    def auto_next(self):
        if not self.paused:
            self.index += 1
            self.next_word()

    # ---------- TYPE ----------
    def check(self):
        ans = self.entry.get().strip().lower()
        if not ans:
            return

        if ans == self.current:
            self.correct += 1
            self.result.configure(
                text=f"✅ Correct ({self.correct}/{len(self.words)})",
                text_color="lightgreen"
            )
        else:
            self.wrong += 1
            self.result.configure(
                text=f"❌ ({self.wrong}/{len(self.words)}) — {self.current}",
                text_color="#ff6b6b"
            )
            with open("Wrong_Words.txt", "a") as f:
                f.write(self.current + "\n")

        self.index += 1
        self.after(700, self.next_word)

    # ---------- CONTROLS ----------
    def replay(self):
        if not self.audio_playing:
            self.play()

    def toggle_pause(self):
        self.paused = not self.paused
        self.pause_btn.configure(text="▶ Resume" if self.paused else "⏸ Pause")

    def restart_app(self):
        self.reset_to_initial_state()
        self.toast("🔁 Restarted")

    def reset_to_initial_state(self):
        # Clear runtime state
        self.words = []
        self.index = 0
        self.current = ""
        self.correct = 0
        self.wrong = 0
        self.paused = False
        self.audio_playing = False

        # Cancel timers
        if self.after_job:
            self.after_cancel(self.after_job)
            self.after_job = None

        # Reset progress
        self.progress.set(0)
        self.progress_text.configure(text="0%")

        # Hide gameplay widgets
        self.entry.pack_forget()
        self.btns.pack_forget()
        self.pause_btn.pack_forget()
        self.listen_frame.pack_forget()

        self.counter.pack_forget()
        self.word_label.pack_forget()
        self.result.pack_forget()

        # Reset texts
        self.counter.configure(text="")
        self.word_label.configure(text="")
        self.result.configure(text="")

        # Restore first-screen layout (same order as __init__)
        self.opt.pack(pady=10)
        self.start_btn.pack(pady=(10, 8))
        self.reset_row.pack(pady=(0, 10))

        self.word_input_title.pack(anchor="w", padx=20)
        self.word_input.pack(pady=(6, 14))

        # 🔑 Restore textbox EXACTLY like startup
        self.word_input.delete("1.0", "end")
        self.word_input.insert("1.0", "\n".join(load_saved_words()))
        
        self.remind_label.configure(text=f"🔥 Make sure you practice everyday")

        # Remove leftover bindings
        self.entry.unbind("<Return>")

    def show_start_screen(self):
        # --- Hide gameplay widgets ---
        self.entry.pack_forget()
        self.btns.pack_forget()
        self.pause_btn.pack_forget()
        self.listen_frame.pack_forget()

        self.counter.pack_forget()
        self.word_label.pack_forget()
        self.result.pack_forget()

        # --- Reset texts ---
        self.word_label.configure(text="")
        self.result.configure(text="")
        self.counter.configure(text="")

        # --- Restore EXACT original order ---
        self.opt.pack(pady=10)
        self.start_btn.pack(pady=(10, 8))
        self.reset_row.pack(pady=(0, 10))

        self.word_input_title.pack(anchor="w", padx=20)
        self.word_input.pack(pady=(6, 14))


# ---------- RUN ----------
app = App()
app.mainloop()
