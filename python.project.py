import tkinter as tk
from tkinter import ttk
import sqlite3
import os
import sys
import random
import threading
import winsound

# --- HELPER FOR EXE ---
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# --- DATABASE MANAGER ---
class DatabaseManager:
    def __init__(self):
        self.conn = sqlite3.connect("quiz_results.db")
        self.cursor = self.conn.cursor()
        self.create_table()

    def create_table(self):
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS scores 
            (id INTEGER PRIMARY KEY AUTOINCREMENT, student_num TEXT UNIQUE, name TEXT, score INTEGER, status TEXT)''')
        self.conn.commit()

    def save_score(self, std_num, name, score, status):
        try:
            self.cursor.execute("INSERT INTO scores (student_num, name, score, status) VALUES (?, ?, ?, ?)",
                                (std_num, name, score, status))
        except sqlite3.IntegrityError:
            self.cursor.execute("UPDATE scores SET score = ?, status = ?, name = ? WHERE student_num = ?",
                                (score, status, name, std_num))
        self.conn.commit()

    def fetch_records(self, search_query=""):
        if search_query:
            self.cursor.execute("SELECT student_num, name, score, status FROM scores WHERE name LIKE ? OR student_num LIKE ?",
                                (f'%{search_query}%', f'%{search_query}%'))
        else:
            self.cursor.execute("SELECT student_num, name, score, status FROM scores ORDER BY id DESC")
        return self.cursor.fetchall()

    def update_record(self, std_num, new_score):
        status = "PASSED" if int(new_score) >= 6 else "FAILED"
        self.cursor.execute("UPDATE scores SET score = ?, status = ? WHERE student_num = ?", (new_score, status, std_num))
        self.conn.commit()

    def delete_record(self, std_num):
        self.cursor.execute("DELETE FROM scores WHERE student_num = ?", (std_num,))
        self.conn.commit()


# ─────────────────────────────────────────────────────────────────────────────
# CUSTOM DIALOG BASE
# ─────────────────────────────────────────────────────────────────────────────
class IronDialog(tk.Toplevel):
    """Base class for all themed Iron Man dialogs."""
    COLORS = {
        "bg":       "#1a0a0c",
        "card":     "#2d1215",
        "iron_red": "#e63946",
        "gold":     "#f4c430",
        "arc_blue": "#4d9eff",
        "text":     "#ffffff",
        "border":   "#f4c430",
        "dim":      "#888888",
    }

    def __init__(self, parent, title="JARVIS"):
        super().__init__(parent)
        self.parent = parent
        self.result = None

        # Window chrome
        self.overrideredirect(True)          # remove OS title bar
        self.configure(bg=self.COLORS["border"])
        self.resizable(False, False)
        self.grab_set()                       # modal

        # Outer gold border frame
        outer = tk.Frame(self, bg=self.COLORS["border"], padx=2, pady=2)
        outer.pack(fill="both", expand=True)

        # Inner dark card
        self.card = tk.Frame(outer, bg=self.COLORS["card"])
        self.card.pack(fill="both", expand=True)

        # Custom title bar
        title_bar = tk.Frame(self.card, bg=self.COLORS["bg"], height=36)
        title_bar.pack(fill="x")
        title_bar.pack_propagate(False)

        tk.Label(title_bar, text="⚙  " + title.upper(),
                 font=("Courier", 10, "bold"),
                 fg=self.COLORS["gold"], bg=self.COLORS["bg"]).pack(side="left", padx=12, pady=8)

        close_btn = tk.Label(title_bar, text="✕", font=("Courier", 12, "bold"),
                             fg=self.COLORS["dim"], bg=self.COLORS["bg"], cursor="hand2")
        close_btn.pack(side="right", padx=12)
        close_btn.bind("<Button-1>", lambda e: self._cancel())
        close_btn.bind("<Enter>",    lambda e: close_btn.config(fg=self.COLORS["iron_red"]))
        close_btn.bind("<Leave>",    lambda e: close_btn.config(fg=self.COLORS["dim"]))

        # Separator
        tk.Frame(self.card, bg=self.COLORS["border"], height=1).pack(fill="x")

        # Body area (subclasses populate this)
        self.body_frame = tk.Frame(self.card, bg=self.COLORS["card"], padx=30, pady=20)
        self.body_frame.pack(fill="both", expand=True)

        # Allow dragging
        title_bar.bind("<ButtonPress-1>",   self._start_drag)
        title_bar.bind("<B1-Motion>",       self._do_drag)

        self._center()

    def _center(self):
        self.update_idletasks()
        pw = self.parent.winfo_rootx() + self.parent.winfo_width()  // 2
        ph = self.parent.winfo_rooty() + self.parent.winfo_height() // 2
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        self.geometry(f"+{pw - w//2}+{ph - h//2}")

    def _start_drag(self, e):
        self._dx, self._dy = e.x, e.y

    def _do_drag(self, e):
        x = self.winfo_x() + e.x - self._dx
        y = self.winfo_y() + e.y - self._dy
        self.geometry(f"+{x}+{y}")

    def _cancel(self):
        self.result = None
        self.destroy()

    # helper: standard gold/red button
    def _btn(self, parent, text, bg, fg, cmd, width=12):
        b = tk.Button(parent, text=text, font=("Courier", 10, "bold"),
                      bg=bg, fg=fg, relief="flat", width=width,
                      activebackground=bg, activeforeground=fg,
                      cursor="hand2", command=cmd, pady=8)
        b.bind("<Enter>", lambda e: b.config(bg=self._lighten(bg)))
        b.bind("<Leave>", lambda e: b.config(bg=bg))
        return b

    @staticmethod
    def _lighten(hex_color):
        """Slightly lighten a hex color for hover effect."""
        hex_color = hex_color.lstrip("#")
        r, g, b = (int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        r, g, b = min(255, r+30), min(255, g+30), min(255, b+30)
        return f"#{r:02x}{g:02x}{b:02x}"


# ─────────────────────────────────────────────────────────────────────────────
# MISSION COMPLETE DIALOG
# ─────────────────────────────────────────────────────────────────────────────
class MissionCompleteDialog(IronDialog):
    def __init__(self, parent, score, status, name):
        super().__init__(parent, title="STARK INDUSTRIES")

        C = self.COLORS
        bf = self.body_frame

        # Arc reactor icon
        tk.Label(bf, text="⚡", font=("Arial", 36),
                 fg=C["arc_blue"], bg=C["card"]).pack(pady=(0, 10))

        # Score headline
        tk.Label(bf, text=f"MISSION COMPLETE: {score}/10",
                 font=("Courier", 16, "bold"),
                 fg=C["gold"], bg=C["card"]).pack()

        # Status badge
        badge_color = "#2ecc71" if status == "PASSED" else C["iron_red"]
        badge_frame = tk.Frame(bf, bg=badge_color, padx=14, pady=4)
        badge_frame.pack(pady=10)
        tk.Label(badge_frame, text=f"◆  STATUS: {status}  ◆",
                 font=("Courier", 13, "bold"),
                 fg="white", bg=badge_color).pack()

        # Name
        tk.Label(bf, text=f"Well done, {name}.",
                 font=("Courier", 11),
                 fg="#cccccc", bg=C["card"]).pack(pady=(4, 20))

        # JARVIS quip
        quips_pass = [
            "Jarvis: Excellent targeting, pilot.",
            "Jarvis: Suit performance: optimal.",
            "Jarvis: Tony would be impressed.",
        ]
        quips_fail = [
            "Jarvis: Recalibration recommended.",
            "Jarvis: Arc reactor needs charging.",
            "Jarvis: Better luck next deployment.",
        ]
        quip = random.choice(quips_pass if status == "PASSED" else quips_fail)
        tk.Label(bf, text=f"🤖  {quip}",
                 font=("Courier", 9, "italic"),
                 fg=C["arc_blue"], bg=C["card"]).pack(pady=(0, 20))

        # Separator
        tk.Frame(bf, bg=C["border"], height=1).pack(fill="x", pady=(0, 16))

        # OK button
        btn_row = tk.Frame(bf, bg=C["card"])
        btn_row.pack()
        self._btn(btn_row, "✓  ACKNOWLEDGED", C["iron_red"], "white",
                  self._ok, width=20).pack()

    def _ok(self):
        self.result = "ok"
        self.destroy()

    @classmethod
    def show(cls, parent, score, status, name):
        dlg = cls(parent, score, status, name)
        parent.wait_window(dlg)
        return dlg.result


# ─────────────────────────────────────────────────────────────────────────────
# EDIT SCORE DIALOG
# ─────────────────────────────────────────────────────────────────────────────
class EditScoreDialog(IronDialog):
    def __init__(self, parent):
        super().__init__(parent, title="EDIT RECORD")

        C = self.COLORS
        bf = self.body_frame

        tk.Label(bf, text="✏  ENTER NEW SCORE",
                 font=("Courier", 13, "bold"),
                 fg=C["gold"], bg=C["card"]).pack(pady=(0, 6))

        tk.Label(bf, text="Range: 0 – 10",
                 font=("Courier", 9), fg=C["dim"], bg=C["card"]).pack()

        # Score entry with spinbox feel
        entry_frame = tk.Frame(bf, bg=C["arc_blue"], padx=2, pady=2)
        entry_frame.pack(pady=16)
        self._var = tk.StringVar(value="")
        entry = tk.Entry(entry_frame, textvariable=self._var,
                         font=("Courier", 22, "bold"),
                         width=5, justify="center",
                         bg=C["bg"], fg=C["gold"],
                         insertbackground=C["gold"],
                         bd=0, highlightthickness=0)
        entry.pack(ipady=8, ipadx=4)
        entry.focus_set()
        entry.bind("<Return>", lambda e: self._ok())

        tk.Label(bf, text="Jarvis: Input verified against Stark protocols.",
                 font=("Courier", 8, "italic"),
                 fg=C["arc_blue"], bg=C["card"]).pack(pady=(0, 16))

        tk.Frame(bf, bg=C["border"], height=1).pack(fill="x", pady=(0, 14))

        btn_row = tk.Frame(bf, bg=C["card"])
        btn_row.pack()
        self._btn(btn_row, "✓  CONFIRM", C["iron_red"], "white",  self._ok).pack(side="left", padx=8)
        self._btn(btn_row, "✕  ABORT",   "#444444",    "white",   self._cancel).pack(side="left", padx=8)

    def _ok(self):
        val = self._var.get().strip()
        if val.isdigit() and 0 <= int(val) <= 10:
            self.result = int(val)
            self.destroy()
        else:
            # flash the border red
            self.configure(bg=self.COLORS["iron_red"])
            self.after(300, lambda: self.configure(bg=self.COLORS["border"]))

    @classmethod
    def ask(cls, parent):
        dlg = cls(parent)
        parent.wait_window(dlg)
        return dlg.result


# ─────────────────────────────────────────────────────────────────────────────
# CONFIRM DELETE DIALOG
# ─────────────────────────────────────────────────────────────────────────────
class ConfirmDeleteDialog(IronDialog):
    def __init__(self, parent, std_num):
        super().__init__(parent, title="CONFIRM DELETE")

        C = self.COLORS
        bf = self.body_frame

        tk.Label(bf, text="⚠", font=("Arial", 36),
                 fg=C["iron_red"], bg=C["card"]).pack(pady=(0, 8))

        tk.Label(bf, text="PERMANENTLY DELETE RECORD?",
                 font=("Courier", 12, "bold"),
                 fg=C["gold"], bg=C["card"]).pack()

        # ID badge
        id_frame = tk.Frame(bf, bg="#3a1010", padx=16, pady=6,
                            highlightbackground=C["iron_red"], highlightthickness=1)
        id_frame.pack(pady=12)
        tk.Label(id_frame, text=f"ID:  {std_num}",
                 font=("Courier", 14, "bold"),
                 fg=C["iron_red"], bg="#3a1010").pack()

        tk.Label(bf, text="Jarvis: This action cannot be undone.",
                 font=("Courier", 9, "italic"),
                 fg=C["arc_blue"], bg=C["card"]).pack(pady=(0, 18))

        tk.Frame(bf, bg=C["border"], height=1).pack(fill="x", pady=(0, 14))

        btn_row = tk.Frame(bf, bg=C["card"])
        btn_row.pack()
        self._btn(btn_row, "🗑  DELETE",  C["iron_red"], "white",   self._yes).pack(side="left", padx=8)
        self._btn(btn_row, "✕  CANCEL",  "#444444",    "white",    self._cancel).pack(side="left", padx=8)

    def _yes(self):
        self.result = True
        self.destroy()

    @classmethod
    def ask(cls, parent, std_num):
        dlg = cls(parent, std_num)
        parent.wait_window(dlg)
        return dlg.result


# ─────────────────────────────────────────────────────────────────────────────
# ACCESS DENIED DIALOG
# ─────────────────────────────────────────────────────────────────────────────
class AccessDeniedDialog(IronDialog):
    def __init__(self, parent):
        super().__init__(parent, title="ACCESS DENIED")

        C = self.COLORS
        bf = self.body_frame

        tk.Label(bf, text="🔒", font=("Arial", 34),
                 fg=C["iron_red"], bg=C["card"]).pack(pady=(0, 8))

        tk.Label(bf, text="UNAUTHORIZED ACCESS ATTEMPT",
                 font=("Courier", 12, "bold"),
                 fg=C["iron_red"], bg=C["card"]).pack()

        tk.Label(bf, text="Jarvis: Credentials not recognized.\nAttempt has been logged.",
                 font=("Courier", 10),
                 fg="#cccccc", bg=C["card"], justify="center").pack(pady=14)

        tk.Frame(bf, bg=C["border"], height=1).pack(fill="x", pady=(0, 14))

        self._btn(bf, "✓  ACKNOWLEDGED", C["iron_red"], "white",
                  self._ok, width=20).pack()

    def _ok(self):
        self.result = "ok"
        self.destroy()

    @classmethod
    def show(cls, parent):
        dlg = cls(parent)
        parent.wait_window(dlg)


# ─────────────────────────────────────────────────────────────────────────────
# WARNING DIALOG  (replaces messagebox.showwarning)
# ─────────────────────────────────────────────────────────────────────────────
class WarningDialog(IronDialog):
    def __init__(self, parent, message):
        super().__init__(parent, title="JARVIS WARNING")

        C = self.COLORS
        bf = self.body_frame

        tk.Label(bf, text="⚠", font=("Arial", 32),
                 fg=C["gold"], bg=C["card"]).pack(pady=(0, 8))

        tk.Label(bf, text=message, font=("Courier", 11),
                 fg="#cccccc", bg=C["card"], justify="center",
                 wraplength=300).pack(pady=(0, 18))

        tk.Frame(bf, bg=C["border"], height=1).pack(fill="x", pady=(0, 14))

        self._btn(bf, "✓  COPY THAT", C["gold"], "black",
                  self._ok, width=18).pack()

    def _ok(self):
        self.result = "ok"
        self.destroy()

    @classmethod
    def show(cls, parent, message):
        dlg = cls(parent, message)
        parent.wait_window(dlg)


# =============================================================================
# MAIN APP
# =============================================================================
class QuizApp:
    def __init__(self, root):
        self.root = root
        self.root.title("🔴 PYTHON QUIZ |  ONLINE 🔴")
        self.root.geometry("1100x800")
        self.root.minsize(900, 600)
        self.db = DatabaseManager()

        self.colors = {
            "bg":            "#1a0a0c",
            "card":          "#2d1215",
            "iron_red":      "#e63946",
            "gold":          "#f4c430",
            "arc_blue":      "#4d9eff",
            "text":          "#ffffff",
            "dark_gold":     "#c49b1f",
            "correct_flash": "#1b3b2b",
            "wrong_flash":   "#4a0e12",
            "progress_bg":   "#2a1a1c"
        }

        self.root.configure(bg=self.colors["bg"])
        self.timer_running = False
        self.streak = 0
        self.lifeline_used = False
        self.jarvis_messages = [
            "Jarvis: Suit systems engaged. You're ready, sir.",
            "Jarvis: I'd say 87% chance of a correct answer.",
            "Jarvis: Try not to blow the reactor.",
            "Jarvis: Tony would pick that option.",
            "Jarvis: Neural interface active. Focus."
        ]
        self.main_menu()

    def clear_screen(self):
        self.timer_running = False
        for w in self.root.winfo_children():
            w.destroy()

    def play_sound(self, freq, dur):
        threading.Thread(target=lambda: winsound.Beep(freq, dur), daemon=True).start()

    def jarvis_talk(self, msg=None):
        if msg is None:
            msg = random.choice(self.jarvis_messages)
        talk_label = tk.Label(self.root, text=f"🤖 {msg}",
                              font=("Courier", 10, "italic"),
                              fg=self.colors["arc_blue"], bg=self.colors["bg"])
        talk_label.place(relx=0.5, y=30, anchor="n")
        self.root.after(2800, talk_label.destroy)

    # ── MAIN MENU ─────────────────────────────────────────────────────────────
    def main_menu(self):
        self.clear_screen()
        tk.Label(self.root, text="⚡ PYTHON QUIZ ⚡", font=("Impact", 52),
                 fg=self.colors["gold"], bg=self.colors["bg"]).pack(pady=(80, 10))
        tk.Label(self.root, text="powered by JARVIS v.3  |  repulsor tech",
                 font=("Courier", 12), fg=self.colors["arc_blue"], bg=self.colors["bg"]).pack()

        menu_frame = tk.Frame(self.root, bg=self.colors["card"], padx=60, pady=50,
                              highlightbackground=self.colors["gold"], highlightthickness=3)
        menu_frame.place(relx=0.5, rely=0.55, anchor="center")

        btn_opt = {"font": ("Courier", 12, "bold"), "width": 24, "height": 2,
                   "relief": "flat", "cursor": "hand2", "bd": 0}
        tk.Button(menu_frame, text="🦾 START MISSION",  bg=self.colors["iron_red"], fg="white",
                  command=self.registration, **btn_opt).pack(pady=8)
        tk.Button(menu_frame, text="📡 STARK RECORDS",  bg=self.colors["gold"],     fg="black",
                  command=self.admin_login,  **btn_opt).pack(pady=8)
        tk.Button(menu_frame, text="🔴 SHUTDOWN SUIT",  bg="#555555",               fg="white",
                  command=self.root.quit,    **btn_opt).pack(pady=8)

        tk.Label(self.root, text="> JARVIS: All systems nominal. Ready for takeoff. <",
                 font=("Courier", 9), fg=self.colors["arc_blue"],
                 bg=self.colors["bg"]).pack(side="bottom", pady=20)
        self.jarvis_talk("Jarvis: Welcome back, sir. The suit is ready.")

    # ── ADMIN LOGIN ───────────────────────────────────────────────────────────
    def admin_login(self):
        self.clear_screen()
        login_card = tk.Frame(self.root, bg=self.colors["card"], padx=40, pady=40,
                              highlightbackground=self.colors["gold"], highlightthickness=2)
        login_card.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(login_card, text="🔐 STARK ACCESS", font=("Impact", 20),
                 fg=self.colors["gold"], bg=self.colors["card"]).pack(pady=(0, 20))

        tk.Label(login_card, text="Username:", fg="#ccc", bg=self.colors["card"],
                 font=("Courier", 11)).pack(anchor="w")
        self.user_ent = tk.Entry(login_card, font=("Courier", 13), bg=self.colors["bg"],
                                 fg="white", bd=0, highlightthickness=1)
        self.user_ent.pack(pady=(5, 15), ipady=8, fill="x")

        tk.Label(login_card, text="Passcode:", fg="#ccc", bg=self.colors["card"],
                 font=("Courier", 11)).pack(anchor="w")
        self.pass_ent = tk.Entry(login_card, font=("Courier", 13), bg=self.colors["bg"],
                                 fg="white", bd=0, highlightthickness=1, show="*")
        self.pass_ent.pack(pady=(5, 15), ipady=8, fill="x")

        btn_opt = {"font": ("Courier", 11, "bold"), "height": 2, "relief": "flat"}
        tk.Button(login_card, text="AUTHORIZE", bg=self.colors["iron_red"], fg="white",
                  command=self.verify_login, **btn_opt).pack(fill="x", pady=10)
        tk.Button(login_card, text="RETURN",    bg="#444444",               fg="white",
                  command=self.main_menu,   **btn_opt).pack(fill="x")

    def verify_login(self):
        if self.user_ent.get() == "Carl" and self.pass_ent.get() == "0620":
            self.jarvis_talk("Access granted, Mr. Stark. Admin panel online.")
            self.view_records()
        else:
            AccessDeniedDialog.show(self.root)

    # ── REGISTRATION ──────────────────────────────────────────────────────────
    def registration(self):
        self.clear_screen()

        reg_card = tk.Frame(self.root, bg=self.colors["card"], padx=40, pady=30,
                            highlightbackground=self.colors["iron_red"], highlightthickness=2)
        reg_card.place(relx=0.5, rely=0.5, anchor="center")

        # ── Title
        tk.Label(reg_card, text="🛡️  PILOT REGISTRATION  🛡️", font=("Impact", 18),
                 fg=self.colors["gold"], bg=self.colors["card"]).pack(pady=(0, 4))

        tk.Label(reg_card, text="Biometric ID required to initialize mission.",
                 font=("Courier", 9, "italic"), fg=self.colors["arc_blue"],
                 bg=self.colors["card"]).pack(pady=(0, 18))

        # ── Helper: build a validated field row ──────────────────────────────
        def make_field(label_text, hint_text):
            tk.Label(reg_card, text=label_text, fg="#cccccc", bg=self.colors["card"],
                     font=("Courier", 11, "bold")).pack(anchor="w")

            # Border wrapper — changes colour on error
            border = tk.Frame(reg_card, bg=self.colors["arc_blue"], padx=2, pady=2)
            border.pack(fill="x", pady=(3, 0))

            entry = tk.Entry(border, font=("Courier", 13), bg=self.colors["bg"],
                             fg="white", bd=0, highlightthickness=0,
                             insertbackground=self.colors["gold"])
            entry.pack(ipady=8, fill="x")

            # Hint / error label below field
            hint = tk.Label(reg_card, text=f"  ◂  {hint_text}",
                            font=("Courier", 9), fg="#666666",
                            bg=self.colors["card"])
            hint.pack(anchor="w", pady=(2, 12))

            return entry, border, hint

        self.name_ent, self._name_border, self._name_hint = make_field(
            "Full Name:",
            "Letters only · min 2 characters"
        )
        self.std_ent,  self._id_border,   self._id_hint   = make_field(
            "Student ID:",
            "Alphanumeric · min 4 characters"
        )

        # ── Live char-count feedback ─────────────────────────────────────────
        self._name_count = tk.Label(reg_card, text="", font=("Courier", 8),
                                    fg="#555555", bg=self.colors["card"])
        self._id_count   = tk.Label(reg_card, text="", font=("Courier", 8),
                                    fg="#555555", bg=self.colors["card"])

        def on_name_key(e=None):
            v = self.name_ent.get()
            n = len(v.strip())
            self._name_count.config(text=f"{n} chars")
            self._name_count.place(in_=self._name_border, relx=1.0, rely=0.5,
                                   anchor="e", x=-6)

        def on_id_key(e=None):
            v = self.std_ent.get()
            n = len(v.strip())
            self._id_count.config(text=f"{n} chars")
            self._id_count.place(in_=self._id_border, relx=1.0, rely=0.5,
                                 anchor="e", x=-6)

        self.name_ent.bind("<KeyRelease>", on_name_key)
        self.std_ent.bind("<KeyRelease>",  on_id_key)

        # ── Status bar (shown on failed validation) ──────────────────────────
        self._reg_status = tk.Label(reg_card, text="", font=("Courier", 10, "bold"),
                                    fg=self.colors["iron_red"], bg=self.colors["card"])
        self._reg_status.pack(pady=(0, 6))

        # ── Submit button ────────────────────────────────────────────────────
        self._init_btn = tk.Button(reg_card, text="▶  INITIALIZE QUIZ  ◀",
                                   bg=self.colors["arc_blue"], fg="black",
                                   font=("Courier", 12, "bold"), height=2, relief="flat",
                                   cursor="hand2", command=self.start_quiz)
        self._init_btn.pack(fill="x", pady=(8, 0))

        # Enter key submits
        self.root.bind("<Return>", lambda e: self.start_quiz())

    # ── Validation helpers ────────────────────────────────────────────────────
    def _field_ok(self, border, hint, hint_text, ok_text=""):
        """Reset field to valid state."""
        border.config(bg=self.colors["arc_blue"])
        hint.config(text=f"  ✔  {ok_text}" if ok_text else f"  ◂  {hint_text}",
                    fg="#2ecc71" if ok_text else "#666666")

    def _field_err(self, border, hint, err_text):
        """Mark field as invalid with red border + error message."""
        border.config(bg=self.colors["iron_red"])
        hint.config(text=f"  ✖  {err_text}", fg=self.colors["iron_red"])
        # Flash animation
        def flash(times, state):
            if times == 0:
                return
            border.config(bg=self.colors["iron_red"] if state else "#6b0f15")
            self.root.after(120, lambda: flash(times - 1, not state))
        flash(5, False)

    # ── QUIZ LOGIC ────────────────────────────────────────────────────────────
    def start_quiz(self):
        import re
        n = self.name_ent.get().strip()
        s = self.std_ent.get().strip()

        # ── Run all validations, collect errors ──────────────────────────────
        errors = []

        # Name validation
        if not n:
            self._field_err(self._name_border, self._name_hint, "Full name is required.")
            errors.append("name_empty")
        elif len(n) < 2:
            self._field_err(self._name_border, self._name_hint, "Name too short — min 2 characters.")
            errors.append("name_short")
        elif not re.match(r"^[A-Za-z\s\-\.\']+$", n):
            self._field_err(self._name_border, self._name_hint, "Letters only — no numbers or symbols.")
            errors.append("name_invalid")
        else:
            self._field_ok(self._name_border, self._name_hint, "Letters only · min 2 characters",
                           f"{n}  ✔")

        # Student ID validation
        if not s:
            self._field_err(self._id_border, self._id_hint, "Student ID is required.")
            errors.append("id_empty")
        elif len(s) < 4:
            self._field_err(self._id_border, self._id_hint, "ID too short — min 4 characters.")
            errors.append("id_short")
        elif not re.match(r"^[A-Za-z0-9\-]+$", s):
            self._field_err(self._id_border, self._id_hint, "Alphanumeric only (A-Z, 0-9, -).")
            errors.append("id_invalid")
        else:
            self._field_ok(self._id_border, self._id_hint, "Alphanumeric · min 4 characters",
                           f"{s}  ✔")

        if errors:
            self._reg_status.config(
                text=f"⚠  JARVIS: {len(errors)} field(s) failed biometric scan."
            )
            self.play_sound(350, 200)
            return

        # ── All clear ────────────────────────────────────────────────────────
        self._reg_status.config(text="✔  Identity confirmed. Launching...",
                                fg="#2ecc71")
        self.play_sound(1100, 150)
        self.root.unbind("<Return>")

        self.p_name, self.p_id = n, s
        self.root.after(700, self._launch_quiz)

    def _launch_quiz(self):
        self.score = 0
        self.current_q = 0
        self.streak = 0
        self.lifeline_used = False

        self.questions = [
            {"q": "1. Who developed Python?",               "c": ["Dennis Ritchie", "Guido van Rossum", "James Gosling"],     "a": "Guido van Rossum"},
            {"q": "2. Which keyword creates a function?",   "c": ["func", "define", "def"],                                   "a": "def"},
            {"q": "3. Correct file extension for Python?",  "c": [".py", ".pt", ".pyt"],                                      "a": ".py"},
            {"q": "4. Data type for True/False?",           "c": ["String", "Boolean", "Integer"],                            "a": "Boolean"},
            {"q": "5. How to insert COMMENTS in Python?",   "c": ["//", "/* */", "#"],                                        "a": "#"},
            {"q": "6. Method to add element to end of list?","c": ["add()", "append()", "insert()"],                          "a": "append()"},
            {"q": "7. Output of print(2 ** 3)?",            "c": ["6", "8", "9"],                                             "a": "8"},
            {"q": "8. Which defines a TUPLE?",              "c": ["[]", "()", "{}"],                                          "a": "()"},
            {"q": "9. How to start a 'for' loop?",         "c": ["for x in y:", "for x > y:", "for each x in y"],            "a": "for x in y:"},
            {"q": "10. What does len() do?",                "c": ["Returns length", "Returns characters", "Sum of elements"], "a": "Returns length"},
        ]
        self.user_choice = tk.StringVar()
        self.jarvis_talk("Jarvis: Flight systems calibrated. Good luck, pilot.")
        self.display_question()

    def display_question(self):
        self.clear_screen()
        self.root.configure(bg=self.colors["bg"])
        q_data = self.questions[self.current_q]

        self.time_left = 60
        timer_frame = tk.Frame(self.root, bg=self.colors["bg"])
        timer_frame.pack(pady=(15, 0))
        self.timer_lbl = tk.Label(timer_frame, text="🔵 ARC CORE 🔵",
                                  font=("Courier", 16, "bold"),
                                  fg=self.colors["arc_blue"], bg=self.colors["bg"])
        self.timer_lbl.pack(side="left", padx=5)
        self.time_display = tk.Label(timer_frame, text="01:00",
                                     font=("Courier", 34, "bold"),
                                     fg=self.colors["gold"], bg=self.colors["bg"])
        self.time_display.pack(side="left")

        self.progress = ttk.Progressbar(self.root, orient="horizontal",
                                        length=500, mode="determinate",
                                        style="Iron.Horizontal.TProgressbar")
        self.progress.pack(pady=(5, 20))
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Iron.Horizontal.TProgressbar",
                        background=self.colors["arc_blue"],
                        troughcolor=self.colors["progress_bg"],
                        bordercolor=self.colors["gold"],
                        lightcolor=self.colors["arc_blue"],
                        darkcolor=self.colors["gold"])
        self.progress["maximum"] = 60
        self.progress["value"]   = 60

        q_card = tk.Frame(self.root, bg=self.colors["card"], padx=40, pady=30,
                          highlightbackground=self.colors["gold"], highlightthickness=2)
        q_card.pack(pady=10, padx=40, fill="both", expand=True)

        tk.Label(q_card, text=f"📟 Q{self.current_q+1}/10  {q_data['q']}",
                 font=("Courier", 16, "bold"), fg="white", bg=self.colors["card"],
                 wraplength=800).pack(pady=(10, 20))

        self.streak_lbl = tk.Label(q_card,
                                   text=f"🔥 REPULSOR COMBO: {self.streak} 🔥",
                                   font=("Courier", 12, "bold"),
                                   fg=self.colors["gold"], bg=self.colors["card"])
        self.streak_lbl.pack(anchor="ne", padx=10, pady=5)

        self.choice_frame = tk.Frame(q_card, bg=self.colors["card"])
        self.choice_frame.pack(pady=20, padx=50, fill="both", expand=True)

        choices = q_data["c"].copy()
        self.full_choices             = choices
        self.current_display_choices  = choices.copy()
        self.current_correct          = q_data["a"]
        self.build_radio_buttons()

        self.lifeline_btn = tk.Button(self.root, text="🛡️ 50/50 LIFELINE",
                                      bg=self.colors["gold"], fg="black",
                                      font=("Courier", 10, "bold"), relief="flat",
                                      command=self.apply_lifeline)
        self.lifeline_btn.pack(pady=(5, 10))
        if self.lifeline_used:
            self.lifeline_btn.config(state="disabled", text="⚡ LIFELINE DEPLETED")

        self.sub_btn = tk.Button(self.root, text="✓ DEPLOY ANSWER ✓",
                                 bg=self.colors["iron_red"], fg="white",
                                 font=("Courier", 12, "bold"), width=30, height=2,
                                 relief="flat", command=self.check_answer)
        self.sub_btn.pack(side="bottom", pady=40)

        self.timer_running = True
        self.run_timer()

    def build_radio_buttons(self):
        for widget in self.choice_frame.winfo_children():
            widget.destroy()
        self.user_choice.set("")
        for choice in self.current_display_choices:
            rb = tk.Radiobutton(self.choice_frame, text=choice,
                                variable=self.user_choice, value=choice,
                                font=("Courier", 13), bg=self.colors["card"],
                                fg="#dddddd", selectcolor="#aa0000",
                                activebackground=self.colors["card"])
            rb.pack(anchor="w", pady=8)

    def apply_lifeline(self):
        if self.lifeline_used:
            self.jarvis_talk("Jarvis: Lifeline already expended.")
            return
        correct      = self.current_correct
        wrong_options = [o for o in self.full_choices if o != correct]
        if wrong_options:
            new_choices = [correct, random.choice(wrong_options)]
            self.current_display_choices = new_choices
            self.build_radio_buttons()
            self.lifeline_used = True
            self.lifeline_btn.config(state="disabled", text="🛡️ 50/50 USED")
            self.play_sound(1200, 150)
            self.jarvis_talk("Jarvis: Narrowed to two options. Choose wisely.")

    def run_timer(self):
        if self.time_left > 0 and self.timer_running:
            self.time_left -= 1
            mins, secs = divmod(self.time_left, 60)
            self.time_display.config(text=f"{mins:02d}:{secs:02d}")
            self.progress["value"] = self.time_left
            if self.time_left <= 10:
                self.time_display.config(fg=self.colors["iron_red"])
                if self.time_left <= 3:
                    self.play_sound(880, 100)
            else:
                self.time_display.config(fg=self.colors["gold"])
            self.root.after(1000, self.run_timer)
        elif self.time_left == 0 and self.timer_running:
            self.check_answer(timeout=True)

    def update_streak_display(self):
        self.streak_lbl.config(text=f"🔥 REPULSOR COMBO: {self.streak} 🔥")
        if self.streak >= 3:
            self.streak_lbl.config(fg=self.colors["arc_blue"])

    def check_answer(self, timeout=False):
        self.timer_running = False
        correct_ans = self.questions[self.current_q]["a"]
        selected    = self.user_choice.get()

        if timeout:
            self.play_sound(300, 600)
            self.root.configure(bg=self.colors["wrong_flash"])
            self.streak  = 0
            feedback = "⏰ ARC CORE DEPLETED!"
        elif selected == correct_ans:
            self.score  += 1
            self.streak += 1
            self.play_sound(1100, 200)
            self.root.configure(bg=self.colors["correct_flash"])
            feedback = "✅ REPULSOR HIT! +1"
            if self.streak >= 3:
                self.jarvis_talk(f"Jarvis: {self.streak} consecutive hits. Impressive targeting.")
        else:
            self.play_sound(350, 550)
            self.root.configure(bg=self.colors["wrong_flash"])
            self.streak  = 0
            feedback = f"❌ MISS! Correct code: {correct_ans}"

        fb = tk.Label(self.root, text=feedback, font=("Courier", 14, "bold"),
                      fg=self.colors["gold"], bg=self.colors["bg"])
        fb.place(relx=0.5, rely=0.3, anchor="center")
        self.root.after(1000, fb.destroy)

        self.update_streak_display()
        self.root.after(800, self.next_action)

    def next_action(self):
        self.current_q    += 1
        self.user_choice.set("")
        if self.current_q < 10:
            self.display_question()
        else:
            status = "PASSED" if self.score >= 6 else "FAILED"
            self.db.save_score(self.p_id, self.p_name, self.score, status)
            # ── THEMED mission complete dialog ──
            MissionCompleteDialog.show(self.root, self.score, status, self.p_name)
            self.jarvis_talk(f"Jarvis: Final score {self.score}/10. Suit powering down.")
            self.main_menu()

    # ── VIEW RECORDS ──────────────────────────────────────────────────────────
    def view_records(self):
        self.clear_screen()

        tk.Label(self.root, text="📡 STARK DATABASE", font=("Courier", 24, "bold"),
                 fg=self.colors["gold"], bg=self.colors["bg"]).pack(pady=(20, 10))

        search_frame = tk.Frame(self.root, bg=self.colors["bg"])
        search_frame.pack(fill="x", padx=60, pady=(0, 10))
        tk.Label(search_frame, text="🔍 SEARCH (NAME/ID):", fg="#cccccc",
                 bg=self.colors["bg"], font=("Courier", 11)).pack(side="left")
        self.search_ent = tk.Entry(search_frame, font=("Courier", 12),
                                   bg=self.colors["card"], fg="white",
                                   bd=0, highlightthickness=1)
        self.search_ent.pack(side="left", padx=15, ipady=6, expand=True, fill="x")
        tk.Button(search_frame, text="⚡ SCAN", bg=self.colors["arc_blue"], fg="black",
                  relief="flat", font=("Courier", 10, "bold"), padx=20,
                  command=self.refresh_table).pack(side="left")

        # Buttons — packed BEFORE table so they're always visible
        btn_frame = tk.Frame(self.root, bg=self.colors["bg"])
        btn_frame.pack(pady=(0, 15))

        btn_s = {"font": ("Courier", 10, "bold"), "width": 16, "height": 2, "relief": "flat"}
        tk.Button(btn_frame, text="✏️ EDIT SCORE",  bg="#f39c12",               fg="black",
                  command=self.edit_record,    **btn_s).pack(side="left", padx=10)
        tk.Button(btn_frame, text="🗑️ DELETE",       bg=self.colors["iron_red"], fg="white",
                  command=self.confirm_delete, **btn_s).pack(side="left", padx=10)
        tk.Button(btn_frame, text="🔴 LOGOUT",       bg=self.colors["gold"],     fg="black",
                  command=self.main_menu,      **btn_s).pack(side="left", padx=10)

        # Table
        table_container = tk.Frame(self.root, bg=self.colors["bg"])
        table_container.pack(fill="both", expand=True, padx=50, pady=(0, 10))

        scrollbar = ttk.Scrollbar(table_container)
        scrollbar.pack(side="right", fill="y")

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background=self.colors["card"], foreground="white",
                        fieldbackground=self.colors["card"], rowheight=38,
                        font=("Courier", 10))
        style.map("Treeview", background=[('selected', self.colors["arc_blue"])])

        self.tree = ttk.Treeview(table_container,
                                 columns=("ID", "NAME", "SCORE", "STATUS"),
                                 show="headings", yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.tree.yview)

        for col in ("ID", "NAME", "SCORE", "STATUS"):
            self.tree.heading(col, text=col)
            self.tree.column(col, anchor="center", width=180)
        self.tree.pack(side="left", fill="both", expand=True)

        self.refresh_table()

    def refresh_table(self):
        query = self.search_ent.get().strip() if hasattr(self, 'search_ent') else ""
        for i in self.tree.get_children():
            self.tree.delete(i)
        records = self.db.fetch_records(query)
        if not records:
            self.tree.insert("", tk.END, values=("---", "NO RESULTS FOUND", "---", "---"))
        else:
            for row in records:
                self.tree.insert("", tk.END, values=row)

    def edit_record(self):
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel)['values']
        if vals[1] == "NO RESULTS FOUND":
            return
        std_num = vals[0]
        # ── THEMED edit dialog ──
        new_val = EditScoreDialog.ask(self.root)
        if new_val is not None:
            self.db.update_record(std_num, new_val)
            self.refresh_table()
            self.jarvis_talk("Jarvis: Record updated in database.")

    def confirm_delete(self):
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel)['values']
        if vals[1] == "NO RESULTS FOUND":
            return
        std_num = vals[0]
        # ── THEMED confirm dialog ──
        if ConfirmDeleteDialog.ask(self.root, std_num):
            self.db.delete_record(std_num)
            self.refresh_table()
            self.play_sound(500, 300)
            self.jarvis_talk("Jarvis: Record deleted. Data wiped.")


# =============================================================================
if __name__ == "__main__":
    root = tk.Tk()
    app = QuizApp(root)
    root.mainloop()