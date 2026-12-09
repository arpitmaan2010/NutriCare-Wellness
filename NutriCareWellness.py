import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import sqlite3
import turtle
import math
import datetime
import random
import hashlib
import secrets
import os
import sys


# ============================================================
# NUTRICARE
# Malnutrition Assessment, Nutrition Screening & Management
# Himalaya Public Sr. Sec. School
# Single-file standard-library application
# ============================================================

APP_NAME = "NUTRICARE"
SCHOOL_NAME = "HIMALAYA PUBLIC SR. SEC. SCHOOL"
TAGLINE = "Measure. Understand. Improve."
APP_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(APP_DIRECTORY, "nutricare.db")

ADMIN_USERNAME = "administrative"
ADMIN_PASSWORD = "hps@202627"

BG = "#F4F8F6"
CARD = "#FFFFFF"
TEAL = "#087F73"
DARK_TEAL = "#075E57"
GREEN = "#2E9E6F"
LIGHT_GREEN = "#DFF3E8"
ORANGE = "#E58A32"
RED = "#D9534F"
YELLOW = "#D9A928"
TEXT = "#20302D"
MUTED = "#667773"
WHITE = "#FFFFFF"
BORDER = "#D8E5E0"

FONT = "Segoe UI"
TITLE_FONT = (FONT, 24, "bold")
SUBTITLE_FONT = (FONT, 12)
NORMAL_FONT = (FONT, 10)
SMALL_FONT = (FONT, 9)
BOLD_FONT = (FONT, 10, "bold")


# ============================================================
# UTILITY FUNCTIONS
# ============================================================

