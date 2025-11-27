# ============================================================
# 1. IMPORTY I STAŁE
# ============================================================

import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
import keyboard
import pygetwindow as gw
import difflib
import pyttsx3
import random
import threading
import speech_recognition as sr

# Frazy odpowiedzi po szybkim zapisie
QUICK_SAVE_PHRASES = [
    "Saved ohayo gozaimasu",
    "Got you homie",
    "MI BOMBOCLATTE SAVE",
]


# ============================================================
# 2. FUNKCJE POMOCNICZE (niezależne od klasy)
# ============================================================

def is_bg3_active() -> bool:
    """Check if Baldur’s Gate 3 window is currently active."""
    win = gw.getActiveWindow()
    if win is None or not win.title:
        return False

    title = win.title.lower()
    return "baldur" in title and "gate" in title


# ============================================================
# 3. KLASA UI GŁÓWNA DLA APLIKACJI
# ============================================================

class VCUI:
    # --------------------------------------------------------
    # 3.1 INITIALIZACJA I KONFIGURACJA GUI
    # --------------------------------------------------------
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("BG3 Voice Shortcuts")

        # Text-to-speech
        self.engine = pyttsx3.init()
        self.engine.setProperty('rate', 180)
        self.engine.setProperty("volume", 1.0)

        # Always on top
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)

        # Główna ramka
        frame = ttk.Frame(root, padding=10)
        frame.grid(row=0, column=0)

        # Status nasłuchu
        self.status_var = tk.StringVar(value="Listening: OFF")
        status_label = ttk.Label(frame, textvariable=self.status_var,
                                 font=("Segoe UI", 12, "bold"))
        status_label.grid(row=0, column=0, columnspan=2, pady=(0, 10))

        # Załadowanie GIF-ów
        self.frames_idle = self.load_gif_safe("frames_idle.gif")
        self.frames_listening = self.load_gif_safe("frame_idle.gif")
        self.frames_success = self.load_gif_safe("frames_success.gif")
        self.frames_fail = self.load_gif_safe("frame_fail.gif")

        self.frames = self.frames_idle or []
        self.current_frame = 0

        self.img_label = ttk.Label(frame)
        self.img_label.grid(row=1, column=0, columnspan=2, pady=(0, 10))

        if self.frames:
            self.animate_gif()
        else:
            self.img_label.configure(text="(No GIFs loaded)", foreground="gray")

        # Start / Stop buttons
        start_btn = ttk.Button(frame, text="Start Listening", command=self.start_listening)
        stop_btn = ttk.Button(frame, text="Stop Listening", command=self.stop_listening)
        start_btn.grid(row=2, column=0, padx=(0, 5))
        stop_btn.grid(row=2, column=1, padx=(5, 0))

        # Ostatnia komenda
        self.last_cmd_var = tk.StringVar(value="Heard: (nothing yet)")
        ttk.Label(frame, textvariable=self.last_cmd_var, font=("Segoe UI", 10)).grid(
            row=3, column=0, columnspan=2, pady=(10, 0)
        )

        # Stan nasłuchu
        self.listening = False
        self.listen_thread = None
        self.stop_listen_event = threading.Event()

        # Rozpoznawanie mowy
        self.recognizer = sr.Recognizer()
        self.recognizer.dynamic_energy_threshold = False
        self.recognizer.energy_threshold = 200

        MIC_DEVICE_INDEX = 1

        try:
            self.mic = sr.Microphone(device_index=MIC_DEVICE_INDEX)
            self.last_cmd_var.set(f"Mic Initialized (device {MIC_DEVICE_INDEX})")
        except Exception as e:
            self.mic = None
            self.last_cmd_var.set(f"Mic Error: {e}")

        # Mapa fraz do klawiszy
        self.command_map = {
            "quick save": "f5",
            "save game": "f5",
            "please save": "f5",

            "inventory": "i",
            "open inventory": "i",
            "open my bag": "i",
            "show inventory": "i",

            "end turn": "space",
            "finish turn": "space",
            "next turn": "space",

            "map": "m",
            "open map": "m",
            "show map": "m",

            "character sheet": "c",
            "open character sheet": "c",
            "show character": "c",

            "journal": "j",
            "quest log": "j",
            "open journal": "j",
        }


    # --------------------------------------------------------
    # 3.2 ŁADOWANIE I ANIMACJA GIF-ÓW
    # --------------------------------------------------------
    def load_gif_safe(self, path: str):
        """Load GIF frames safely (return empty list if fail)."""
        try:
            frames = []
            gif = Image.open(path)
            while True:
                frame = gif.copy().resize((400, 400), Image.LANCZOS)
                frames.append(ImageTk.PhotoImage(frame))
                gif.seek(len(frames))
        except:
            return []
        return frames

    def gif_state(self, state: str):
        """Switch displayed GIF frames depending on state."""
        states = {
            "idle": self.frames_idle,
            "listening": self.frames_listening,
            "success": self.frames_success,
            "fail": self.frames_fail,
        }
        new_frames = states.get(state, self.frames_idle)
        if new_frames:
            self.frames = new_frames
            self.current_frame = 0

    def animate_gif(self):
        """Loop GIF animation."""
        if not self.frames:
            return
        self.img_label.configure(image=self.frames[self.current_frame])
        self.current_frame = (self.current_frame + 1) % len(self.frames)
        self.root.after(100, self.animate_gif)


    # --------------------------------------------------------
    # 3.3 STEROWANIE NASŁUCHEM
    # --------------------------------------------------------
    def start_listening(self):
        if self.listening:
            return
        if self.listen_thread and self.listen_thread.is_alive():
            self.last_cmd_var.set("Listener already running")
            return
        if not self.mic:
            self.last_cmd_var.set("Cannot start: no microphone")
            return

        self.listening = True
        self.status_var.set("Listening: ON")
        self.last_cmd_var.set("Heard: (listening started)")
        self.gif_state("listening")

        self.stop_listen_event.clear()
        self.listen_thread = threading.Thread(target=self.listen_loop, daemon=True)
        self.listen_thread.start()

    def stop_listening(self):
        if not self.listening:
            return

        self.listening = False
        self.status_var.set("Listening: OFF")
        self.last_cmd_var.set("Heard: (listening stopped)")
        self.gif_state("idle")

        self.stop_listen_event.set()

        if self.listen_thread:
            self.listen_thread.join(timeout=1)
            self.listen_thread = None


    # --------------------------------------------------------
    # 3.4 PĘTLA NASŁUCHU MIKROFONU
    # --------------------------------------------------------
    def listen_loop(self):
        """Thread: listening to the microphone."""
        if not self.mic:
            return

        with self.mic as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=0.3)

        while not self.stop_listen_event.is_set():
            try:
                with self.mic as source:
                    audio = self.recognizer.listen(
                        source,
                        timeout=1.3,
                        phrase_time_limit=1.3,
                    )
            except sr.WaitTimeoutError:
                self.root.after(0, lambda: self.last_cmd_var.set("Listening... (no speech detected)"))
                continue

            # Recognition
            try:
                text = self.recognizer.recognize_google(audio).lower().strip()
            except sr.UnknownValueError:
                self.root.after(0, lambda: (
                    self.gif_state("fail"),
                    self.last_cmd_var.set("Heard something, but couldn't understand")
                ))
                continue
            except sr.RequestError as e:
                self.root.after(0, lambda: (
                    self.gif_state("fail"),
                    self.last_cmd_var.set(f"Recognition error: {e}")
                ))
                continue

            if text:
                self.root.after(0, self.text_handling, text)


    # --------------------------------------------------------
    # 3.5 OBSŁUGA ROZPOZNANEGO TEKSTU
    # --------------------------------------------------------
    def text_handling(self, text: str):
        self.last_cmd_var.set(f"Heard: {text!r}")

        if not is_bg3_active():
            self.status_var.set("Listening: ON (BG3 not active)")
            self.gif_state("fail")
            self.last_cmd_var.set(f"Heard: {text!r} (but BG3 not active)")
            return
        else:
            self.status_var.set("Listening: ON (BG3 active)")

        matched = self.text_comm_matching(text)

        if not matched:
            self.gif_state("fail")
            self.last_cmd_var.set(f"Heard: {text!r} -> No command matched")

    def text_comm_matching(self, text: str) -> bool:
        """Match recognized text to command phrases."""
        # Exact match
        for phrase, key in self.command_map.items():
            if phrase in text:
                try:
                    keyboard.send(key)
                    self.gif_state("success")
                    self.last_cmd_var.set(
                        f"Heard: {text!r} -> Sent key: {key!r} (match: {phrase!r})"
                    )
                except Exception as e:
                    self.last_cmd_var.set(f"Heard: {text!r} -> Error sending key: {e}")
                return True

        # Fuzzy match
        best_phrase = None
        best_score = 0.0

        for phrase in self.command_map:
            score = difflib.SequenceMatcher(None, text, phrase).ratio()
            if score > best_score:
                best_score = score
                best_phrase = phrase

        if best_phrase and best_score >= 0.6:
            key = self.command_map[best_phrase]
            try:
                keyboard.send(key)
                self.gif_state("success")
                self.last_cmd_var.set(
                    f"Heard: {text!r} -> Sent key: {key!r} (fuzzy match: {best_phrase!r}, score={best_score:.2f})"
                )
            except Exception as e:
                self.last_cmd_var.set(f"Heard: {text!r} -> Error sending key: {e}")
            return True

        return False


# ============================================================
# 4. URUCHOMIENIE APLIKACJI
# ============================================================

if __name__ == "__main__":
    root = tk.Tk()
    app = VCUI(root)
    root.mainloop()