def legacy_hash_password(password):
    """Compatibility helper for databases created by older NutriCare versions."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def hash_password(password):
    """
    Create a persistent salted password hash.
    The password itself is never stored as plain text.
    """
    salt = secrets.token_hex(16)
    iterations = 200_000
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations
    ).hex()
    return f"pbkdf2_sha256${iterations}${salt}${digest}"


def verify_password(password, stored_hash):
    """
    Verify both the new persistent PBKDF2 format and the SHA-256 format
    used by older NutriCare database files.
    """
    if not password or not stored_hash:
        return False

    try:
        if stored_hash.startswith("pbkdf2_sha256$"):
            _, iterations, salt, expected = stored_hash.split("$", 3)
            actual = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                salt.encode("utf-8"),
                int(iterations)
            ).hex()
            return secrets.compare_digest(actual, expected)

        # Backward compatibility with older NutriCare records.
        return secrets.compare_digest(
            legacy_hash_password(password),
            stored_hash
        )
    except Exception:
        return False


def today_string():
    return datetime.date.today().isoformat()


def safe_float(value):
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def safe_int(value):
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


def calculate_bmi(height_cm, weight_kg):
    height = safe_float(height_cm)
    weight = safe_float(weight_kg)

    if height is None or weight is None or height <= 0 or weight <= 0:
        return None

    height_m = height / 100.0
    if height_m <= 0:
        return None

    return weight / (height_m ** 2)


def bmi_screening_label(bmi):
    """
    BMI is used here only as an educational screening indicator.
    For children/adolescents, clinical BMI interpretation requires
    age- and sex-specific growth charts/percentiles.
    """
    if bmi is None:
        return "Not Available"

    if bmi < 16:
        return "Lower Screening Range"
    if bmi < 18.5:
        return "Below Typical Adult Reference"
    if bmi < 25:
        return "Typical Adult Reference"
    if bmi < 30:
        return "Above Typical Adult Reference"
    return "Higher Screening Range"


def risk_from_assessment(data):
    """
    Transparent educational screening rule.
    This is NOT a medical diagnostic algorithm.
    """
    score = 0

    meal = data.get("meal_frequency", "")
    fruit = data.get("fruit_veg", "")
    water = data.get("water_intake", "")
    breakfast = data.get("breakfast", "")
    junk = data.get("junk_food", "")
    activity = data.get("activity", "")
    symptoms = data.get("screening_questions", "")

    if meal in ("0–1 meals/day", "1–2 meals/day"):
        score += 2
    elif meal == "2–3 meals/day":
        score += 1

    if fruit in ("Rarely", "1–2 servings/week"):
        score += 2
    elif fruit == "3–4 servings/week":
        score += 1

    if water in ("Less than 3 glasses", "3–5 glasses"):
        score += 2
    elif water == "6–7 glasses":
        score += 1

    if breakfast == "Rarely":
        score += 2
    elif breakfast == "Sometimes":
        score += 1

    if junk == "Daily":
        score += 2
    elif junk == "4–6 times/week":
        score += 1

    if activity == "Rarely":
        score += 2
    elif activity == "1–2 days/week":
        score += 1

    if symptoms == "Yes":
        score += 2

    if score <= 2:
        return "LOW RISK"
    if score <= 5:
        return "MODERATE RISK"
    if score <= 8:
        return "ELEVATED RISK"
    return "HIGH RISK"


def risk_symbol(risk):
    return {
        "LOW RISK": "🟢",
        "MODERATE RISK": "🟡",
        "ELEVATED RISK": "🟠",
        "HIGH RISK": "🔴"
    }.get(risk, "⚪")


def risk_color(risk):
    return {
        "LOW RISK": GREEN,
        "MODERATE RISK": YELLOW,
        "ELEVATED RISK": ORANGE,
        "HIGH RISK": RED
    }.get(risk, MUTED)


# ============================================================
# DATABASE MANAGER
# ============================================================

class DatabaseManager:
    def __init__(self, path):
        self.path = path
        self.initialize()

    def connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def initialize(self):
        conn = self.connect()
        try:
            cur = conn.cursor()

            cur.execute("""
                CREATE TABLE IF NOT EXISTS students (
                    student_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    dob TEXT NOT NULL,
                    gender TEXT NOT NULL,
                    class_name TEXT NOT NULL,
                    section TEXT NOT NULL,
                    roll_number TEXT NOT NULL,
                    parent_name TEXT NOT NULL,
                    parent_contact TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    registration_date TEXT NOT NULL
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS assessments (
                    assessment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT NOT NULL,
                    assessment_date TEXT NOT NULL,
                    height REAL NOT NULL,
                    weight REAL NOT NULL,
                    bmi REAL NOT NULL,
                    nutrition_category TEXT NOT NULL,
                    risk_level TEXT NOT NULL,
                    meal_frequency TEXT,
                    fruit_veg TEXT,
                    water_intake TEXT,
                    breakfast TEXT,
                    junk_food TEXT,
                    activity TEXT,
                    screening_questions TEXT,
                    notes TEXT,
                    FOREIGN KEY(student_id) REFERENCES students(student_id)
                    ON DELETE CASCADE
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS quiz_results (
                    quiz_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    total_questions INTEGER NOT NULL,
                    percentage REAL NOT NULL,
                    category TEXT NOT NULL,
                    quiz_date TEXT NOT NULL,
                    FOREIGN KEY(student_id) REFERENCES students(student_id)
                    ON DELETE CASCADE
                )
            """)

            cur.execute("""
                CREATE TABLE IF NOT EXISTS admins (
                    username TEXT PRIMARY KEY,
                    password_hash TEXT NOT NULL
                )
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_assessments_student
                ON assessments(student_id)
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_quiz_student
                ON quiz_results(student_id)
            """)

            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_students_name
                ON students(name)
            """)

            existing = cur.execute(
                "SELECT username FROM admins WHERE username = ?",
                (ADMIN_USERNAME,)
            ).fetchone()

            if existing is None:
                cur.execute(
                    "INSERT INTO admins(username, password_hash) VALUES(?, ?)",
                    (ADMIN_USERNAME, hash_password(ADMIN_PASSWORD))
                )

            conn.commit()
        finally:
            conn.close()

    def next_student_id(self):
        year = datetime.date.today().year
        prefix = f"HPS-{year}-"

        conn = self.connect()
        try:
            row = conn.execute("""
                SELECT student_id
                FROM students
                WHERE student_id LIKE ?
                ORDER BY student_id DESC
                LIMIT 1
            """, (prefix + "%",)).fetchone()

            if row is None:
                number = 1
            else:
                try:
                    number = int(row["student_id"].split("-")[-1]) + 1
                except (ValueError, IndexError):
                    number = 1

            while True:
                student_id = f"{prefix}{number:04d}"
                exists = conn.execute(
                    "SELECT 1 FROM students WHERE student_id = ?",
                    (student_id,)
                ).fetchone()
                if exists is None:
                    return student_id
                number += 1
        finally:
            conn.close()

    def create_student(self, data):
        student_id = self.next_student_id()

        conn = self.connect()
        try:
            conn.execute("""
                INSERT INTO students (
                    student_id, name, dob, gender, class_name, section,
                    roll_number, parent_name, parent_contact,
                    password_hash, registration_date
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                student_id,
                data["name"],
                data["dob"],
                data["gender"],
                data["class_name"],
                data["section"],
                data["roll_number"],
                data["parent_name"],
                data["parent_contact"],
                hash_password(data["password"]),
                today_string()
            ))
            conn.commit()
            return student_id
        finally:
            conn.close()

    def authenticate_student(self, student_id, password):
        """
        Passwords are retained permanently in the SQLite database as hashes.
        On successful login, old SHA-256 records are automatically upgraded
        to the stronger persistent PBKDF2 format.
        """
        student_id = student_id.strip().upper()

        conn = self.connect()
        try:
            student = conn.execute(
                "SELECT * FROM students WHERE student_id = ?",
                (student_id,)
            ).fetchone()

            if student is None:
                return None

            if not verify_password(password, student["password_hash"]):
                return None

            # Upgrade older database records without changing the user's password.
            if not student["password_hash"].startswith("pbkdf2_sha256$"):
                conn.execute(
                    "UPDATE students SET password_hash = ? WHERE student_id = ?",
                    (hash_password(password), student_id)
                )
                conn.commit()
                student = conn.execute(
                    "SELECT * FROM students WHERE student_id = ?",
                    (student_id,)
                ).fetchone()

            return student
        finally:
            conn.close()

    def authenticate_admin(self, username, password):
        username = username.strip()

        conn = self.connect()
        try:
            admin = conn.execute(
                "SELECT * FROM admins WHERE username = ?",
                (username,)
            ).fetchone()

            if admin is None:
                return None

            if not verify_password(password, admin["password_hash"]):
                return None

            # Upgrade old administrator hashes after a successful login.
            if not admin["password_hash"].startswith("pbkdf2_sha256$"):
                conn.execute(
                    "UPDATE admins SET password_hash = ? WHERE username = ?",
                    (hash_password(password), username)
                )
                conn.commit()
                admin = conn.execute(
                    "SELECT * FROM admins WHERE username = ?",
                    (username,)
                ).fetchone()

            return admin
        finally:
            conn.close()

    def change_student_password(self, student_id, old_password, new_password):
        """Change a student's password while retaining it permanently."""
        conn = self.connect()
        try:
            student = conn.execute(
                "SELECT password_hash FROM students WHERE student_id = ?",
                (student_id,)
            ).fetchone()

            if student is None:
                return False, "Student account was not found."

            if not verify_password(old_password, student["password_hash"]):
                return False, "Current password is incorrect."

            conn.execute(
                "UPDATE students SET password_hash = ? WHERE student_id = ?",
                (hash_password(new_password), student_id)
            )
            conn.commit()
            return True, "Password updated successfully."
        finally:
            conn.close()

    def get_student(self, student_id):
        conn = self.connect()
        try:
            return conn.execute(
                "SELECT * FROM students WHERE student_id = ?",
                (student_id,)
            ).fetchone()
        finally:
            conn.close()

    def add_assessment(self, student_id, data):
        conn = self.connect()
        try:
            conn.execute("""
                INSERT INTO assessments (
                    student_id, assessment_date, height, weight, bmi,
                    nutrition_category, risk_level, meal_frequency,
                    fruit_veg, water_intake, breakfast, junk_food,
                    activity, screening_questions, notes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                student_id,
                today_string(),
                data["height"],
                data["weight"],
                data["bmi"],
                data["nutrition_category"],
                data["risk_level"],
                data["meal_frequency"],
                data["fruit_veg"],
                data["water_intake"],
                data["breakfast"],
                data["junk_food"],
                data["activity"],
                data["screening_questions"],
                data["notes"]
            ))
            conn.commit()
        finally:
            conn.close()

    def latest_assessment(self, student_id):
        conn = self.connect()
        try:
            return conn.execute("""
                SELECT * FROM assessments
                WHERE student_id = ?
                ORDER BY assessment_id DESC
                LIMIT 1
            """, (student_id,)).fetchone()
        finally:
            conn.close()

    def assessment_history(self, student_id):
        conn = self.connect()
        try:
            return conn.execute("""
                SELECT * FROM assessments
                WHERE student_id = ?
                ORDER BY assessment_id ASC
            """, (student_id,)).fetchall()
        finally:
            conn.close()

    def add_quiz_result(self, student_id, score, total, percentage, category):
        conn = self.connect()
        try:
            conn.execute("""
                INSERT INTO quiz_results (
                    student_id, score, total_questions,
                    percentage, category, quiz_date
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                student_id,
                score,
                total,
                percentage,
                category,
                today_string()
            ))
            conn.commit()
        finally:
            conn.close()

    def latest_quiz(self, student_id):
        conn = self.connect()
        try:
            return conn.execute("""
                SELECT * FROM quiz_results
                WHERE student_id = ?
                ORDER BY quiz_id DESC
                LIMIT 1
            """, (student_id,)).fetchone()
        finally:
            conn.close()

    def quiz_history(self, student_id):
        conn = self.connect()
        try:
            return conn.execute("""
                SELECT * FROM quiz_results
                WHERE student_id = ?
                ORDER BY quiz_id ASC
            """, (student_id,)).fetchall()
        finally:
            conn.close()

    def all_students(self, search=""):
        conn = self.connect()
        try:
            if search.strip():
                value = "%" + search.strip() + "%"
                return conn.execute("""
                    SELECT * FROM students
                    WHERE student_id LIKE ?
                       OR name LIKE ?
                       OR class_name LIKE ?
                       OR section LIKE ?
                    ORDER BY name
                """, (value, value, value, value)).fetchall()

            return conn.execute("""
                SELECT * FROM students ORDER BY name
            """).fetchall()
        finally:
            conn.close()

    def student_count(self):
        conn = self.connect()
        try:
            return conn.execute(
                "SELECT COUNT(*) AS c FROM students"
            ).fetchone()["c"]
        finally:
            conn.close()

    def assessment_count(self):
        conn = self.connect()
        try:
            return conn.execute(
                "SELECT COUNT(*) AS c FROM assessments"
            ).fetchone()["c"]
        finally:
            conn.close()

    def average_bmi(self):
        conn = self.connect()
        try:
            row = conn.execute(
                "SELECT AVG(bmi) AS avg FROM assessments"
            ).fetchone()
            return row["avg"] or 0
        finally:
            conn.close()

    def average_quiz(self):
        conn = self.connect()
        try:
            row = conn.execute(
                "SELECT AVG(percentage) AS avg FROM quiz_results"
            ).fetchone()
            return row["avg"] or 0
        finally:
            conn.close()

    def risk_counts(self):
        conn = self.connect()
        try:
            rows = conn.execute("""
                SELECT risk_level, COUNT(*) AS c
                FROM assessments
                GROUP BY risk_level
            """).fetchall()

            result = {
                "LOW RISK": 0,
                "MODERATE RISK": 0,
                "ELEVATED RISK": 0,
                "HIGH RISK": 0
            }

            for row in rows:
                result[row["risk_level"]] = row["c"]

            return result
        finally:
            conn.close()

    def nutrition_counts(self):
        conn = self.connect()
        try:
            rows = conn.execute("""
                SELECT nutrition_category, COUNT(*) AS c
                FROM assessments
                GROUP BY nutrition_category
            """).fetchall()
            return {row["nutrition_category"]: row["c"] for row in rows}
        finally:
            conn.close()

    def all_assessments(self):
        conn = self.connect()
        try:
            return conn.execute("""
                SELECT a.*, s.name
                FROM assessments a
                JOIN students s ON s.student_id = a.student_id
                ORDER BY a.assessment_id DESC
            """).fetchall()
        finally:
            conn.close()

    def delete_student(self, student_id):
        conn = self.connect()
        try:
            conn.execute(
                "DELETE FROM students WHERE student_id = ?",
                (student_id,)
            )
            conn.commit()
        finally:
            conn.close()

    def load_demo_data(self):
        demo_students = [
            {
                "name": "Aarav Sharma",
                "dob": "2011-04-15",
                "gender": "Male",
                "class_name": "11",
                "section": "A",
                "roll_number": "12",
                "parent_name": "Rajesh Sharma",
                "parent_contact": "9000000012",
                "password": "Demo@123"
            },
            {
                "name": "Ananya Verma",
                "dob": "2011-08-22",
                "gender": "Female",
                "class_name": "11",
                "section": "B",
                "roll_number": "7",
                "parent_name": "Sunita Verma",
                "parent_contact": "9000000023",
                "password": "Demo@123"
            },
            {
                "name": "Kabir Singh",
                "dob": "2010-12-03",
                "gender": "Male",
                "class_name": "12",
                "section": "A",
                "roll_number": "19",
                "parent_name": "Amit Singh",
                "parent_contact": "9000000034",
                "password": "Demo@123"
            }
        ]

        created = 0

        for student in demo_students:
            existing = self.connect()
            try:
                found = existing.execute(
                    "SELECT student_id FROM students WHERE name = ?",
                    (student["name"],)
                ).fetchone()
            finally:
                existing.close()

            if found:
                continue

            sid = self.create_student(student)
            created += 1

            examples = [
                {
                    "height": 155,
                    "weight": 47,
                    "meal_frequency": "2–3 meals/day",
                    "fruit_veg": "3–4 servings/week",
                    "water_intake": "6–7 glasses",
                    "breakfast": "Usually",
                    "junk_food": "1–3 times/week",
                    "activity": "3–5 days/week",
                    "screening_questions": "No",
                    "notes": "Demo assessment"
                },
                {
                    "height": 160,
                    "weight": 44,
                    "meal_frequency": "1–2 meals/day",
                    "fruit_veg": "Rarely",
                    "water_intake": "3–5 glasses",
                    "breakfast": "Sometimes",
                    "junk_food": "4–6 times/week",
                    "activity": "1–2 days/week",
                    "screening_questions": "No",
                    "notes": "Demo assessment"
                }
            ]

            for assessment in examples[:2 if created == 1 else 1]:
                bmi = calculate_bmi(
                    assessment["height"],
                    assessment["weight"]
                )

                assessment["bmi"] = bmi
                assessment["nutrition_category"] = (
                    "Needs Attention" if bmi and bmi < 18.5
                    else "Generally Balanced"
                )
                assessment["risk_level"] = risk_from_assessment(assessment)
                self.add_assessment(sid, assessment)

            self.add_quiz_result(
                sid,
                random.randint(6, 10),
                10,
                random.randint(60, 100),
                "Good Nutrition Awareness"
            )

        return created


# ============================================================
# MAIN APPLICATION
# ============================================================

class NutriCareApp:
    def __init__(self, root):
        self.root = root
        self.db = DatabaseManager(DB_FILE)

        self.current_role = None
        self.current_student_id = None
        self.current_student = None

        self.root.title(APP_NAME)
        self.root.geometry("1366x768")
        self.root.minsize(1000, 650)
        self.root.configure(bg=BG)

        self.setup_styles()
        self.show_splash()

    # --------------------------------------------------------
    # STYLES
    # --------------------------------------------------------

    def setup_styles(self):
        style = ttk.Style()

        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "TCombobox",
            padding=7,
            font=NORMAL_FONT
        )

        style.configure(
            "Treeview",
            rowheight=32,
            font=NORMAL_FONT,
            background=WHITE,
            fieldbackground=WHITE,
            foreground=TEXT
        )

        style.configure(
            "Treeview.Heading",
            font=BOLD_FONT,
            padding=8
        )

        style.configure(
            "TProgressbar",
            thickness=10
        )

    # --------------------------------------------------------
    # BASIC HELPERS
    # --------------------------------------------------------

    def clear_root(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def make_button(
        self,
        parent,
        text,
        command,
        bg=TEAL,
        fg=WHITE,
        width=None,
        font=BOLD_FONT
    ):
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=DARK_TEAL,
            activeforeground=WHITE,
            relief="flat",
            bd=0,
            cursor="hand2",
            font=font,
            padx=16,
            pady=9
        )

        if width:
            btn.config(width=width)

        def on_enter(_):
            btn.config(bg=DARK_TEAL)

        def on_leave(_):
            btn.config(bg=bg)

        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)

        return btn

    def card(self, parent, title=None):
        frame = tk.Frame(
            parent,
            bg=CARD,
            highlightbackground=BORDER,
            highlightthickness=1,
            bd=0
        )

        if title:
            tk.Label(
                frame,
                text=title,
                bg=CARD,
                fg=TEXT,
                font=(FONT, 12, "bold")
            ).pack(
                anchor="w",
                padx=18,
                pady=(16, 8)
            )

        return frame

    def section_title(self, parent, title, subtitle=""):
        box = tk.Frame(parent, bg=BG)
        box.pack(fill="x", padx=25, pady=(20, 12))

        tk.Label(
            box,
            text=title,
            bg=BG,
            fg=TEXT,
            font=(FONT, 21, "bold")
        ).pack(anchor="w")

        if subtitle:
            tk.Label(
                box,
                text=subtitle,
                bg=BG,
                fg=MUTED,
                font=NORMAL_FONT
            ).pack(anchor="w", pady=(4, 0))

        return box

    def create_entry(self, parent, row, label, variable, show=None):
        # IMPORTANT:
        # Some cards use pack() for their title/content. Tkinter does not
        # allow grid() and pack() to manage direct children of the same
        # parent. The original version put these widgets directly inside
        # a titled card, causing:
        # TclError: cannot use geometry manager grid inside ... which
        # already has slaves managed by pack
        #
        # Fix: put the grid-managed widgets inside their own inner frame.
        row_frame = tk.Frame(parent, bg=CARD)
        row_frame.pack(fill="x", padx=0, pady=0)

        row_frame.columnconfigure(1, weight=1)

        tk.Label(
            row_frame,
            text=label,
            bg=CARD,
            fg=TEXT,
            font=BOLD_FONT
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=18,
            pady=(8, 3)
        )

        entry = tk.Entry(
            row_frame,
            textvariable=variable,
            show=show if show else "",
            font=NORMAL_FONT,
            bg="#FAFCFB",
            fg=TEXT,
            relief="solid",
            bd=1
        )
        entry.grid(
            row=0,
            column=1,
            sticky="ew",
            padx=(5, 18),
            pady=(8, 3),
            ipady=7
        )

        return entry

    # --------------------------------------------------------
    # SPLASH
    # --------------------------------------------------------

    def show_splash(self):
        self.clear_root()

        container = tk.Frame(self.root, bg=BG)
        container.pack(fill="both", expand=True)

        center = tk.Frame(container, bg=BG)
        center.place(relx=0.5, rely=0.5, anchor="center")

        canvas = tk.Canvas(
            center,
            width=150,
            height=120,
            bg=BG,
            highlightthickness=0
        )
        canvas.pack()

        canvas.create_oval(
            25, 15, 125, 115,
            fill=LIGHT_GREEN,
            outline=""
        )

        canvas.create_arc(
            40, 25, 110, 95,
            start=200,
            extent=140,
            outline=TEAL,
            width=6
        )

        canvas.create_line(
            75, 62, 75, 100,
            fill=GREEN,
            width=5
        )

        canvas.create_line(
            75, 82, 55, 65,
            fill=GREEN,
            width=5
        )

        canvas.create_line(
            75, 82, 95, 65,
            fill=GREEN,
            width=5
        )

        tk.Label(
            center,
            text=APP_NAME,
            bg=BG,
            fg=TEAL,
            font=(FONT, 34, "bold")
        ).pack()

        tk.Label(
            center,
            text="Malnutrition Assessment,\nNutrition Screening & Management System",
            bg=BG,
            fg=TEXT,
            font=(FONT, 13),
            justify="center"
        ).pack(pady=(6, 14))

        tk.Label(
            center,
            text=SCHOOL_NAME,
            bg=BG,
            fg=DARK_TEAL,
            font=(FONT, 12, "bold")
        ).pack()

        tk.Label(
            center,
            text=f'"{TAGLINE}"',
            bg=BG,
            fg=MUTED,
            font=(FONT, 11, "italic")
        ).pack(pady=12)

        self.root.after(1400, self.show_login)

    # --------------------------------------------------------
    # LOGIN
    # --------------------------------------------------------

    def show_login(self):
        self.clear_root()

        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True)

        header = tk.Frame(outer, bg=DARK_TEAL, height=100)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="🥗  NUTRICARE",
            bg=DARK_TEAL,
            fg=WHITE,
            font=(FONT, 25, "bold")
        ).pack(anchor="w", padx=40, pady=(18, 2))

        tk.Label(
            header,
            text=f"{SCHOOL_NAME}  •  {TAGLINE}",
            bg=DARK_TEAL,
            fg="#D5F1E7",
            font=NORMAL_FONT
        ).pack(anchor="w", padx=43)

        body = tk.Frame(outer, bg=BG)
        body.pack(fill="both", expand=True)

        login_card = tk.Frame(
            body,
            bg=CARD,
            highlightbackground=BORDER,
            highlightthickness=1
        )
        login_card.place(
            relx=0.5,
            rely=0.48,
            anchor="center",
            width=590,
            height=525
        )

        tk.Label(
            login_card,
            text="Welcome back 👋",
            bg=CARD,
            fg=TEXT,
            font=(FONT, 24, "bold")
        ).pack(pady=(25, 2))

        tk.Label(
            login_card,
            text="Choose your account type to continue",
            bg=CARD,
            fg=MUTED,
            font=NORMAL_FONT
        ).pack()

        role_frame = tk.Frame(login_card, bg=CARD)
        role_frame.pack(fill="x", padx=30, pady=18)

        self.role_buttons = {}
        for role, label in [
            ("student", "🎓 STUDENT"),
            ("parent", "👨‍👩‍👧 PARENT"),
            ("admin", "🔐 ADMINISTRATOR")
        ]:
            btn = tk.Button(
                role_frame,
                text=label,
                command=lambda r=role: self.select_login_role(r),
                relief="flat",
                bd=0,
                cursor="hand2",
                font=(FONT, 9, "bold"),
                padx=8,
                pady=9
            )
            btn.pack(
                side="left",
                fill="x",
                expand=True,
                padx=4
            )
            self.role_buttons[role] = btn

        self.login_form = tk.Frame(login_card, bg=CARD)
        self.login_form.pack(fill="both", expand=True, padx=45)

        self.select_login_role("student")

    def select_login_role(self, role):
        self.current_role = role

        for name, btn in self.role_buttons.items():
            if name == role:
                btn.config(
                    bg=TEAL,
                    fg=WHITE,
                    activebackground=DARK_TEAL
                )
            else:
                btn.config(
                    bg="#EAF2EF",
                    fg=TEXT,
                    activebackground="#DCEAE5"
                )

        for widget in self.login_form.winfo_children():
            widget.destroy()

        if role == "student":
            self.build_student_login()
        elif role == "parent":
            self.build_parent_login()
        else:
            self.build_admin_login()

    def build_student_login(self):
        self.student_login_id = tk.StringVar()
        self.student_login_password = tk.StringVar()
        self.student_show_password = tk.BooleanVar(value=False)

        tk.Label(
            self.login_form,
            text="Student Login",
            bg=CARD,
            fg=TEAL,
            font=(FONT, 17, "bold")
        ).pack(anchor="w", pady=(2, 12))

        tk.Label(
            self.login_form,
            text="Student ID",
            bg=CARD,
            fg=TEXT,
            font=BOLD_FONT
        ).pack(anchor="w")

        tk.Entry(
            self.login_form,
            textvariable=self.student_login_id,
            font=NORMAL_FONT,
            bg="#FAFCFB",
            relief="solid",
            bd=1
        ).pack(fill="x", ipady=8, pady=(4, 12))

        tk.Label(
            self.login_form,
            text="Password",
            bg=CARD,
            fg=TEXT,
            font=BOLD_FONT
        ).pack(anchor="w")

        self.student_password_entry = tk.Entry(
            self.login_form,
            textvariable=self.student_login_password,
            show="•",
            font=NORMAL_FONT,
            bg="#FAFCFB",
            relief="solid",
            bd=1
        )
        self.student_password_entry.pack(
            fill="x",
            ipady=8,
            pady=(4, 2)
        )

        tk.Checkbutton(
            self.login_form,
            text="Show Password",
            variable=self.student_show_password,
            command=lambda: self.toggle_password(
                self.student_password_entry,
                self.student_show_password
            ),
            bg=CARD,
            fg=MUTED,
            activebackground=CARD,
            font=SMALL_FONT
        ).pack(anchor="w")

        self.make_button(
            self.login_form,
            "LOGIN",
            self.student_login,
            bg=TEAL
        ).pack(fill="x", pady=(12, 9))

        separator = tk.Frame(
            self.login_form,
            bg=BORDER,
            height=1
        )
        separator.pack(fill="x", pady=(1, 10))

        tk.Label(
            self.login_form,
            text="First time using NUTRICARE?",
            bg=CARD,
            fg=TEXT,
            font=(FONT, 10, "bold")
        ).pack()

        # CRITICAL: clearly visible registration button
        self.make_button(
            self.login_form,
            "＋ CREATE NEW STUDENT ACCOUNT",
            self.open_registration,
            bg=GREEN,
            font=(FONT, 11, "bold")
        ).pack(fill="x", pady=(6, 5))

        tk.Label(
            self.login_form,
            text="Your Student ID is generated automatically during registration.",
            bg=CARD,
            fg=MUTED,
            font=(FONT, 8)
        ).pack()

    def build_parent_login(self):
        self.parent_login_id = tk.StringVar()
        self.parent_login_password = tk.StringVar()
        self.parent_show_password = tk.BooleanVar(value=False)

        tk.Label(
            self.login_form,
            text="Parent Login",
            bg=CARD,
            fg=TEAL,
            font=(FONT, 17, "bold")
        ).pack(anchor="w", pady=(2, 12))

        tk.Label(
            self.login_form,
            text="Parents can access the student's nutrition information using the student's registered Student ID and password.",
            bg=CARD,
            fg=MUTED,
            font=SMALL_FONT,
            wraplength=470,
            justify="left"
        ).pack(anchor="w", pady=(0, 12))

        tk.Label(
            self.login_form,
            text="Student ID",
            bg=CARD,
            fg=TEXT,
            font=BOLD_FONT
        ).pack(anchor="w")

        tk.Entry(
            self.login_form,
            textvariable=self.parent_login_id,
            font=NORMAL_FONT,
            bg="#FAFCFB",
            relief="solid",
            bd=1
        ).pack(fill="x", ipady=8, pady=(4, 12))

        tk.Label(
            self.login_form,
            text="Student Password",
            bg=CARD,
            fg=TEXT,
            font=BOLD_FONT
        ).pack(anchor="w")

        entry = tk.Entry(
            self.login_form,
            textvariable=self.parent_login_password,
            show="•",
            font=NORMAL_FONT,
            bg="#FAFCFB",
            relief="solid",
            bd=1
        )
        entry.pack(fill="x", ipady=8, pady=(4, 2))

        tk.Checkbutton(
            self.login_form,
            text="Show Password",
            variable=self.parent_show_password,
            command=lambda: self.toggle_password(
                entry,
                self.parent_show_password
            ),
            bg=CARD,
            fg=MUTED,
            activebackground=CARD,
            font=SMALL_FONT
        ).pack(anchor="w")

        self.make_button(
            self.login_form,
            "LOGIN AS PARENT",
            self.parent_login,
            bg=TEAL
        ).pack(fill="x", pady=(18, 0))

    def build_admin_login(self):
        self.admin_username = tk.StringVar()
        self.admin_password = tk.StringVar()
        self.admin_show_password = tk.BooleanVar(value=False)

        tk.Label(
            self.login_form,
            text="Administrator Login",
            bg=CARD,
            fg=TEAL,
            font=(FONT, 17, "bold")
        ).pack(anchor="w", pady=(2, 18))

        tk.Label(
            self.login_form,
            text="Username",
            bg=CARD,
            fg=TEXT,
            font=BOLD_FONT
        ).pack(anchor="w")

        tk.Entry(
            self.login_form,
            textvariable=self.admin_username,
            font=NORMAL_FONT,
            bg="#FAFCFB",
            relief="solid",
            bd=1
        ).pack(fill="x", ipady=8, pady=(4, 13))

        tk.Label(
            self.login_form,
            text="Password",
            bg=CARD,
            fg=TEXT,
            font=BOLD_FONT
        ).pack(anchor="w")

        entry = tk.Entry(
            self.login_form,
            textvariable=self.admin_password,
            show="•",
            font=NORMAL_FONT,
            bg="#FAFCFB",
            relief="solid",
            bd=1
        )
        entry.pack(fill="x", ipady=8, pady=(4, 2))

        tk.Checkbutton(
            self.login_form,
            text="Show Password",
            variable=self.admin_show_password,
            command=lambda: self.toggle_password(
                entry,
                self.admin_show_password
            ),
            bg=CARD,
            fg=MUTED,
            activebackground=CARD,
            font=SMALL_FONT
        ).pack(anchor="w")

        self.make_button(
            self.login_form,
            "LOGIN AS ADMINISTRATOR",
            self.admin_login,
            bg=DARK_TEAL
        ).pack(fill="x", pady=(20, 0))

    def toggle_password(self, entry, variable):
        entry.config(show="" if variable.get() else "•")

    def student_login(self):
        sid = self.student_login_id.get().strip().upper()
        password = self.student_login_password.get()

        if not sid or not password:
            messagebox.showwarning(
                "Missing Information",
                "Please enter your Student ID and password."
            )
            return

        try:
            student = self.db.authenticate_student(sid, password)
        except sqlite3.Error as exc:
            messagebox.showerror("Database Error", str(exc))
            return

        if student is None:
            messagebox.showerror(
                "Login Failed",
                "Incorrect Student ID or password."
            )
            return

        self.set_student_session(student)
        self.show_student_dashboard()

    def parent_login(self):
        sid = self.parent_login_id.get().strip().upper()
        password = self.parent_login_password.get()

        if not sid or not password:
            messagebox.showwarning(
                "Missing Information",
                "Please enter the Student ID and password."
            )
            return

        try:
            student = self.db.authenticate_student(sid, password)
        except sqlite3.Error as exc:
            messagebox.showerror("Database Error", str(exc))
            return

        if student is None:
            messagebox.showerror(
                "Login Failed",
                "Incorrect Student ID or password."
            )
            return

        self.set_student_session(student)
        self.current_role = "parent"
        self.show_parent_dashboard()

    def admin_login(self):
        username = self.admin_username.get().strip()
        password = self.admin_password.get()

        if not username or not password:
            messagebox.showwarning(
                "Missing Information",
                "Please enter username and password."
            )
            return

        try:
            admin = self.db.authenticate_admin(username, password)
        except sqlite3.Error as exc:
            messagebox.showerror("Database Error", str(exc))
            return

        if admin is None:
            messagebox.showerror(
                "Login Failed",
                "Incorrect administrator credentials."
            )
            return

        self.current_role = "admin"
        self.current_student_id = None
        self.current_student = None
        self.show_admin_dashboard()

    def set_student_session(self, student):
        self.current_student_id = student["student_id"]
        self.current_student = student

    # --------------------------------------------------------
    # REGISTRATION
    # --------------------------------------------------------

    def open_registration(self):
        self.clear_root()

        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True)

        header = tk.Frame(outer, bg=DARK_TEAL, height=90)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="📝 Create New Student Account",
            bg=DARK_TEAL,
            fg=WHITE,
            font=(FONT, 23, "bold")
        ).pack(anchor="w", padx=35, pady=(17, 2))

        tk.Label(
            header,
            text="Your Student ID will be generated automatically.",
            bg=DARK_TEAL,
            fg="#D5F1E7",
            font=NORMAL_FONT
        ).pack(anchor="w", padx=38)

        content = tk.Frame(outer, bg=BG)
        content.pack(fill="both", expand=True)

        canvas = tk.Canvas(
            content,
            bg=BG,
            highlightthickness=0
        )
        scrollbar = ttk.Scrollbar(
            content,
            orient="vertical",
            command=canvas.yview
        )

        scroll_frame = tk.Frame(canvas, bg=BG)

        scroll_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(
                scrollregion=canvas.bbox("all")
            )
        )

        canvas.create_window(
            (0, 0),
            window=scroll_frame,
            anchor="nw"
        )
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(
            side="left",
            fill="both",
            expand=True
        )
        scrollbar.pack(
            side="right",
            fill="y"
        )

        card = tk.Frame(
            scroll_frame,
            bg=CARD,
            highlightbackground=BORDER,
            highlightthickness=1
        )
        card.pack(
            padx=120,
            pady=25,
            fill="x"
        )

        for col in range(4):
            card.columnconfigure(col, weight=1)

        self.reg_vars = {}

        fields = [
            ("name", "Student Name", 0, 0),
            ("dob", "Date of Birth (YYYY-MM-DD)", 0, 2),
            ("class_name", "Class", 1, 0),
            ("section", "Section", 1, 2),
            ("roll_number", "Roll Number", 2, 0),
            ("parent_name", "Parent / Guardian Name", 2, 2),
            ("parent_contact", "Parent / Guardian Contact", 3, 0),
        ]

        for key, label, row, col in fields:
            var = tk.StringVar()
            self.reg_vars[key] = var

            tk.Label(
                card,
                text=label,
                bg=CARD,
                fg=TEXT,
                font=BOLD_FONT
            ).grid(
                row=row * 2,
                column=col,
                sticky="w",
                padx=18,
                pady=(15, 4)
            )

            entry = tk.Entry(
                card,
                textvariable=var,
                font=NORMAL_FONT,
                bg="#FAFCFB",
                relief="solid",
                bd=1
            )
            entry.grid(
                row=row * 2 + 1,
                column=col,
                sticky="ew",
                padx=18,
                pady=(0, 8),
                ipady=7
            )

        self.reg_vars["gender"] = tk.StringVar(value="Select")

        tk.Label(
            card,
            text="Gender",
            bg=CARD,
            fg=TEXT,
            font=BOLD_FONT
        ).grid(
            row=8,
            column=2,
            sticky="w",
            padx=18,
            pady=(15, 4)
        )

        gender = ttk.Combobox(
            card,
            textvariable=self.reg_vars["gender"],
            values=["Male", "Female", "Other"],
            state="readonly",
            font=NORMAL_FONT
        )
        gender.grid(
            row=9,
            column=2,
            sticky="ew",
            padx=18,
            pady=(0, 8)
        )

        self.reg_vars["password"] = tk.StringVar()
        self.reg_vars["confirm_password"] = tk.StringVar()

        tk.Label(
            card,
            text="Password",
            bg=CARD,
            fg=TEXT,
            font=BOLD_FONT
        ).grid(
            row=8,
            column=0,
            sticky="w",
            padx=18,
            pady=(15, 4)
        )

        self.reg_password_entry = tk.Entry(
            card,
            textvariable=self.reg_vars["password"],
            show="•",
            font=NORMAL_FONT,
            bg="#FAFCFB",
            relief="solid",
            bd=1
        )
        self.reg_password_entry.grid(
            row=9,
            column=0,
            sticky="ew",
            padx=18,
            pady=(0, 8),
            ipady=7
        )

        tk.Label(
            card,
            text="Confirm Password",
            bg=CARD,
            fg=TEXT,
            font=BOLD_FONT
        ).grid(
            row=10,
            column=0,
            sticky="w",
            padx=18,
            pady=(10, 4)
        )

        self.reg_confirm_entry = tk.Entry(
            card,
            textvariable=self.reg_vars["confirm_password"],
            show="•",
            font=NORMAL_FONT,
            bg="#FAFCFB",
            relief="solid",
            bd=1
        )
        self.reg_confirm_entry.grid(
            row=11,
            column=0,
            sticky="ew",
            padx=18,
            pady=(0, 8),
            ipady=7
        )

        self.reg_show = tk.BooleanVar(value=False)

        tk.Checkbutton(
            card,
            text="Show Passwords",
            variable=self.reg_show,
            command=self.toggle_registration_password,
            bg=CARD,
            fg=MUTED,
            activebackground=CARD,
            font=SMALL_FONT
        ).grid(
            row=12,
            column=0,
            sticky="w",
            padx=18,
            pady=(0, 15)
        )

        tk.Label(
            card,
            text="All fields are required. Please use a password you can remember.",
            bg=CARD,
            fg=MUTED,
            font=SMALL_FONT
        ).grid(
            row=13,
            column=0,
            columnspan=4,
            sticky="w",
            padx=18,
            pady=(5, 15)
        )

        button_frame = tk.Frame(card, bg=CARD)
        button_frame.grid(
            row=14,
            column=0,
            columnspan=4,
            sticky="ew",
            padx=18,
            pady=(5, 22)
        )

        self.make_button(
            button_frame,
            "CREATE ACCOUNT",
            self.register_student,
            bg=GREEN
        ).pack(
            side="left",
            fill="x",
            expand=True,
            padx=(0, 8)
        )

        self.make_button(
            button_frame,
            "BACK TO LOGIN",
            self.show_login,
            bg="#71827D"
        ).pack(
            side="left",
            fill="x",
            expand=True,
            padx=(8, 0)
        )

    def toggle_registration_password(self):
        show = "" if self.reg_show.get() else "•"
        self.reg_password_entry.config(show=show)
        self.reg_confirm_entry.config(show=show)

    def register_student(self):
        data = {key: var.get().strip() for key, var in self.reg_vars.items()}

        required = [
            "name",
            "dob",
            "gender",
            "class_name",
            "section",
            "roll_number",
            "parent_name",
            "parent_contact",
            "password",
            "confirm_password"
        ]

        if any(not data.get(key) for key in required):
            messagebox.showwarning(
                "Incomplete Registration",
                "Please fill in all required fields."
            )
            return

        if data["gender"] == "Select":
            messagebox.showwarning(
                "Gender Required",
                "Please select a gender."
            )
            return

        try:
            datetime.date.fromisoformat(data["dob"])
        except ValueError:
            messagebox.showerror(
                "Invalid Date",
                "Date of Birth must be in YYYY-MM-DD format."
            )
            return

        if data["password"] != data["confirm_password"]:
            messagebox.showerror(
                "Password Mismatch",
                "Password and Confirm Password do not match."
            )
            return

        if len(data["password"]) < 6:
            messagebox.showwarning(
                "Weak Password",
                "Please use a password of at least 6 characters."
            )
            return

        if not data["parent_contact"].replace("+", "").replace("-", "").replace(" ", "").isdigit():
            messagebox.showwarning(
                "Invalid Contact",
                "Please enter a valid parent/guardian contact number."
            )
            return

        try:
            student_id = self.db.create_student(data)
        except sqlite3.IntegrityError:
            messagebox.showerror(
                "Registration Error",
                "This student record could not be created. Please try again."
            )
            return
        except sqlite3.Error as exc:
            messagebox.showerror(
                "Database Error",
                f"Registration failed.\n\n{exc}"
            )
            return

        success = tk.Toplevel(self.root)
        success.title("Registration Successful")
        success.geometry("510x390")
        success.resizable(False, False)
        success.configure(bg=CARD)
        success.transient(self.root)
        success.grab_set()

        tk.Label(
            success,
            text="🎉",
            bg=CARD,
            font=(FONT, 38)
        ).pack(pady=(20, 0))

        tk.Label(
            success,
            text="REGISTRATION SUCCESSFUL",
            bg=CARD,
            fg=GREEN,
            font=(FONT, 20, "bold")
        ).pack(pady=(0, 12))

        tk.Label(
            success,
            text="Your Student ID is:",
            bg=CARD,
            fg=TEXT,
            font=NORMAL_FONT
        ).pack()

        id_label = tk.Label(
            success,
            text=student_id,
            bg="#EAF7F0",
            fg=DARK_TEAL,
            font=(FONT, 25, "bold"),
            padx=25,
            pady=12
        )
        id_label.pack(pady=10)

        tk.Label(
            success,
            text="Save this ID for future student or parent login.",
            bg=CARD,
            fg=MUTED,
            font=SMALL_FONT
        ).pack()

        button_frame = tk.Frame(success, bg=CARD)
        button_frame.pack(fill="x", padx=55, pady=18)

        def copy_id():
            self.root.clipboard_clear()
            self.root.clipboard_append(student_id)
            self.root.update()
            messagebox.showinfo(
                "Copied",
                "Student ID copied to clipboard.",
                parent=success
            )

        self.make_button(
            button_frame,
            "COPY STUDENT ID",
            copy_id,
            bg=TEAL
        ).pack(
            side="left",
            fill="x",
            expand=True,
            padx=4
        )

        def finish():
            success.destroy()
            self.show_login()

        self.make_button(
            button_frame,
            "BACK TO LOGIN",
            finish,
            bg=GREEN
        ).pack(
            side="left",
            fill="x",
            expand=True,
            padx=4
        )

    # --------------------------------------------------------
    # DASHBOARD FRAME
    # --------------------------------------------------------

    def build_dashboard_shell(self, title, subtitle, sidebar_items, logout_command):
        self.clear_root()

        root_frame = tk.Frame(self.root, bg=BG)
        root_frame.pack(fill="both", expand=True)

        sidebar = tk.Frame(
            root_frame,
            bg=DARK_TEAL,
            width=235
        )
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(
            sidebar,
            text="🥗",
            bg=DARK_TEAL,
            fg=WHITE,
            font=(FONT, 30)
        ).pack(pady=(20, 0))

        tk.Label(
            sidebar,
            text="NUTRICARE",
            bg=DARK_TEAL,
            fg=WHITE,
            font=(FONT, 20, "bold")
        ).pack()

        tk.Label(
            sidebar,
            text="Measure. Understand.\nImprove.",
            bg=DARK_TEAL,
            fg="#BDE4D8",
            font=(FONT, 8),
            justify="center"
        ).pack(pady=(0, 18))

        self.nav_frame = tk.Frame(sidebar, bg=DARK_TEAL)
        self.nav_frame.pack(fill="both", expand=True, padx=10)

        self.nav_buttons = {}

        for key, label, callback in sidebar_items:
            btn = tk.Button(
                self.nav_frame,
                text=label,
                command=callback,
                bg=DARK_TEAL,
                fg="#DDF1EB",
                activebackground=TEAL,
                activeforeground=WHITE,
                anchor="w",
                relief="flat",
                bd=0,
                cursor="hand2",
                font=(FONT, 10, "bold"),
                padx=15,
                pady=10
            )
            btn.pack(fill="x", pady=2)
            self.nav_buttons[key] = btn

        bottom = tk.Frame(sidebar, bg=DARK_TEAL)
        bottom.pack(fill="x", padx=10, pady=15)

        self.make_button(
            bottom,
            "🚪  Logout",
            logout_command,
            bg="#174F49"
        ).pack(fill="x")

        main = tk.Frame(root_frame, bg=BG)
        main.pack(side="left", fill="both", expand=True)

        header = tk.Frame(
            main,
            bg=WHITE,
            height=78,
            highlightbackground=BORDER,
            highlightthickness=1
        )
        header.pack(fill="x")
        header.pack_propagate(False)

        title_frame = tk.Frame(header, bg=WHITE)
        title_frame.pack(
            side="left",
            fill="both",
            expand=True,
            padx=25
        )

        tk.Label(
            title_frame,
            text=title,
            bg=WHITE,
            fg=TEXT,
            font=(FONT, 19, "bold")
        ).pack(anchor="w", pady=(13, 0))

        tk.Label(
            title_frame,
            text=subtitle,
            bg=WHITE,
            fg=MUTED,
            font=SMALL_FONT
        ).pack(anchor="w")

        self.page_container = tk.Frame(main, bg=BG)
        self.page_container.pack(fill="both", expand=True)

        return self.page_container

    def set_active_nav(self, key):
        for name, btn in self.nav_buttons.items():
            if name == key:
                btn.config(
                    bg=TEAL,
                    fg=WHITE
                )
            else:
                btn.config(
                    bg=DARK_TEAL,
                    fg="#DDF1EB"
                )

    def clear_page(self):
        for widget in self.page_container.winfo_children():
            widget.destroy()

    # --------------------------------------------------------
    # STUDENT DASHBOARD
    # --------------------------------------------------------

    def show_student_dashboard(self):
        self.current_role = "student"

        items = [
            ("dashboard", "🏠  Dashboard", self.student_home),
            ("profile", "👤  My Profile", self.student_profile),
            ("assessment", "🥗  Nutrition Assessment", self.student_assessment),
            ("quiz", "🧠  Nutrition Quiz", self.student_quiz),
            ("progress", "📊  My Progress", self.student_progress),
            ("recommendations", "💡  Recommendations", self.student_recommendations),
            ("guide", "📚  Nutrition Guide", self.nutrition_guide)
        ]

        self.build_dashboard_shell(
            "Student Dashboard",
            f"Welcome, {self.current_student['name']}",
            items,
            self.logout
        )

        self.student_home()

    def student_home(self):
        self.set_active_nav("dashboard")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Your Nutrition Overview",
            "A quick view of your latest screening and learning progress."
        )

        latest = self.db.latest_assessment(self.current_student_id)
        quiz = self.db.latest_quiz(self.current_student_id)

        cards = tk.Frame(self.page_container, bg=BG)
        cards.pack(fill="x", padx=25)

        bmi_value = f"{latest['bmi']:.1f}" if latest else "—"
        nutrition = latest["nutrition_category"] if latest else "Not assessed"
        risk = latest["risk_level"] if latest else "Not assessed"
        quiz_value = (
            f"{quiz['percentage']:.0f}%"
            if quiz else "—"
        )

        values = [
            ("👤", "Student ID", self.current_student_id, TEAL),
            ("⚖", "Current BMI", bmi_value, GREEN),
            ("🥗", "Nutrition Status", nutrition, ORANGE),
            ("🛡", "Risk Level", risk, risk_color(risk)),
            ("🧠", "Quiz Score", quiz_value, TEAL)
        ]

        for i, (icon, label, value, color) in enumerate(values):
            card = tk.Frame(
                cards,
                bg=CARD,
                highlightbackground=BORDER,
                highlightthickness=1
            )
            card.grid(
                row=0,
                column=i,
                sticky="nsew",
                padx=5
            )
            cards.columnconfigure(i, weight=1)

            tk.Label(
                card,
                text=icon,
                bg=CARD,
                fg=color,
                font=(FONT, 25)
            ).pack(anchor="w", padx=15, pady=(14, 0))

            tk.Label(
                card,
                text=label,
                bg=CARD,
                fg=MUTED,
                font=SMALL_FONT
            ).pack(anchor="w", padx=15)

            tk.Label(
                card,
                text=value,
                bg=CARD,
                fg=TEXT,
                font=(FONT, 12, "bold"),
                wraplength=150
            ).pack(anchor="w", padx=15, pady=(2, 15))

        lower = tk.Frame(self.page_container, bg=BG)
        lower.pack(fill="both", expand=True, padx=25, pady=18)

        history_card = self.card(lower, "Recent Assessment")
        history_card.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(0, 9)
        )

        if latest:
            details = [
                ("Assessment Date", latest["assessment_date"]),
                ("Height", f"{latest['height']:.1f} cm"),
                ("Weight", f"{latest['weight']:.1f} kg"),
                ("BMI", f"{latest['bmi']:.1f}"),
                ("Screening Indicator", latest["nutrition_category"]),
                ("Risk Level", f"{risk_symbol(latest['risk_level'])} {latest['risk_level']}")
            ]

            for label, value in details:
                row = tk.Frame(history_card, bg=CARD)
                row.pack(fill="x", padx=18, pady=5)

                tk.Label(
                    row,
                    text=label,
                    bg=CARD,
                    fg=MUTED,
                    font=SMALL_FONT
                ).pack(side="left")

                tk.Label(
                    row,
                    text=value,
                    bg=CARD,
                    fg=TEXT,
                    font=BOLD_FONT
                ).pack(side="right")
        else:
            tk.Label(
                history_card,
                text="No assessment records available yet.\nComplete your first Nutrition Assessment.",
                bg=CARD,
                fg=MUTED,
                font=NORMAL_FONT,
                justify="center"
            ).pack(expand=True, pady=35)

            self.make_button(
                history_card,
                "START ASSESSMENT",
                self.student_assessment,
                bg=GREEN
            ).pack(pady=(0, 20))

        quiz_card = self.card(lower, "Learning Progress")
        quiz_card.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(9, 0)
        )

        if quiz:
            tk.Label(
                quiz_card,
                text=f"{quiz['percentage']:.0f}%",
                bg=CARD,
                fg=TEAL,
                font=(FONT, 35, "bold")
            ).pack(pady=(25, 0))

            tk.Label(
                quiz_card,
                text=f"{quiz['score']} / {quiz['total_questions']} correct",
                bg=CARD,
                fg=TEXT,
                font=BOLD_FONT
            ).pack()

            tk.Label(
                quiz_card,
                text=quiz["category"],
                bg=CARD,
                fg=MUTED,
                font=NORMAL_FONT
            ).pack(pady=6)

            self.make_button(
                quiz_card,
                "TAKE QUIZ AGAIN",
                self.student_quiz,
                bg=TEAL
            ).pack(pady=15)
        else:
            tk.Label(
                quiz_card,
                text="You have not completed the nutrition quiz yet.",
                bg=CARD,
                fg=MUTED,
                font=NORMAL_FONT,
                wraplength=280,
                justify="center"
            ).pack(pady=35)

            self.make_button(
                quiz_card,
                "START QUIZ",
                self.student_quiz,
                bg=TEAL
            ).pack()

    def student_profile(self):
        self.set_active_nav("profile")
        self.clear_page()

        self.section_title(
            self.page_container,
            "My Profile",
            "Your registered student information."
        )

        card = self.card(self.page_container)
        card.pack(
            padx=80,
            pady=5,
            fill="x"
        )

        student = self.db.get_student(self.current_student_id)

        fields = [
            ("Student ID", student["student_id"]),
            ("Student Name", student["name"]),
            ("Date of Birth", student["dob"]),
            ("Gender", student["gender"]),
            ("Class", student["class_name"]),
            ("Section", student["section"]),
            ("Roll Number", student["roll_number"]),
            ("Parent / Guardian", student["parent_name"]),
            ("Parent Contact", student["parent_contact"]),
            ("Registration Date", student["registration_date"])
        ]

        for i, (label, value) in enumerate(fields):
            r = i // 2
            c = i % 2

            box = tk.Frame(card, bg="#F8FBFA")
            box.grid(
                row=r,
                column=c,
                sticky="ew",
                padx=10,
                pady=8
            )

            card.columnconfigure(c, weight=1)

            tk.Label(
                box,
                text=label,
                bg="#F8FBFA",
                fg=MUTED,
                font=SMALL_FONT
            ).pack(anchor="w", padx=12, pady=(9, 0))

            tk.Label(
                box,
                text=value,
                bg="#F8FBFA",
                fg=TEXT,
                font=BOLD_FONT
            ).pack(anchor="w", padx=12, pady=(2, 9))

    # --------------------------------------------------------
    # ASSESSMENT
    # --------------------------------------------------------

    def student_assessment(self):
        self.set_active_nav("assessment")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Nutrition Assessment",
            "Complete this educational screening form honestly."
        )

        outer = tk.Frame(self.page_container, bg=BG)
        outer.pack(fill="both", expand=True)

        canvas = tk.Canvas(
            outer,
            bg=BG,
            highlightthickness=0
        )
        scrollbar = ttk.Scrollbar(
            outer,
            orient="vertical",
            command=canvas.yview
        )

        form = tk.Frame(canvas, bg=BG)

        form.bind(
            "<Configure>",
            lambda e: canvas.configure(
                scrollregion=canvas.bbox("all")
            )
        )

        canvas.create_window(
            (0, 0),
            window=form,
            anchor="nw"
        )
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        card = self.card(form, "Body Measurements")
        card.pack(fill="x", padx=70, pady=8)

        card.columnconfigure(1, weight=1)
        card.columnconfigure(3, weight=1)

        self.assess_height = tk.StringVar()
        self.assess_weight = tk.StringVar()

        self.create_entry(card, 0, "Height (cm)", self.assess_height)
        self.create_entry(card, 1, "Weight (kg)", self.assess_weight)

        card2 = self.card(form, "Nutrition & Lifestyle Screening")
        card2.pack(fill="x", padx=70, pady=8)

        # Keep grid-managed widgets inside a dedicated child frame.
        # The card title is managed by pack(), so direct grid() children
        # inside card2 would cause a TclError.
        screening_grid = tk.Frame(card2, bg=CARD)
        screening_grid.pack(fill="x", padx=0, pady=(0, 10))
        screening_grid.columnconfigure(1, weight=1)

        self.assess_vars = {}

        options = [
            ("meal_frequency", "Meal frequency", [
                "0–1 meals/day",
                "1–2 meals/day",
                "2–3 meals/day",
                "3+ meals/day"
            ]),
            ("fruit_veg", "Fruit / vegetable intake", [
                "Rarely",
                "1–2 servings/week",
                "3–4 servings/week",
                "Daily"
            ]),
            ("water_intake", "Water intake", [
                "Less than 3 glasses",
                "3–5 glasses",
                "6–7 glasses",
                "8+ glasses"
            ]),
            ("breakfast", "Breakfast habits", [
                "Rarely",
                "Sometimes",
                "Usually"
            ]),
            ("junk_food", "Junk food frequency", [
                "Rarely",
                "1–3 times/week",
                "4–6 times/week",
                "Daily"
            ]),
            ("activity", "Physical activity", [
                "Rarely",
                "1–2 days/week",
                "3–5 days/week",
                "Daily"
            ]),
            ("screening_questions", "Have you noticed ongoing nutrition-related concerns?", [
                "No",
                "Yes"
            ])
        ]

        for i, (key, label, values) in enumerate(options):
            var = tk.StringVar(value=values[0])
            self.assess_vars[key] = var

            tk.Label(
                screening_grid,
                text=label,
                bg=CARD,
                fg=TEXT,
                font=BOLD_FONT
            ).grid(
                row=i,
                column=0,
                sticky="w",
                padx=18,
                pady=10
            )

            combo = ttk.Combobox(
                screening_grid,
                textvariable=var,
                values=values,
                state="readonly",
                font=NORMAL_FONT
            )
            combo.grid(
                row=i,
                column=1,
                sticky="ew",
                padx=18,
                pady=10
            )

        screening_grid.columnconfigure(1, weight=1)

        notes_card = self.card(form, "Additional Notes")
        notes_card.pack(fill="x", padx=70, pady=8)

        self.assess_notes = tk.Text(
            notes_card,
            height=5,
            font=NORMAL_FONT,
            bg="#FAFCFB",
            fg=TEXT,
            relief="solid",
            bd=1
        )
        self.assess_notes.pack(
            fill="x",
            padx=18,
            pady=(5, 18)
        )

        disclaimer = tk.Label(
            form,
            text=(
                "Important: This is an educational screening indicator, not a medical diagnosis. "
                "For children and adolescents, BMI interpretation requires age- and sex-specific "
                "growth references. Discuss health concerns with a parent/guardian and a qualified "
                "healthcare professional."
            ),
            bg="#FFF7E8",
            fg="#73531F",
            font=SMALL_FONT,
            wraplength=950,
            justify="left",
            padx=15,
            pady=12
        )
        disclaimer.pack(
            fill="x",
            padx=70,
            pady=8
        )

        self.make_button(
            form,
            "CALCULATE & SAVE ASSESSMENT",
            self.save_assessment,
            bg=GREEN,
            font=(FONT, 11, "bold")
        ).pack(
            fill="x",
            padx=70,
            pady=(8, 25)
        )

    def save_assessment(self):
        height = safe_float(self.assess_height.get())
        weight = safe_float(self.assess_weight.get())

        if height is None or weight is None:
            messagebox.showerror(
                "Invalid Measurements",
                "Please enter valid numeric height and weight."
            )
            return

        if height <= 50 or height > 250:
            messagebox.showwarning(
                "Check Height",
                "Please enter a realistic height in centimetres."
            )
            return

        if weight <= 5 or weight > 300:
            messagebox.showwarning(
                "Check Weight",
                "Please enter a realistic weight in kilograms."
            )
            return

        bmi = calculate_bmi(height, weight)

        if bmi is None:
            messagebox.showerror(
                "Calculation Error",
                "BMI could not be calculated."
            )
            return

        data = {
            "height": height,
            "weight": weight,
            "bmi": bmi,
            "nutrition_category": bmi_screening_label(bmi),
            "meal_frequency": self.assess_vars["meal_frequency"].get(),
            "fruit_veg": self.assess_vars["fruit_veg"].get(),
            "water_intake": self.assess_vars["water_intake"].get(),
            "breakfast": self.assess_vars["breakfast"].get(),
            "junk_food": self.assess_vars["junk_food"].get(),
            "activity": self.assess_vars["activity"].get(),
            "screening_questions": self.assess_vars["screening_questions"].get(),
            "notes": self.assess_notes.get("1.0", "end").strip()
        }

        data["risk_level"] = risk_from_assessment(data)

        try:
            self.db.add_assessment(self.current_student_id, data)
        except sqlite3.Error as exc:
            messagebox.showerror(
                "Database Error",
                f"Assessment could not be saved.\n\n{exc}"
            )
            return

        messagebox.showinfo(
            "Assessment Saved",
            f"Assessment saved successfully.\n\n"
            f"Screening BMI: {bmi:.1f}\n"
            f"Screening indicator: {data['nutrition_category']}\n"
            f"Risk level: {data['risk_level']}\n\n"
            "Remember: this is not a medical diagnosis."
        )

        self.student_progress()

    # --------------------------------------------------------
    # QUIZ
    # --------------------------------------------------------

    def student_quiz(self):
        self.set_active_nav("quiz")
        self.clear_page()

        self.quiz_questions = [
            (
                "Which combination best represents a balanced diet?",
                [
                    "Only carbohydrates",
                    "A variety of nutrients in suitable amounts",
                    "Only fruits",
                    "Only protein-rich foods"
                ],
                1
            ),
            (
                "Which nutrient is especially important for building and repairing tissues?",
                [
                    "Protein",
                    "Water",
                    "Fiber",
                    "Vitamin C"
                ],
                0
            ),
            (
                "Which is generally a good source of dietary fiber?",
                [
                    "Whole grains and vegetables",
                    "Soft drinks",
                    "Candy",
                    "Butter"
                ],
                0
            ),
            (
                "Why is water important?",
                [
                    "It replaces every nutrient",
                    "It supports many normal body functions",
                    "It is only needed during exercise",
                    "It is unnecessary when eating fruits"
                ],
                1
            ),
            (
                "Which group contains micronutrients?",
                [
                    "Vitamins and minerals",
                    "Proteins and fats",
                    "Carbohydrates and proteins",
                    "Water and fiber"
                ],
                0
            ),
            (
                "Which habit is generally healthier?",
                [
                    "Skipping breakfast every day",
                    "Regular balanced meals",
                    "Replacing meals with sugary drinks",
                    "Avoiding all fats"
                ],
                1
            ),
            (
                "Which is an example of a protein-rich food?",
                [
                    "Pulses",
                    "Soft drink",
                    "Sugar",
                    "Table salt"
                ],
                0
            ),
            (
                "Why are fruits and vegetables encouraged?",
                [
                    "They provide a variety of useful nutrients",
                    "They contain no water",
                    "They replace all meals",
                    "They contain only protein"
                ],
                0
            ),
            (
                "What is malnutrition?",
                [
                    "Only being underweight",
                    "A condition involving inadequate, excessive or imbalanced nutrition",
                    "Only eating vegetables",
                    "Drinking too much water"
                ],
                1
            ),
            (
                "If you have an ongoing nutrition concern, what is a sensible step?",
                [
                    "Ignore it",
                    "Discuss it with a trusted adult and qualified professional",
                    "Follow random internet diets",
                    "Stop eating a food group completely"
                ],
                1
            )
        ]

        self.quiz_index = 0
        self.quiz_score = 0
        self.quiz_answer = tk.IntVar(value=-1)

        self.quiz_container = tk.Frame(
            self.page_container,
            bg=BG
        )
        self.quiz_container.pack(
            fill="both",
            expand=True,
            padx=80,
            pady=10
        )

        self.render_quiz_question()

    def render_quiz_question(self):
        for widget in self.quiz_container.winfo_children():
            widget.destroy()

        if self.quiz_index >= len(self.quiz_questions):
            self.finish_quiz()
            return

        question, options, correct = self.quiz_questions[self.quiz_index]

        card = self.card(self.quiz_container)
        card.pack(
            fill="x",
            pady=20
        )

        progress = self.quiz_index / len(self.quiz_questions)

        tk.Label(
            card,
            text=f"Question {self.quiz_index + 1} of {len(self.quiz_questions)}",
            bg=CARD,
            fg=TEAL,
            font=(FONT, 11, "bold")
        ).pack(anchor="w", padx=25, pady=(20, 5))

        ttk.Progressbar(
            card,
            maximum=1,
            value=progress,
            length=500
        ).pack(fill="x", padx=25, pady=(0, 20))

        tk.Label(
            card,
            text=question,
            bg=CARD,
            fg=TEXT,
            font=(FONT, 17, "bold"),
            wraplength=850,
            justify="left"
        ).pack(anchor="w", padx=25, pady=(0, 20))

        self.quiz_answer.set(-1)

        for i, option in enumerate(options):
            tk.Radiobutton(
                card,
                text=option,
                variable=self.quiz_answer,
                value=i,
                bg=CARD,
                activebackground=CARD,
                fg=TEXT,
                font=NORMAL_FONT,
                anchor="w",
                padx=15,
                pady=8
            ).pack(fill="x", padx=25)

        self.make_button(
            card,
            "NEXT QUESTION →",
            self.next_quiz_question,
            bg=TEAL
        ).pack(
            fill="x",
            padx=25,
            pady=25
        )

    def next_quiz_question(self):
        answer = self.quiz_answer.get()

        if answer == -1:
            messagebox.showwarning(
                "Choose an Answer",
                "Please select an answer before continuing."
            )
            return

        if answer == self.quiz_questions[self.quiz_index][2]:
            self.quiz_score += 1

        self.quiz_index += 1
        self.render_quiz_question()

    def finish_quiz(self):
        total = len(self.quiz_questions)
        percentage = (self.quiz_score / total) * 100

        if percentage >= 80:
            category = "Excellent Nutrition Awareness"
        elif percentage >= 60:
            category = "Good Nutrition Awareness"
        elif percentage >= 40:
            category = "Developing Awareness"
        else:
            category = "Needs More Learning"

        try:
            self.db.add_quiz_result(
                self.current_student_id,
                self.quiz_score,
                total,
                percentage,
                category
            )
        except sqlite3.Error as exc:
            messagebox.showerror(
                "Database Error",
                f"Quiz result could not be saved.\n\n{exc}"
            )
            return

        card = self.card(self.quiz_container)
        card.pack(
            fill="both",
            expand=True,
            pady=20
        )

        tk.Label(
            card,
            text="🎉 Quiz Complete!",
            bg=CARD,
            fg=TEAL,
            font=(FONT, 26, "bold")
        ).pack(pady=(45, 8))

        tk.Label(
            card,
            text=f"{self.quiz_score} / {total}",
            bg=CARD,
            fg=GREEN,
            font=(FONT, 42, "bold")
        ).pack()

        tk.Label(
            card,
            text=f"Percentage: {percentage:.0f}%",
            bg=CARD,
            fg=TEXT,
            font=(FONT, 15, "bold")
        ).pack(pady=4)

        tk.Label(
            card,
            text=category,
            bg=CARD,
            fg=MUTED,
            font=NORMAL_FONT
        ).pack()

        self.make_button(
            card,
            "TAKE QUIZ AGAIN",
            self.student_quiz,
            bg=TEAL
        ).pack(pady=25)

    # --------------------------------------------------------
    # PROGRESS
    # --------------------------------------------------------

    def student_progress(self):
        self.set_active_nav("progress")
        self.clear_page()

        self.section_title(
            self.page_container,
            "My Progress",
            "Your assessment and quiz history."
        )

        history = self.db.assessment_history(self.current_student_id)
        quizzes = self.db.quiz_history(self.current_student_id)

        chart_frame = tk.Frame(self.page_container, bg=BG)
        chart_frame.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=5
        )

        bmi_card = self.card(chart_frame, "BMI / Screening Trend")
        bmi_card.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(0, 7)
        )

        bmi_canvas = tk.Canvas(
            bmi_card,
            bg=CARD,
            highlightthickness=0
        )
        bmi_canvas.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=10
        )

        self.draw_line_chart(
            bmi_canvas,
            [row["bmi"] for row in history],
            "BMI"
        )

        quiz_card = self.card(chart_frame, "Quiz Performance")
        quiz_card.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(7, 0)
        )

        quiz_canvas = tk.Canvas(
            quiz_card,
            bg=CARD,
            highlightthickness=0
        )
        quiz_canvas.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=10
        )

        self.draw_bar_chart(
            quiz_canvas,
            [row["percentage"] for row in quizzes],
            "Quiz %"
        )

        table_card = self.card(self.page_container, "Assessment History")
        table_card.pack(
            fill="x",
            padx=25,
            pady=12
        )

        tree = ttk.Treeview(
            table_card,
            columns=(
                "date",
                "height",
                "weight",
                "bmi",
                "nutrition",
                "risk"
            ),
            show="headings",
            height=5
        )

        headings = {
            "date": "Date",
            "height": "Height",
            "weight": "Weight",
            "bmi": "BMI",
            "nutrition": "Screening Indicator",
            "risk": "Risk"
        }

        for col, heading in headings.items():
            tree.heading(col, text=heading)
            tree.column(col, anchor="center", width=120)

        for row in history:
            tree.insert(
                "",
                "end",
                values=(
                    row["assessment_date"],
                    f"{row['height']:.1f} cm",
                    f"{row['weight']:.1f} kg",
                    f"{row['bmi']:.1f}",
                    row["nutrition_category"],
                    row["risk_level"]
                )
            )

        tree.pack(
            fill="x",
            padx=15,
            pady=12
        )

    # --------------------------------------------------------
    # RECOMMENDATIONS
    # --------------------------------------------------------

    def student_recommendations(self):
        self.set_active_nav("recommendations")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Personalized General Recommendations",
            "Suggestions are generated from your latest screening answers."
        )

        latest = self.db.latest_assessment(self.current_student_id)

        card = self.card(self.page_container)
        card.pack(
            fill="both",
            expand=True,
            padx=70,
            pady=10
        )

        if not latest:
            tk.Label(
                card,
                text="Complete a Nutrition Assessment first to receive recommendations.",
                bg=CARD,
                fg=MUTED,
                font=(FONT, 12),
                pady=40
            ).pack()

            self.make_button(
                card,
                "OPEN ASSESSMENT",
                self.student_assessment,
                bg=GREEN
            ).pack(pady=(0, 30))

            return

        recommendations = []

        if latest["meal_frequency"] in ("0–1 meals/day", "1–2 meals/day"):
            recommendations.append(
                "🥗 Encourage regular, balanced meals rather than frequently skipping meals."
            )

        if latest["fruit_veg"] in ("Rarely", "1–2 servings/week"):
            recommendations.append(
                "🍎 Include a wider variety of fruits and vegetables in regular meals."
            )

        if latest["water_intake"] in ("Less than 3 glasses", "3–5 glasses"):
            recommendations.append(
                "💧 Pay attention to healthy hydration throughout the day."
            )

        if latest["breakfast"] == "Rarely":
            recommendations.append(
                "🌅 Try to make breakfast a regular part of your daily routine."
            )

        if latest["junk_food"] in ("4–6 times/week", "Daily"):
            recommendations.append(
                "🍽️ Reduce reliance on highly processed snack foods and aim for variety."
            )

        if latest["activity"] in ("Rarely", "1–2 days/week"):
            recommendations.append(
                "🏃 Include regular age-appropriate physical activity in your routine."
            )

        if latest["screening_questions"] == "Yes":
            recommendations.append(
                "👨‍👩‍👧 Discuss ongoing nutrition concerns with a parent/guardian and a qualified healthcare professional."
            )

        if latest["risk_level"] in ("ELEVATED RISK", "HIGH RISK"):
            recommendations.append(
                "🩺 Your screening responses suggest that discussing the result with a qualified healthcare professional would be sensible."
            )

        if not recommendations:
            recommendations.append(
                "🌱 Keep maintaining a varied, balanced eating pattern and healthy daily habits."
            )

        for recommendation in recommendations:
            box = tk.Frame(
                card,
                bg="#F7FBF9",
                highlightbackground=BORDER,
                highlightthickness=1
            )
            box.pack(
                fill="x",
                padx=20,
                pady=6
            )

            tk.Label(
                box,
                text=recommendation,
                bg="#F7FBF9",
                fg=TEXT,
                font=NORMAL_FONT,
                wraplength=900,
                justify="left",
                padx=15,
                pady=12
            ).pack(anchor="w")

        tk.Label(
            card,
            text=(
                "These recommendations are general educational guidance. "
                "They are not a diagnosis or a personalized medical treatment plan."
            ),
            bg="#FFF7E8",
            fg="#73531F",
            font=SMALL_FONT,
            wraplength=900,
            justify="left",
            padx=15,
            pady=12
        ).pack(
            fill="x",
            padx=20,
            pady=18
        )

    # --------------------------------------------------------
    # NUTRITION GUIDE
    # --------------------------------------------------------

    def nutrition_guide(self):
        self.set_active_nav("guide")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Nutrition Guide",
            "Simple student-friendly information."
        )

        outer = tk.Frame(self.page_container, bg=BG)
        outer.pack(fill="both", expand=True)

        canvas = tk.Canvas(
            outer,
            bg=BG,
            highlightthickness=0
        )
        scroll = ttk.Scrollbar(
            outer,
            orient="vertical",
            command=canvas.yview
        )

        content = tk.Frame(canvas, bg=BG)

        content.bind(
            "<Configure>",
            lambda e: canvas.configure(
                scrollregion=canvas.bbox("all")
            )
        )

        canvas.create_window(
            (0, 0),
            window=content,
            anchor="nw"
        )
        canvas.configure(yscrollcommand=scroll.set)

        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        guide = [
            (
                "What is Malnutrition?",
                "Malnutrition refers to inadequate, excessive or imbalanced nutrition. "
                "It can involve undernutrition as well as nutrition-related excesses or deficiencies."
            ),
            (
                "Types of Malnutrition",
                "Undernutrition, micronutrient deficiencies, and nutrition-related overweight or obesity "
                "are broad forms discussed in public-health education."
            ),
            (
                "Balanced Diet",
                "A balanced diet includes a variety of foods that provide carbohydrates, protein, fats, "
                "vitamins, minerals, fibre and water in suitable amounts."
            ),
            (
                "Macronutrients",
                "Carbohydrates, proteins and fats are macronutrients. They provide energy and support "
                "growth, repair and normal body functions."
            ),
            (
                "Micronutrients",
                "Vitamins and minerals are needed in smaller amounts but play important roles in normal growth "
                "and body function."
            ),
            (
                "Hydration",
                "Water supports many normal body processes. Hydration needs vary with age, activity, climate "
                "and other factors."
            ),
            (
                "Healthy Eating Habits",
                "Aim for variety, regular meals, fruits and vegetables, appropriate protein sources, "
                "whole grains where suitable, and sensible hydration. Avoid extreme diets."
            ),
            (
                "When to Seek Professional Help",
                "Persistent nutrition concerns, unexplained changes in weight or growth, ongoing symptoms, "
                "or concerns about eating should be discussed with a parent/guardian and qualified healthcare professional."
            )
        ]

        for title, text in guide:
            card = self.card(content, title)
            card.pack(
                fill="x",
                padx=70,
                pady=7
            )

            tk.Label(
                card,
                text=text,
                bg=CARD,
                fg=MUTED,
                font=NORMAL_FONT,
                wraplength=950,
                justify="left"
            ).pack(
                anchor="w",
                padx=18,
                pady=(0, 18)
            )

        self.make_button(
            content,
            "🌈 OPEN NUTRITION WHEEL",
            self.open_turtle_wheel,
            bg=TEAL
        ).pack(
            fill="x",
            padx=70,
            pady=20
        )

    def open_turtle_wheel(self):
        try:
            screen = turtle.Screen()
            screen.title("NUTRICARE - Nutrition Wheel")
            screen.setup(width=750, height=650)
            screen.bgcolor("#F4F8F6")

            t = turtle.Turtle()
            t.speed(0)
            t.hideturtle()

            sections = [
                ("Protein", TEAL),
                ("Carbohydrates", GREEN),
                ("Vitamins", ORANGE),
                ("Minerals", "#8A6BBE"),
                ("Healthy Fats", "#C87941"),
                ("Water", "#3D8FA3")
            ]

            radius = 180
            center_x = 0
            center_y = -30

            for i, (name, color) in enumerate(sections):
                t.penup()
                t.goto(center_x, center_y)
                t.setheading(90 + i * 60)
                t.pendown()
                t.fillcolor(color)
                t.begin_fill()

                t.forward(radius)
                t.left(120)
                t.forward(radius)
                t.left(120)
                t.forward(radius)

                t.end_fill()

            t.penup()
            t.goto(0, 220)
            t.write(
                "NUTRITION WHEEL",
                align="center",
                font=(FONT, 20, "bold")
            )

            positions = [
                (-220, 90),
                (0, 180),
                (220, 90),
                (200, -130),
                (0, -230),
                (-220, -130)
            ]

            for (name, _), (x, y) in zip(sections, positions):
                t.goto(x, y)
                t.write(
                    name,
                    align="center",
                    font=(FONT, 12, "bold")
                )

            t.goto(0, -285)
            t.write(
                "A variety of nutrients supports healthy growth and normal body functions.",
                align="center",
                font=(FONT, 10, "normal")
            )

            turtle.done()

        except turtle.Terminator:
            pass
        except Exception as exc:
            messagebox.showerror(
                "Visualization Error",
                f"The nutrition wheel could not be opened.\n\n{exc}"
            )

    # --------------------------------------------------------
    # PARENT DASHBOARD
    # --------------------------------------------------------

    def show_parent_dashboard(self):
        items = [
            ("dashboard", "🏠  Dashboard", self.parent_home),
            ("profile", "👤  Student Profile", self.parent_profile),
            ("progress", "📊  Nutrition Progress", self.parent_progress),
            ("quiz", "🧠  Quiz Results", self.parent_quiz),
            ("recommendations", "💡  Recommendations", self.parent_recommendations)
        ]

        self.build_dashboard_shell(
            "Parent Dashboard",
            f"Viewing nutrition information for {self.current_student['name']}",
            items,
            self.logout
        )

        self.parent_home()

    def parent_home(self):
        self.set_active_nav("dashboard")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Student Nutrition Overview",
            "Read-only family view."
        )

        latest = self.db.latest_assessment(self.current_student_id)
        quiz = self.db.latest_quiz(self.current_student_id)

        card = self.card(self.page_container)
        card.pack(
            fill="x",
            padx=70,
            pady=10
        )

        details = [
            ("Student", self.current_student["name"]),
            ("Student ID", self.current_student_id),
            ("Class", f"{self.current_student['class_name']} - {self.current_student['section']}"),
            ("Latest BMI", f"{latest['bmi']:.1f}" if latest else "Not assessed"),
            (
                "Screening Indicator",
                latest["nutrition_category"] if latest else "Not assessed"
            ),
            (
                "Risk Level",
                latest["risk_level"] if latest else "Not assessed"
            ),
            (
                "Latest Quiz",
                f"{quiz['percentage']:.0f}%"
                if quiz else "Not attempted"
            )
        ]

        for label, value in details:
            row = tk.Frame(card, bg=CARD)
            row.pack(fill="x", padx=20, pady=5)

            tk.Label(
                row,
                text=label,
                bg=CARD,
                fg=MUTED,
                font=SMALL_FONT
            ).pack(side="left")

            tk.Label(
                row,
                text=value,
                bg=CARD,
                fg=TEXT,
                font=BOLD_FONT
            ).pack(side="right")

        tk.Label(
            self.page_container,
            text=(
                "For students, BMI should be interpreted using age- and sex-specific references. "
                "The information shown here is an educational screening record, not a medical diagnosis."
            ),
            bg="#FFF7E8",
            fg="#73531F",
            font=SMALL_FONT,
            wraplength=900,
            justify="left",
            padx=15,
            pady=12
        ).pack(
            fill="x",
            padx=70,
            pady=10
        )

    def parent_profile(self):
        self.set_active_nav("profile")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Student Profile",
            "Registered student details."
        )

        card = self.card(self.page_container)
        card.pack(
            fill="x",
            padx=70,
            pady=10
        )

        fields = [
            ("Student ID", self.current_student["student_id"]),
            ("Name", self.current_student["name"]),
            ("Date of Birth", self.current_student["dob"]),
            ("Gender", self.current_student["gender"]),
            ("Class", self.current_student["class_name"]),
            ("Section", self.current_student["section"]),
            ("Roll Number", self.current_student["roll_number"]),
            ("Parent / Guardian", self.current_student["parent_name"]),
            ("Contact", self.current_student["parent_contact"])
        ]

        for i, (label, value) in enumerate(fields):
            row = tk.Frame(card, bg="#F8FBFA")
            row.pack(fill="x", padx=10, pady=5)

            tk.Label(
                row,
                text=label,
                bg="#F8FBFA",
                fg=MUTED,
                font=SMALL_FONT
            ).pack(side="left", padx=12, pady=9)

            tk.Label(
                row,
                text=value,
                bg="#F8FBFA",
                fg=TEXT,
                font=BOLD_FONT
            ).pack(side="right", padx=12, pady=9)

    def parent_progress(self):
        self.set_active_nav("progress")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Nutrition Progress",
            "Assessment trend for the selected student."
        )

        history = self.db.assessment_history(self.current_student_id)

        card = self.card(self.page_container, "BMI / Screening Trend")
        card.pack(
            fill="both",
            expand=True,
            padx=70,
            pady=10
        )

        canvas = tk.Canvas(
            card,
            bg=CARD,
            highlightthickness=0
        )
        canvas.pack(
            fill="both",
            expand=True,
            padx=15,
            pady=15
        )

        self.draw_line_chart(
            canvas,
            [row["bmi"] for row in history],
            "BMI"
        )

    def parent_quiz(self):
        self.set_active_nav("quiz")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Quiz Results",
            "Saved nutrition-awareness quiz results."
        )

        results = self.db.quiz_history(self.current_student_id)

        card = self.card(self.page_container)
        card.pack(
            fill="both",
            expand=True,
            padx=70,
            pady=10
        )

        if not results:
            tk.Label(
                card,
                text="No quiz results available.",
                bg=CARD,
                fg=MUTED,
                font=NORMAL_FONT
            ).pack(pady=40)
            return

        tree = ttk.Treeview(
            card,
            columns=("date", "score", "percent", "category"),
            show="headings"
        )

        for col, heading in [
            ("date", "Date"),
            ("score", "Score"),
            ("percent", "Percentage"),
            ("category", "Category")
        ]:
            tree.heading(col, text=heading)
            tree.column(col, anchor="center", width=180)

        for row in results:
            tree.insert(
                "",
                "end",
                values=(
                    row["quiz_date"],
                    f"{row['score']}/{row['total_questions']}",
                    f"{row['percentage']:.0f}%",
                    row["category"]
                )
            )

        tree.pack(
            fill="both",
            expand=True,
            padx=15,
            pady=15
        )

    def parent_recommendations(self):
        self.set_active_nav("recommendations")
        self.clear_page()

        self.section_title(
            self.page_container,
            "General Recommendations",
            "Educational guidance based on the latest screening."
        )

        latest = self.db.latest_assessment(self.current_student_id)

        card = self.card(self.page_container)
        card.pack(
            fill="both",
            expand=True,
            padx=70,
            pady=10
        )

        if not latest:
            tk.Label(
                card,
                text="No assessment has been completed yet.",
                bg=CARD,
                fg=MUTED,
                font=NORMAL_FONT
            ).pack(pady=40)
            return

        recommendations = []

        if latest["meal_frequency"] in ("0–1 meals/day", "1–2 meals/day"):
            recommendations.append("Encourage regular balanced meals.")
        if latest["fruit_veg"] in ("Rarely", "1–2 servings/week"):
            recommendations.append("Encourage a wider variety of fruits and vegetables.")
        if latest["water_intake"] in ("Less than 3 glasses", "3–5 glasses"):
            recommendations.append("Pay attention to healthy hydration.")
        if latest["breakfast"] == "Rarely":
            recommendations.append("Encourage a regular breakfast routine.")
        if latest["junk_food"] in ("4–6 times/week", "Daily"):
            recommendations.append("Aim for greater variety and moderation of highly processed snacks.")
        if latest["screening_questions"] == "Yes":
            recommendations.append(
                "Consider discussing ongoing concerns with a parent/guardian and qualified professional."
            )
        if not recommendations:
            recommendations.append("Continue maintaining varied and balanced eating habits.")

        for item in recommendations:
            tk.Label(
                card,
                text="• " + item,
                bg=CARD,
                fg=TEXT,
                font=NORMAL_FONT,
                anchor="w",
                wraplength=900,
                justify="left"
            ).pack(
                fill="x",
                padx=25,
                pady=8
            )

    # --------------------------------------------------------
    # ADMIN DASHBOARD
    # --------------------------------------------------------

    def show_admin_dashboard(self):
        items = [
            ("dashboard", "🏠  Dashboard", self.admin_home),
            ("students", "👨‍🎓  Students", self.admin_students),
            ("assessments", "📋  Assessments", self.admin_assessments),
            ("quiz", "🧠  Quiz Analytics", self.admin_quiz),
            ("reports", "📄  Reports", self.admin_reports),
            ("graphs", "📈  Graphs", self.admin_graphs),
            ("settings", "⚙  Settings", self.admin_settings)
        ]

        self.build_dashboard_shell(
            "Administrator Dashboard",
            f"{SCHOOL_NAME} • Administrative Control Centre",
            items,
            self.logout
        )

        self.admin_home()

    def admin_home(self):
        self.set_active_nav("dashboard")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Administrative Overview",
            "Live statistics calculated from the SQLite database."
        )

        stats = [
            ("👨‍🎓", "TOTAL STUDENTS", self.db.student_count(), TEAL),
            ("📋", "TOTAL ASSESSMENTS", self.db.assessment_count(), GREEN),
            ("⚖", "AVERAGE BMI", f"{self.db.average_bmi():.1f}", ORANGE),
            ("🧠", "AVERAGE QUIZ", f"{self.db.average_quiz():.0f}%", TEAL)
        ]

        frame = tk.Frame(self.page_container, bg=BG)
        frame.pack(fill="x", padx=25)

        for i, (icon, label, value, color) in enumerate(stats):
            frame.columnconfigure(i, weight=1)

            card = tk.Frame(
                frame,
                bg=CARD,
                highlightbackground=BORDER,
                highlightthickness=1
            )
            card.grid(
                row=0,
                column=i,
                sticky="nsew",
                padx=5
            )

            tk.Label(
                card,
                text=icon,
                bg=CARD,
                fg=color,
                font=(FONT, 26)
            ).pack(anchor="w", padx=18, pady=(15, 0))

            tk.Label(
                card,
                text=label,
                bg=CARD,
                fg=MUTED,
                font=SMALL_FONT
            ).pack(anchor="w", padx=18)

            tk.Label(
                card,
                text=str(value),
                bg=CARD,
                fg=TEXT,
                font=(FONT, 20, "bold")
            ).pack(anchor="w", padx=18, pady=(2, 15))

        lower = tk.Frame(self.page_container, bg=BG)
        lower.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=15
        )

        risk_card = self.card(lower, "Risk Distribution")
        risk_card.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(0, 8)
        )

        risk = self.db.risk_counts()

        for label in [
            "LOW RISK",
            "MODERATE RISK",
            "ELEVATED RISK",
            "HIGH RISK"
        ]:
            row = tk.Frame(risk_card, bg=CARD)
            row.pack(fill="x", padx=18, pady=7)

            tk.Label(
                row,
                text=f"{risk_symbol(label)} {label}",
                bg=CARD,
                fg=TEXT,
                font=BOLD_FONT
            ).pack(side="left")

            tk.Label(
                row,
                text=str(risk[label]),
                bg=CARD,
                fg=risk_color(label),
                font=(FONT, 12, "bold")
            ).pack(side="right")

        actions = self.card(lower, "Quick Actions")
        actions.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(8, 0)
        )

        self.make_button(
            actions,
            "👨‍🎓 MANAGE STUDENTS",
            self.admin_students,
            bg=TEAL
        ).pack(fill="x", padx=20, pady=(20, 7))

        self.make_button(
            actions,
            "📈 VIEW GRAPHS",
            self.admin_graphs,
            bg=GREEN
        ).pack(fill="x", padx=20, pady=7)

        self.make_button(
            actions,
            "🧪 LOAD DEMO DATA",
            self.load_demo_data,
            bg=ORANGE
        ).pack(fill="x", padx=20, pady=7)

        tk.Label(
            actions,
            text="Demo records are fictional and should not be treated as real student data.",
            bg=CARD,
            fg=MUTED,
            font=(FONT, 8),
            wraplength=300,
            justify="center"
        ).pack(pady=10)

    # --------------------------------------------------------
    # ADMIN STUDENTS
    # --------------------------------------------------------

    def admin_students(self):
        self.set_active_nav("students")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Student Management",
            "Search, view and manage registered student records."
        )

        toolbar = tk.Frame(
            self.page_container,
            bg=BG
        )
        toolbar.pack(
            fill="x",
            padx=25,
            pady=5
        )

        self.student_search = tk.StringVar()

        tk.Label(
            toolbar,
            text="Search:",
            bg=BG,
            fg=TEXT,
            font=BOLD_FONT
        ).pack(side="left")

        entry = tk.Entry(
            toolbar,
            textvariable=self.student_search,
            font=NORMAL_FONT,
            relief="solid",
            bd=1
        )
        entry.pack(
            side="left",
            fill="x",
            expand=True,
            padx=8,
            ipady=6
        )

        self.make_button(
            toolbar,
            "SEARCH",
            self.refresh_student_tree,
            bg=TEAL
        ).pack(side="left", padx=4)

        self.make_button(
            toolbar,
            "REFRESH",
            self.refresh_student_tree,
            bg="#71827D"
        ).pack(side="left", padx=4)

        self.make_button(
            toolbar,
            "LOAD DEMO DATA",
            self.load_demo_data,
            bg=ORANGE
        ).pack(side="left", padx=4)

        table_card = self.card(self.page_container)
        table_card.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=10
        )

        columns = (
            "id",
            "name",
            "class",
            "section",
            "gender",
            "bmi",
            "nutrition",
            "risk"
        )

        self.student_tree = ttk.Treeview(
            table_card,
            columns=columns,
            show="headings"
        )

        headings = {
            "id": "Student ID",
            "name": "Name",
            "class": "Class",
            "section": "Section",
            "gender": "Gender",
            "bmi": "Latest BMI",
            "nutrition": "Nutrition Status",
            "risk": "Risk Level"
        }

        widths = {
            "id": 135,
            "name": 170,
            "class": 70,
            "section": 70,
            "gender": 90,
            "bmi": 100,
            "nutrition": 170,
            "risk": 130
        }

        for col in columns:
            self.student_tree.heading(
                col,
                text=headings[col]
            )
            self.student_tree.column(
                col,
                width=widths[col],
                anchor="center"
            )

        self.student_tree.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=12
        )

        bottom = tk.Frame(table_card, bg=CARD)
        bottom.pack(fill="x", padx=12, pady=(0, 12))

        self.make_button(
            bottom,
            "VIEW DETAILS",
            self.admin_view_student,
            bg=TEAL
        ).pack(side="left", padx=4)

        self.make_button(
            bottom,
            "DELETE STUDENT",
            self.admin_delete_student,
            bg=RED
        ).pack(side="left", padx=4)

        self.refresh_student_tree()

    def refresh_student_tree(self):
        if not hasattr(self, "student_tree"):
            return

        for item in self.student_tree.get_children():
            self.student_tree.delete(item)

        students = self.db.all_students(
            self.student_search.get()
            if hasattr(self, "student_search")
            else ""
        )

        for student in students:
            latest = self.db.latest_assessment(student["student_id"])

            self.student_tree.insert(
                "",
                "end",
                iid=student["student_id"],
                values=(
                    student["student_id"],
                    student["name"],
                    student["class_name"],
                    student["section"],
                    student["gender"],
                    f"{latest['bmi']:.1f}" if latest else "—",
                    latest["nutrition_category"] if latest else "—",
                    latest["risk_level"] if latest else "—"
                )
            )

        if not students:
            self.student_tree.insert(
                "",
                "end",
                values=(
                    "",
                    "No student records available yet.",
                    "",
                    "",
                    "",
                    "",
                    "",
                    ""
                )
            )

    def get_selected_student_id(self):
        selected = self.student_tree.selection()

        if not selected:
            messagebox.showwarning(
                "Select Student",
                "Please select a student first."
            )
            return None

        return selected[0]

    def admin_view_student(self):
        sid = self.get_selected_student_id()
        if not sid:
            return

        student = self.db.get_student(sid)

        if student is None:
            messagebox.showerror(
                "Missing Record",
                "The selected student record could not be found."
            )
            return

        latest = self.db.latest_assessment(sid)
        quizzes = self.db.quiz_history(sid)

        win = tk.Toplevel(self.root)
        win.title(f"Student Details - {sid}")
        win.geometry("720x650")
        win.configure(bg=BG)

        tk.Label(
            win,
            text="Student Details",
            bg=BG,
            fg=TEXT,
            font=(FONT, 20, "bold")
        ).pack(anchor="w", padx=25, pady=(20, 2))

        tk.Label(
            win,
            text=sid,
            bg=BG,
            fg=TEAL,
            font=(FONT, 12, "bold")
        ).pack(anchor="w", padx=25)

        card = self.card(win)
        card.pack(
            fill="x",
            padx=25,
            pady=15
        )

        fields = [
            ("Name", student["name"]),
            ("DOB", student["dob"]),
            ("Gender", student["gender"]),
            ("Class", student["class_name"]),
            ("Section", student["section"]),
            ("Roll Number", student["roll_number"]),
            ("Parent", student["parent_name"]),
            ("Contact", student["parent_contact"])
        ]

        for label, value in fields:
            row = tk.Frame(card, bg=CARD)
            row.pack(fill="x", padx=15, pady=3)

            tk.Label(
                row,
                text=label,
                bg=CARD,
                fg=MUTED,
                font=SMALL_FONT
            ).pack(side="left")

            tk.Label(
                row,
                text=value,
                bg=CARD,
                fg=TEXT,
                font=BOLD_FONT
            ).pack(side="right")

        assessment = self.card(win, "Latest Assessment")
        assessment.pack(
            fill="x",
            padx=25,
            pady=5
        )

        if latest:
            text = (
                f"Date: {latest['assessment_date']}\n"
                f"Height: {latest['height']:.1f} cm    "
                f"Weight: {latest['weight']:.1f} kg\n"
                f"BMI: {latest['bmi']:.1f}\n"
                f"Nutrition Status: {latest['nutrition_category']}\n"
                f"Risk: {latest['risk_level']}"
            )
        else:
            text = "No assessment available."

        tk.Label(
            assessment,
            text=text,
            bg=CARD,
            fg=TEXT,
            font=NORMAL_FONT,
            justify="left"
        ).pack(
            anchor="w",
            padx=18,
            pady=15
        )

        quiz = self.card(win, "Quiz")
        quiz.pack(
            fill="x",
            padx=25,
            pady=5
        )

        if quizzes:
            latest_quiz = quizzes[-1]
            text = (
                f"Latest: {latest_quiz['percentage']:.0f}% "
                f"({latest_quiz['score']}/{latest_quiz['total_questions']})\n"
                f"Category: {latest_quiz['category']}"
            )
        else:
            text = "No quiz results."

        tk.Label(
            quiz,
            text=text,
            bg=CARD,
            fg=TEXT,
            font=NORMAL_FONT,
            justify="left"
        ).pack(
            anchor="w",
            padx=18,
            pady=15
        )

    def admin_delete_student(self):
        sid = self.get_selected_student_id()
        if not sid:
            return

        if not self.db.get_student(sid):
            messagebox.showerror(
                "Invalid Selection",
                "The selected student record does not exist."
            )
            return

        confirm = messagebox.askyesno(
            "Confirm Deletion",
            f"Delete student {sid} and all associated assessments and quiz results?"
        )

        if not confirm:
            return

        try:
            self.db.delete_student(sid)
        except sqlite3.Error as exc:
            messagebox.showerror(
                "Database Error",
                f"Student could not be deleted.\n\n{exc}"
            )
            return

        messagebox.showinfo(
            "Deleted",
            "Student record deleted successfully."
        )

        self.refresh_student_tree()

    # --------------------------------------------------------
    # ADMIN ASSESSMENTS
    # --------------------------------------------------------

    def admin_assessments(self):
        self.set_active_nav("assessments")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Assessment Records",
            "All saved screening assessments."
        )

        card = self.card(self.page_container)
        card.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=10
        )

        columns = (
            "id",
            "student",
            "name",
            "date",
            "height",
            "weight",
            "bmi",
            "nutrition",
            "risk"
        )

        tree = ttk.Treeview(
            card,
            columns=columns,
            show="headings"
        )

        headings = {
            "id": "ID",
            "student": "Student ID",
            "name": "Name",
            "date": "Date",
            "height": "Height",
            "weight": "Weight",
            "bmi": "BMI",
            "nutrition": "Nutrition",
            "risk": "Risk"
        }

        for col in columns:
            tree.heading(
                col,
                text=headings[col]
            )
            tree.column(
                col,
                width=105,
                anchor="center"
            )

        rows = self.db.all_assessments()

        for row in rows:
            tree.insert(
                "",
                "end",
                values=(
                    row["assessment_id"],
                    row["student_id"],
                    row["name"],
                    row["assessment_date"],
                    f"{row['height']:.1f}",
                    f"{row['weight']:.1f}",
                    f"{row['bmi']:.1f}",
                    row["nutrition_category"],
                    row["risk_level"]
                )
            )

        if not rows:
            tree.insert(
                "",
                "end",
                values=(
                    "",
                    "",
                    "No assessment records available.",
                    "",
                    "",
                    "",
                    "",
                    "",
                    ""
                )
            )

        tree.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=12
        )

    # --------------------------------------------------------
    # ADMIN QUIZ
    # --------------------------------------------------------

    def admin_quiz(self):
        self.set_active_nav("quiz")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Quiz Analytics",
            "Performance calculated from saved quiz results."
        )

        avg = self.db.average_quiz()

        card = self.card(self.page_container)
        card.pack(
            fill="x",
            padx=25,
            pady=10
        )

        tk.Label(
            card,
            text=f"{avg:.0f}%",
            bg=CARD,
            fg=TEAL,
            font=(FONT, 36, "bold")
        ).pack(pady=(20, 0))

        tk.Label(
            card,
            text="Average Quiz Score",
            bg=CARD,
            fg=MUTED,
            font=NORMAL_FONT
        ).pack(pady=(0, 20))

        chart_card = self.card(self.page_container, "Quiz Performance Distribution")
        chart_card.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=10
        )

        values = []

        conn = self.db.connect()
        try:
            rows = conn.execute(
                "SELECT percentage FROM quiz_results ORDER BY quiz_id"
            ).fetchall()
            values = [row["percentage"] for row in rows]
        finally:
            conn.close()

        canvas = tk.Canvas(
            chart_card,
            bg=CARD,
            highlightthickness=0
        )
        canvas.pack(
            fill="both",
            expand=True,
            padx=15,
            pady=15
        )

        self.draw_bar_chart(
            canvas,
            values,
            "Quiz %"
        )

    # --------------------------------------------------------
    # ADMIN GRAPHS
    # --------------------------------------------------------

    def admin_graphs(self):
        self.set_active_nav("graphs")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Analytics & Graphs",
            "All graphs use current SQLite database records."
        )

        top = tk.Frame(self.page_container, bg=BG)
        top.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=5
        )

        pie_card = self.card(top, "Nutrition Category Distribution")
        pie_card.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(0, 7)
        )

        pie_canvas = tk.Canvas(
            pie_card,
            bg=CARD,
            highlightthickness=0
        )
        pie_canvas.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=10
        )

        self.draw_pie_chart(
            pie_canvas,
            self.db.nutrition_counts()
        )

        risk_card = self.card(top, "Students by Risk Level")
        risk_card.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(7, 0)
        )

        risk_canvas = tk.Canvas(
            risk_card,
            bg=CARD,
            highlightthickness=0
        )
        risk_canvas.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=10
        )

        risk = self.db.risk_counts()

        self.draw_bar_labels_chart(
            risk_canvas,
            risk,
            "Students"
        )

        bottom = self.card(
            self.page_container,
            "Information"
        )
        bottom.pack(
            fill="x",
            padx=25,
            pady=10
        )

        tk.Label(
            bottom,
            text=(
                "Graphs are descriptive summaries of records stored in NUTRICARE. "
                "They should not be interpreted as clinical diagnosis or treatment decisions."
            ),
            bg=CARD,
            fg=MUTED,
            font=SMALL_FONT,
            wraplength=1000,
            justify="left"
        ).pack(
            anchor="w",
            padx=18,
            pady=14
        )

    # --------------------------------------------------------
    # ADMIN REPORTS
    # --------------------------------------------------------

    def admin_reports(self):
        self.set_active_nav("reports")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Reports",
            "Generate an in-app student assessment report."
        )

        card = self.card(self.page_container)
        card.pack(
            fill="x",
            padx=70,
            pady=10
        )

        students = self.db.all_students()

        tk.Label(
            card,
            text="Select Student",
            bg=CARD,
            fg=TEXT,
            font=BOLD_FONT
        ).pack(anchor="w", padx=20, pady=(18, 5))

        display_values = [
            f"{s['student_id']} — {s['name']}"
            for s in students
        ]

        self.report_student_var = tk.StringVar()

        combo = ttk.Combobox(
            card,
            textvariable=self.report_student_var,
            values=display_values,
            state="readonly",
            font=NORMAL_FONT
        )
        combo.pack(
            fill="x",
            padx=20,
            ipady=7
        )

        self.make_button(
            card,
            "GENERATE REPORT",
            self.generate_report,
            bg=TEAL
        ).pack(
            fill="x",
            padx=20,
            pady=18
        )

        if not students:
            tk.Label(
                card,
                text="No student records available yet.",
                bg=CARD,
                fg=MUTED,
                font=NORMAL_FONT
            ).pack(pady=(0, 18))

    def generate_report(self):
        selection = self.report_student_var.get()

        if not selection:
            messagebox.showwarning(
                "Select Student",
                "Please select a student."
            )
            return

        sid = selection.split(" — ")[0]
        student = self.db.get_student(sid)

        if student is None:
            messagebox.showerror(
                "Missing Record",
                "Student record could not be found."
            )
            return

        assessments = self.db.assessment_history(sid)
        quizzes = self.db.quiz_history(sid)
        latest = assessments[-1] if assessments else None
        latest_quiz = quizzes[-1] if quizzes else None

        lines = [
            "NUTRICARE",
            SCHOOL_NAME,
            "Measure. Understand. Improve.",
            "",
            "=" * 65,
            "STUDENT INFORMATION",
            "=" * 65,
            f"Student ID: {student['student_id']}",
            f"Name: {student['name']}",
            f"Date of Birth: {student['dob']}",
            f"Gender: {student['gender']}",
            f"Class: {student['class_name']}",
            f"Section: {student['section']}",
            f"Roll Number: {student['roll_number']}",
            f"Parent / Guardian: {student['parent_name']}",
            "",
            "=" * 65,
            "LATEST ASSESSMENT",
            "=" * 65
        ]

        if latest:
            lines.extend([
                f"Assessment Date: {latest['assessment_date']}",
                f"Height: {latest['height']:.1f} cm",
                f"Weight: {latest['weight']:.1f} kg",
                f"BMI Screening Value: {latest['bmi']:.1f}",
                f"Nutrition Screening Indicator: {latest['nutrition_category']}",
                f"Risk Level: {latest['risk_level']}",
                f"Notes: {latest['notes'] or 'None'}"
            ])
        else:
            lines.append("No assessment records available.")

        lines.extend([
            "",
            "=" * 65,
            "QUIZ PERFORMANCE",
            "=" * 65
        ])

        if latest_quiz:
            lines.extend([
                f"Latest Quiz Date: {latest_quiz['quiz_date']}",
                f"Score: {latest_quiz['score']} / {latest_quiz['total_questions']}",
                f"Percentage: {latest_quiz['percentage']:.0f}%",
                f"Category: {latest_quiz['category']}"
            ])
        else:
            lines.append("No quiz records available.")

        lines.extend([
            "",
            "=" * 65,
            "ASSESSMENT HISTORY",
            "=" * 65
        ])

        if assessments:
            for row in assessments:
                lines.append(
                    f"{row['assessment_date']} | BMI {row['bmi']:.1f} | "
                    f"{row['nutrition_category']} | {row['risk_level']}"
                )
        else:
            lines.append("No assessment history.")

        lines.extend([
            "",
            "=" * 65,
            "GENERAL RECOMMENDATIONS",
            "=" * 65
        ])

        if latest:
            if latest["meal_frequency"] in ("0–1 meals/day", "1–2 meals/day"):
                lines.append("• Encourage regular balanced meals.")
            if latest["fruit_veg"] in ("Rarely", "1–2 servings/week"):
                lines.append("• Encourage greater fruit and vegetable variety.")
            if latest["water_intake"] in ("Less than 3 glasses", "3–5 glasses"):
                lines.append("• Encourage healthy hydration.")
            if latest["junk_food"] in ("4–6 times/week", "Daily"):
                lines.append("• Encourage moderation and variety in snack choices.")
            if latest["risk_level"] in ("ELEVATED RISK", "HIGH RISK"):
                lines.append(
                    "• Discuss concerns with a parent/guardian and qualified healthcare professional."
                )

        lines.extend([
            "",
            "=" * 65,
            "IMPORTANT DISCLAIMER",
            "=" * 65,
            "This report is for educational screening purposes only.",
            "It is not a medical diagnosis.",
            "For children and adolescents, BMI interpretation requires",
            "age- and sex-specific growth references.",
            "Health concerns should be discussed with a qualified",
            "healthcare professional.",
            "",
            f"Generated by NUTRICARE on {today_string()}."
        ])

        report_text = "\n".join(lines)

        win = tk.Toplevel(self.root)
        win.title(f"NUTRICARE Report - {sid}")
        win.geometry("850x700")
        win.configure(bg=BG)

        text = tk.Text(
            win,
            font=("Consolas", 10),
            bg=WHITE,
            fg=TEXT,
            wrap="word",
            relief="solid",
            bd=1
        )
        text.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=(20, 10)
        )

        text.insert("1.0", report_text)
        text.config(state="disabled")

        button_frame = tk.Frame(win, bg=BG)
        button_frame.pack(fill="x", padx=20, pady=(0, 20))

        def save_report():
            safe_name = "".join(
                ch if ch.isalnum() or ch in "-_" else "_"
                for ch in sid
            )

            path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                f"NutriCare_Report_{safe_name}.txt"
            )

            try:
                with open(
                    path,
                    "w",
                    encoding="utf-8"
                ) as file:
                    file.write(report_text)

                messagebox.showinfo(
                    "Report Saved",
                    f"Report saved successfully:\n\n{path}",
                    parent=win
                )
            except OSError as exc:
                messagebox.showerror(
                    "Save Error",
                    f"Could not save report.\n\n{exc}",
                    parent=win
                )

        self.make_button(
            button_frame,
            "SAVE REPORT",
            save_report,
            bg=GREEN
        ).pack(
            side="left",
            fill="x",
            expand=True,
            padx=5
        )

        self.make_button(
            button_frame,
            "CLOSE",
            win.destroy,
            bg="#71827D"
        ).pack(
            side="left",
            fill="x",
            expand=True,
            padx=5
        )

    # --------------------------------------------------------
    # ADMIN SETTINGS
    # --------------------------------------------------------

    def admin_settings(self):
        self.set_active_nav("settings")
        self.clear_page()

        self.section_title(
            self.page_container,
            "Settings",
            "Application information and safe administrative actions."
        )

        card = self.card(self.page_container, "Database")
        card.pack(
            fill="x",
            padx=70,
            pady=10
        )

        tk.Label(
            card,
            text=f"SQLite database:\n{DB_FILE}",
            bg=CARD,
            fg=MUTED,
            font=SMALL_FONT,
            justify="left"
        ).pack(
            anchor="w",
            padx=20,
            pady=15
        )

        self.make_button(
            card,
            "LOAD DEMO DATA",
            self.load_demo_data,
            bg=ORANGE
        ).pack(
            fill="x",
            padx=20,
            pady=(0, 15)
        )

        info = self.card(self.page_container, "Application")
        info.pack(
            fill="x",
            padx=70,
            pady=10
        )

        text = (
            "NUTRICARE is a local educational screening and nutrition-awareness "
            "application developed for Himalaya Public Sr. Sec. School.\n\n"
            "No internet connection is required. Student passwords are stored "
            "as SHA-256 hashes rather than plain text."
        )

        tk.Label(
            info,
            text=text,
            bg=CARD,
            fg=MUTED,
            font=NORMAL_FONT,
            wraplength=900,
            justify="left"
        ).pack(
            anchor="w",
            padx=20,
            pady=18
        )

    def load_demo_data(self):
        try:
            count = self.db.load_demo_data()
        except sqlite3.Error as exc:
            messagebox.showerror(
                "Demo Data Error",
                f"Demo data could not be loaded.\n\n{exc}"
            )
            return

        messagebox.showinfo(
            "Demo Data",
            f"{count} fictional demo student(s) added.\n\n"
            "Demo password: Demo@123"
        )

        if self.current_role == "admin":
            self.admin_home()

    # --------------------------------------------------------
    # CHARTS
    # --------------------------------------------------------

    def draw_empty_chart(self, canvas, message):
        canvas.delete("all")

        width = max(canvas.winfo_width(), 450)
        height = max(canvas.winfo_height(), 280)

        canvas.create_text(
            width / 2,
            height / 2,
            text=message,
            fill=MUTED,
            font=(FONT, 11)
        )

    def draw_line_chart(self, canvas, values, label):
        canvas.delete("all")

        if not values:
            self.draw_empty_chart(
                canvas,
                "No data available yet."
            )
            return

        width = max(canvas.winfo_width(), 500)
        height = max(canvas.winfo_height(), 300)

        left = 60
        right = width - 30
        top = 35
        bottom = height - 50

        min_value = min(values)
        max_value = max(values)

        if math.isclose(min_value, max_value):
            min_value -= 1
            max_value += 1

        canvas.create_line(
            left,
            bottom,
            right,
            bottom,
            fill=BORDER
        )

        canvas.create_line(
            left,
            top,
            left,
            bottom,
            fill=BORDER
        )

        canvas.create_text(
            25,
            top,
            text=label,
            fill=MUTED,
            font=(FONT, 9, "bold")
        )

        points = []

        for i, value in enumerate(values):
            x = (
                left
                if len(values) == 1
                else left + (right - left) * i / (len(values) - 1)
            )

            y = bottom - (
                (value - min_value)
                / (max_value - min_value)
            ) * (bottom - top)

            points.append((x, y))

        if len(points) > 1:
            for a, b in zip(points, points[1:]):
                canvas.create_line(
                    a[0],
                    a[1],
                    b[0],
                    b[1],
                    fill=TEAL,
                    width=3,
                    smooth=True
                )

        for i, (x, y) in enumerate(points):
            canvas.create_oval(
                x - 5,
                y - 5,
                x + 5,
                y + 5,
                fill=GREEN,
                outline=""
            )

            canvas.create_text(
                x,
                y - 16,
                text=f"{values[i]:.1f}",
                fill=TEXT,
                font=(FONT, 8, "bold")
            )

    def draw_bar_chart(self, canvas, values, label):
        canvas.delete("all")

        if not values:
            self.draw_empty_chart(
                canvas,
                "No data available yet."
            )
            return

        width = max(canvas.winfo_width(), 500)
        height = max(canvas.winfo_height(), 300)

        left = 55
        right = width - 25
        top = 35
        bottom = height - 50

        maximum = max(max(values), 1)

        canvas.create_line(
            left,
            bottom,
            right,
            bottom,
            fill=BORDER
        )

        bar_width = max(
            15,
            (right - left) / len(values) * 0.55
        )

        usable = right - left

        for i, value in enumerate(values):
            x_center = left + usable * (
                (i + 0.5) / len(values)
            )

            bar_height = (
                value / maximum
            ) * (bottom - top)

            x1 = x_center - bar_width / 2
            x2 = x_center + bar_width / 2
            y1 = bottom - bar_height

            canvas.create_rectangle(
                x1,
                y1,
                x2,
                bottom,
                fill=TEAL,
                outline=""
            )

            canvas.create_text(
                x_center,
                y1 - 10,
                text=f"{value:.0f}",
                fill=TEXT,
                font=(FONT, 8, "bold")
            )

            canvas.create_text(
                x_center,
                bottom + 14,
                text=str(i + 1),
                fill=MUTED,
                font=(FONT, 8)
            )

        canvas.create_text(
            20,
            top,
            text=label,
            fill=MUTED,
            font=(FONT, 9, "bold")
        )

    def draw_bar_labels_chart(self, canvas, data, label):
        canvas.delete("all")

        total = sum(data.values())

        if total == 0:
            self.draw_empty_chart(
                canvas,
                "No risk data available yet."
            )
            return

        width = max(canvas.winfo_width(), 500)
        height = max(canvas.winfo_height(), 300)

        left = 90
        right = width - 30
        top = 30
        bottom = height - 50

        max_value = max(data.values())
        usable_height = bottom - top

        items = list(data.items())

        row_height = usable_height / max(len(items), 1)

        for i, (name, value) in enumerate(items):
            y = top + i * row_height + row_height / 2

            canvas.create_text(
                10,
                y,
                text=name.replace(" RISK", ""),
                anchor="w",
                fill=TEXT,
                font=(FONT, 8, "bold")
            )

            bar_width = (
                (value / max_value) * (right - left)
                if max_value
                else 0
            )

            canvas.create_rectangle(
                left,
                y - 12,
                left + bar_width,
                y + 12,
                fill=risk_color(name),
                outline=""
            )

            canvas.create_text(
                left + bar_width + 8,
                y,
                text=str(value),
                anchor="w",
                fill=TEXT,
                font=(FONT, 9, "bold")
            )

    def draw_pie_chart(self, canvas, data):
        canvas.delete("all")

        filtered = {
            k: v
            for k, v in data.items()
            if v > 0
        }

        total = sum(filtered.values())

        if total == 0:
            self.draw_empty_chart(
                canvas,
                "No nutrition category data available yet."
            )
            return

        width = max(canvas.winfo_width(), 500)
        height = max(canvas.winfo_height(), 300)

        cx = width * 0.38
        cy = height * 0.5
        radius = min(width, height) * 0.28

        colors = [
            TEAL,
            GREEN,
            ORANGE,
            "#8A6BBE",
            "#C87941"
        ]

        start = 0

        for i, (label, value) in enumerate(filtered.items()):
            extent = 360 * value / total

            canvas.create_arc(
                cx - radius,
                cy - radius,
                cx + radius,
                cy + radius,
                start=start,
                extent=extent,
                fill=colors[i % len(colors)],
                outline=WHITE,
                width=2
            )

            start += extent

        legend_x = width * 0.68
        legend_y = height * 0.28

        for i, (label, value) in enumerate(filtered.items()):
            y = legend_y + i * 35

            canvas.create_rectangle(
                legend_x,
                y,
                legend_x + 16,
                y + 16,
                fill=colors[i % len(colors)],
                outline=""
            )

            canvas.create_text(
                legend_x + 25,
                y + 8,
                text=f"{label}: {value}",
                anchor="w",
                fill=TEXT,
                font=(FONT, 9)
            )

    # --------------------------------------------------------
    # LOGOUT
    # --------------------------------------------------------

    def logout(self):
        self.current_role = None
        self.current_student_id = None
        self.current_student = None
        self.show_login()


# ============================================================
# MAIN
# ============================================================

def main():
    try:
        root = tk.Tk()
        app = NutriCareApp(root)
        root.mainloop()
    except sqlite3.Error as exc:
        try:
            messagebox.showerror(
                "NUTRICARE Database Error",
                str(exc)
            )
        except Exception:
            print("Database error:", exc)
    except tk.TclError as exc:
        try:
            messagebox.showerror(
                "NUTRICARE GUI Error",
                str(exc)
            )
        except Exception:
            print("GUI error:", exc)
    except Exception as exc:
        try:
            messagebox.showerror(
                "NUTRICARE Error",
                f"An unexpected error occurred:\n\n{exc}"
            )
        except Exception:
            print("Unexpected error:", exc)


if __name__ == "__main__":
    main()
