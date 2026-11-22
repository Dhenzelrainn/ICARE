from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from flask import Blueprint
teacher_bp = Blueprint('teacher', __name__)
from flask_login import login_required, current_user
from flask import abort
import os, json, re
from dotenv import load_dotenv
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
import calendar
import supabase
from supabase import create_client, Client
from flask import g
import httpx
import time
from datetime import datetime

load_dotenv()

def to_date(date_str):
    try:
        return datetime.fromisoformat(date_str.replace("Z", ""))
    except:
        return None

# -------------------------------
# FLASK CONFIG
# -------------------------------
app = Flask(__name__)
app.secret_key = 'your_secret_key'  # change to env var in production

# 🔐 Login Manager Setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@app.template_filter('datefmt')
def datefmt(value, fmt="%B %d, %Y"):
    """
    Safely format dates coming from Supabase.
    Handles strings like '2024-01-10', datetime objects,
    and returns them without raising Jinja errors.
    """
    if not value:
        return ""

    # Already a datetime?
    if isinstance(value, datetime):
        return value.strftime(fmt)

    # Convert from string
    try:
        dt = datetime.strptime(value[:10], "%Y-%m-%d")
        return dt.strftime(fmt)
    except:
        return value  # fallback

SUPABASE_URL = "https://gmptvmnzjumkpfysbslm.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImdtcHR2bW56anVta3BmeXNic2xtIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzcyMDQxMzYsImV4cCI6MjA5Mjc4MDEzNn0.I4o-rND2QeoSyga9o6CROb6RoSM_QXZL7b1NLBfoMj4"

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

supabase: Client = create_client(
    SUPABASE_URL,
    SUPABASE_KEY
)

# -------------------------------
# DATABASE CONFIG
# -------------------------------
basedir = os.path.abspath(os.path.dirname(__file__))

UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'reports')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

ADMIN_UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads', 'admin_profiles')
os.makedirs(ADMIN_UPLOAD_FOLDER, exist_ok=True)
app.config['ADMIN_UPLOAD_FOLDER'] = ADMIN_UPLOAD_FOLDER

STUDENT_UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads', 'student_profiles')
os.makedirs(STUDENT_UPLOAD_FOLDER, exist_ok=True)
app.config['STUDENT_UPLOAD_FOLDER'] = STUDENT_UPLOAD_FOLDER

ENROLL_UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads', 'enrollment_profiles')
os.makedirs(ENROLL_UPLOAD_FOLDER, exist_ok=True)
app.config['ENROLL_UPLOAD_FOLDER'] = ENROLL_UPLOAD_FOLDER

TEACHER_UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads', 'teacher_profiles')
os.makedirs(TEACHER_UPLOAD_FOLDER, exist_ok=True)
app.config["TEACHER_UPLOAD_FOLDER"] = os.path.join(app.root_path, "static/uploads/teacher_profiles")


login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'












# -------------------------------
# DATABASE INIT + STATIC SUPERADMIN
# -------------------------------
def init_superadmin():
    """Ensure a default SuperAdmin exists in Supabase."""
    # Check if SuperAdmin exists
    existing = supabase.table("users") \
    .select("*") \
    .eq("role", "SuperAdmin") \
    .execute()

    existing = existing.data[0] if existing.data else None


    if existing:
        print("⚠ SuperAdmin already exists.")
        return

    # Create SuperAdmin
    hashed_pw = generate_password_hash('superadmin123')

    res = supabase.table("users").insert({
        "first_name": "System",
        "middle_name": "",
        "surname": "Admin",
        "age": 30,
        "address": "N/A",
        "username": "superadmin",
        "password": hashed_pw,
        "role": "SuperAdmin"
    }).execute()

    print("✅ SuperAdmin created (username=superadmin  password=superadmin123)")



def init_sections():
    """Ensure default sections exist and safely link AdminStudent rows."""
    default_sections = ["A", "B"]

    # 1) Make sure default sections exist
    for name in default_sections:
        try:
            check_res = supabase.table("section") \
                .select("id") \
                .eq("name", name) \
                .execute()

            existing_sections = check_res.data or []

            if not existing_sections:
                supabase.table("section").insert({
                    "name": name
                }).execute()
                print(f"✅ Created section {name}")

        except Exception as e:
            print(f"⚠ Failed checking/creating section {name}: {e}")

    # 2) Fetch students without section_id
    try:
        students_res = supabase.table("admin_student") \
            .select("*") \
            .is_("section_id", None) \
            .execute()

        students = students_res.data or []

    except Exception as e:
        print(f"⚠ Failed loading admin_student rows: {e}")
        return

    if not students:
        print("✅ No AdminStudent rows need section linking.")
        return

    linked_count = 0

    # 3) Link each student to matching section
    for s in students:
        section_name = (s.get("section") or "").strip()

        if not section_name:
            continue

        try:
            # Use execute() instead of maybe_single() to avoid NoneType crashes
            sec_res = supabase.table("section") \
                .select("*") \
                .eq("name", section_name) \
                .execute()

            sections = sec_res.data or []

            # If section does not exist, create it
            if not sections:
                created_res = supabase.table("section").insert({
                    "name": section_name
                }).execute()

                sec = created_res.data[0] if created_res.data else None
            else:
                sec = sections[0]

            if not sec:
                continue

            supabase.table("admin_student").update({
                "section_id": sec["id"]
            }).eq("id", s["id"]).execute()

            linked_count += 1

        except Exception as e:
            print(f"⚠ Failed linking student id={s.get('id')} to section '{section_name}': {e}")

    print(f"✅ Linked {linked_count} AdminStudent rows to section_id.")




# -------------------------------
# HELPERS & DECORATORS
# -------------------------------
def superadmin_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get('role') != 'SuperAdmin':
            return "Unauthorized", 403
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        if session.get('role') != 'Admin':
            return "Unauthorized", 403
        return fn(*args, **kwargs)
    return wrapper

init_superadmin()
init_sections()

# -------------------------------
# AUTH: LOGIN / SIGNUP
# -------------------------------
from flask_login import login_user

@login_manager.user_loader
def load_user(user_id):

    # -------------------------
    # TRY LOADING TEACHER USER
    # -------------------------
    teacher_res = supabase.table("teachers") \
        .select("*") \
        .eq("id", user_id) \
        .maybe_single() \
        .execute()

    # Check response AND data exists
    if teacher_res and teacher_res.data:
        user = teacher_res.data
        user["_is_teacher"] = True
        return type("TeacherUser", (UserMixin,), user)()

    # -------------------------
    # TRY LOADING NORMAL USER
    # -------------------------
    user_res = supabase.table("users") \
        .select("*") \
        .eq("id", user_id) \
        .maybe_single() \
        .execute()

    if user_res and user_res.data:
        user = user_res.data
        user["_is_teacher"] = False
        return type("BaseUser", (UserMixin,), user)()

    # -------------------------
    # NO USER FOUND
    # -------------------------
    return None


@app.route('/', methods=['GET', 'POST'])
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password'].strip()

        # -------------------------------
        # 1) TEACHERS
        # -------------------------------
        teacher_res = (
            supabase.table("teachers")
            .select("*")
            .eq("username", username)
            .maybe_single()
            .execute()
        )

        teacher = teacher_res.data if teacher_res and teacher_res.data else None

        if teacher:
            stored_pw = teacher.get("password", "")

            # Validate password (accept hashed OR plain)
            if not (check_password_hash(stored_pw, password) or stored_pw == password):
                flash("Incorrect password", "danger")
                return redirect(url_for('login'))

            # Save session data
            session["user_id"] = teacher["id"]
            session["role"] = "Teacher"
            session["username"] = teacher.get("username")

            # ✅ IMPORTANT: tell Flask-Login the user is authenticated
            # we create a simple UserMixin object with the teacher data
            user_obj = type("TeacherUser", (UserMixin,), teacher)()
            login_user(user_obj)

            return redirect(url_for("teacherdashboard"))

        # -------------------------------
        # 2) ADMINS + SUPERADMINS (table: user)
        # -------------------------------
        admin_res = (
            supabase.table("users")
            .select("*")
            .eq("username", username)
            .maybe_single()
            .execute()
        )

        admin = admin_res.data if admin_res and admin_res.data else None

        if admin:
            stored_pw = admin.get("password", "")

            if not (stored_pw == password or check_password_hash(stored_pw, password)):
                flash("Incorrect password", "danger")
                return redirect(url_for('login'))

            session["user_id"] = admin["id"]
            session["role"] = admin["role"]
            session["username"] = admin.get("username")

            # ✅ Log in admin for @login_required
            user_obj = type("AdminUser", (UserMixin,), admin)()
            login_user(user_obj)

            if admin["role"] == "Admin":
                return redirect(url_for("admin_dashboard"))
            elif admin["role"] == "SuperAdmin":
                return redirect(url_for("super_admin_dashboard"))

        # -------------------------------
        # 3) STUDENTS (table: users)
        # -------------------------------
        student_res = (
            supabase.table("users")
            .select("*")
            .eq("username", username)
            .maybe_single()
            .execute()
        )

        student = student_res.data if student_res and student_res.data else None

        if student:
            stored_pw = student.get("password", "")

            if not (stored_pw == password or check_password_hash(stored_pw, password)):
                flash("Incorrect password", "danger")
                return redirect(url_for('login'))

            session["user_id"] = student["id"]
            session["role"] = "Student"
            session["username"] = student.get("username")

            # ✅ Log in student as well (for any future @login_required routes)
            user_obj = type("StudentUser", (UserMixin,), student)()
            login_user(user_obj)

            return redirect(url_for("Dashboard"))

        # -------------------------------
        # NOT FOUND
        # -------------------------------
        flash("Account not found.", "danger")
        return redirect(url_for('login'))

    return render_template("Login.html")


@app.post('/api/mobile-login')
def mobile_login():
    data = request.get_json(silent=True) or {}

    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()

    if not username or not password:
        return jsonify({
            "success": False,
            "message": "Username and password are required."
        }), 400

    try:
        # -------------------------------
        # 1) TEACHERS
        # -------------------------------
        teacher_res = (
            supabase.table("teachers")
            .select("*")
            .eq("username", username)
            .maybe_single()
            .execute()
        )

        teacher = teacher_res.data if teacher_res and teacher_res.data else None

        if teacher:
            stored_pw = teacher.get("password", "")

            if not (check_password_hash(stored_pw, password) or stored_pw == password):
                return jsonify({
                    "success": False,
                    "message": "Incorrect password."
                }), 401

            return jsonify({
                "success": True,
                "message": "Login successful.",
                "user": {
                    "id": teacher.get("id"),
                    "username": teacher.get("username"),
                    "first_name": teacher.get("first_name"),
                    "middle_name": teacher.get("middle_name"),
                    "surname": teacher.get("surname"),
                    "role": "Teacher"
                }
            }), 200

        # -------------------------------
        # 2) ADMINS, SUPERADMINS, STUDENTS
        # -------------------------------
        user_res = (
            supabase.table("users")
            .select("*")
            .eq("username", username)
            .maybe_single()
            .execute()
        )

        user = user_res.data if user_res and user_res.data else None

        if user:
            stored_pw = user.get("password", "")

            if not (stored_pw == password or check_password_hash(stored_pw, password)):
                return jsonify({
                    "success": False,
                    "message": "Incorrect password."
                }), 401

            return jsonify({
                "success": True,
                "message": "Login successful.",
                "user": {
                    "id": user.get("id"),
                    "username": user.get("username"),
                    "first_name": user.get("first_name"),
                    "middle_name": user.get("middle_name"),
                    "surname": user.get("surname"),
                    "role": user.get("role")
                }
            }), 200

        return jsonify({
            "success": False,
            "message": "Account not found."
        }), 404

    except Exception as e:
        print("Mobile login error:", e)
        return jsonify({
            "success": False,
            "message": "Server error. Please try again."
        }), 500

@app.post('/api/mobile/superadmin/admins/<int:uid>/archive')
def mobile_superadmin_archive_admin(uid):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") != "SuperAdmin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. SuperAdmin only."
        }), 403

    admin_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", uid)
        .maybe_single()
        .execute()
    )

    admin = admin_res.data if admin_res and admin_res.data else None

    if not admin:
        return jsonify({
            "success": False,
            "message": "Admin not found."
        }), 404

    if admin.get("role") != "Admin":
        return jsonify({
            "success": False,
            "message": "Only active admins can be archived."
        }), 400

    supabase.table("users").update({
        "role": "InactiveAdmin"
    }).eq("id", uid).execute()

    return jsonify({
        "success": True,
        "message": "Admin archived successfully."
    }), 200


@app.post('/api/mobile/superadmin/admins/<int:uid>/reset-password')
def mobile_superadmin_reset_admin_password(uid):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") != "SuperAdmin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. SuperAdmin only."
        }), 403

    admin_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", uid)
        .maybe_single()
        .execute()
    )

    admin = admin_res.data if admin_res and admin_res.data else None

    if not admin:
        return jsonify({
            "success": False,
            "message": "Admin not found."
        }), 404

    supabase.table("users").update({
        "password": generate_password_hash("password123")
    }).eq("id", uid).execute()

    return jsonify({
        "success": True,
        "message": "Password reset to password123."
    }), 200






@app.route('/logout')
def logout():
    logout_user()
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for("login"))


@app.route('/Dashboard')
def Dashboard():
    student_id = session.get('user_id')

    if not student_id:
        return redirect(url_for('login'))

    # -------------------------------
    # 1) Get student login account (users table)
    # -------------------------------
    student_user_res = supabase.table("users") \
        .select("*") \
        .eq("id", student_id) \
        .execute()

    student_user = student_user_res.data[0] if student_user_res.data else None

    if not student_user:
        flash("Student account not found.", "danger")
        return redirect(url_for('login'))

    # -------------------------------
    # 2) Load admin_student profile
    # -------------------------------
    admin_student_res = supabase.table("admin_student") \
        .select("*") \
        .eq("user_id", student_user["id"]) \
        .execute()

    admin_student = admin_student_res.data[0] if admin_student_res.data else None

    if not admin_student:
        flash("No student profile linked.", "danger")
        return redirect(url_for('login'))

    # -------------------------------
    # 3) Load enrollment record
    # -------------------------------
    student_details_res = supabase.table("enrollment") \
        .select("*") \
        .eq("id", admin_student["enrollment_id"]) \
        .execute()

    student_details = student_details_res.data[0] if student_details_res.data else None

    return render_template(
        "Dashboard.html",
        student=student_details,
        student_user=student_user
    )

def get_enrollment_id():
    uid = session.get("user_id")
    if not uid:
        return None

    student_res = supabase.table("admin_student") \
        .select("*") \
        .eq("user_id", uid) \
        .maybe_single() \
        .execute()

    if student_res.data:
        return student_res.data["enrollment_id"]

    return None

@app.route('/colors')
def colors_main():
    return render_template("GAMES/COLORS/colors.html")

@app.route('/colors/easycolors')
def easycolors():
    return render_template("GAMES/COLORS/easycolors.html")

@app.route('/colors/easy/1')
def colors_easy_round1():
    return render_template("GAMES/COLORS/easy_round1.html")

@app.route('/colors/easy/2')
def colors_easy_round2():
    return render_template("GAMES/COLORS/easy_round2.html")

@app.route('/colors/easy/3')
def colors_easy_round3():
    return render_template("GAMES/COLORS/easy_round3.html")

@app.route('/colors/mediumcolors')
def mediumcolors():
    return render_template("GAMES/COLORS/mediumcolors.html")

@app.route('/colors/medium_round1')
def medium_round1():
    return render_template("GAMES/COLORS/medium_round1.html")

@app.route('/colors/medium_round2')
def medium_round2():
    return render_template("GAMES/COLORS/medium_round2.html")

@app.route('/colors/medium_round3')
def medium_round3():
    return render_template("GAMES/COLORS/medium_round3.html")

@app.route('/colors/hardcolors')
def hardcolors():
    return render_template("GAMES/COLORS/hardcolors.html")

@app.route('/colors/hard_round1')
def hard_round1():
    return render_template("GAMES/COLORS/hard_round1.html")

@app.route('/colors/hard_round2')
def hard_round2():
    return render_template("GAMES/COLORS/hard_round2.html")

@app.route('/colors/hard_round3')
def hard_round3():
    return render_template("GAMES/COLORS/hard_round3.html")

@app.route('/colors/extremecolors')
def extremecolors():
    return render_template("GAMES/COLORS/extremecolors.html")

@app.route('/colors/extreme_round1')
def extreme_round1():
    return render_template("GAMES/COLORS/extreme_round1.html")

@app.route('/colors/extreme_round2')
def extreme_round2():
    return render_template("GAMES/COLORS/extreme_round2.html")

@app.route('/colors/extreme_round3')
def extreme_round3():
    return render_template("GAMES/COLORS/extreme_round3.html")

@app.route('/shapes')
def shapes_main():
    return render_template("GAMES/SHAPES/shapes.html")

@app.route('/shapes/easyshapes')
def easyshapes():
    return render_template("GAMES/SHAPES/easyshapes.html")

@app.route('/shapes/easyshapes_r1')
def easyshapes_r1():
    return render_template("GAMES/SHAPES/easyshapes_r1.html")

@app.route('/shapes/easyshapes_r2')
def easyshapes_r2():
    return render_template("GAMES/SHAPES/easyshapes_r2.html")

@app.route('/shapes/easyshapes_r3')
def easyshapes_r3():
    return render_template("GAMES/SHAPES/easyshapes_r3.html")

@app.route('/shapes/mediumshapes')
def mediumshapes():
    return render_template("GAMES/SHAPES/mediumshapes.html")

@app.route('/shapes/mediumshapes_r1')
def mediumshapes_r1():
    return render_template("GAMES/SHAPES/mediumshapes_r1.html")

@app.route('/shapes/mediumshapes_r2')
def mediumshapes_r2():
    return render_template("GAMES/SHAPES/mediumshapes_r2.html")

@app.route('/shapes/mediumshapes_r3')
def mediumshapes_r3():
    return render_template("GAMES/SHAPES/mediumshapes_r3.html")

@app.route('/shapes/hardshapes')
def hardshapes():
    return render_template("GAMES/SHAPES/hardshapes.html")

@app.route('/shapes/hardshapes_r1')
def hardshapes_r1():
    return render_template("GAMES/SHAPES/hardshapes_r1.html")

@app.route('/shapes/hardshapes_r2')
def hardshapes_r2():
    return render_template("GAMES/SHAPES/hardshapes_r2.html")

@app.route('/shapes/hardshapes_r3')
def hardshapes_r3():
    return render_template("GAMES/SHAPES/hardshapes_r3.html")\
    
@app.route('/shapes/extremeshapes')
def extremeshapes():
    return render_template("GAMES/SHAPES/extremeshapes.html")

@app.route('/shapes/extremeshapes_r1')
def extremeshapes_r1():
    return render_template("GAMES/SHAPES/extremeshapes_r1.html")

@app.route('/shapes/extremeshapes_r2')
def extremeshapes_r2():
    return render_template("GAMES/SHAPES/extremeshapes_r2.html")

@app.route('/shapes/extremeshapes_r3')
def extremeshapes_r3():
    return render_template("GAMES/SHAPES/extremeshapes_r3.html")

@app.route('/letters')
def letters_main():
    return render_template("GAMES/LETTERS/letters.html")

@app.route('/letters/easyletters')
def easyletters():
    return render_template("GAMES/LETTERS/easyletters.html")

@app.route('/letters/easyletters_r1')
def easyletters_r1():
    return render_template("GAMES/LETTERS/easyletters_r1.html")

@app.route('/letters/easyletters_r2')
def easyletters_r2():
    return render_template("GAMES/LETTERS/easyletters_r2.html")

@app.route('/letters/easyletters_r3')
def easyletters_r3():
    return render_template("GAMES/LETTERS/easyletters_r3.html")

@app.route('/letters/mediumletters')
def mediumletters():
    return render_template("GAMES/LETTERS/mediumletters.html")

@app.route('/letters/mediumletters_r1')
def mediumletters_r1():
    return render_template("GAMES/LETTERS/mediumletters_r1.html")

@app.route('/letters/mediumletters_r2')
def mediumletters_r2():
    return render_template("GAMES/LETTERS/mediumletters_r2.html")

@app.route('/letters/mediumletters_r3')
def mediumletters_r3():
    return render_template("GAMES/LETTERS/mediumletters_r3.html")

@app.route('/letters/hardletters')
def hardletters():
    return render_template("GAMES/LETTERS/hardletters.html")

@app.route('/letters/hardletters_r1')
def hardletters_r1():
    return render_template("GAMES/LETTERS/hardletters_r1.html")

@app.route('/letters/hardletters_r2')
def hardletters_r2():
    return render_template("GAMES/LETTERS/hardletters_r2.html")

@app.route('/letters/hardletters_r3')
def hardletters_r3():
    return render_template("GAMES/LETTERS/hardletters_r3.html")

@app.route('/letters/extremeletters')
def extremeletters():
    return render_template("GAMES/LETTERS/extremeletters.html")

@app.route('/letters/extremeletters_r1')
def extremeletters_r1():
    return render_template("GAMES/LETTERS/extremeletters_r1.html")

@app.route('/letters/extremeletters_r2')
def extremeletters_r2():
    return render_template("GAMES/LETTERS/extremeletters_r2.html")

@app.route('/letters/extremeletters_r3')
def extremeletters_r3():
    return render_template("GAMES/LETTERS/extremeletters_r3.html")

@app.route('/animals')
def animals_main():
    return render_template("GAMES/ANIMALS/animals.html")

@app.route('/fruitsveg')
def fruitsveg_main():
    return render_template("GAMES/FRUITSVEG/fruitsveg.html")

@app.route('/daysmonths')
def daysmonths_main():
    return render_template("GAMES/DAYS&MONTHS/daysmonths.html")

@app.route('/weather')
def weather_main():
    return render_template("GAMES/WEATHER/weather.html")

@app.route('/opposites')
def opposites_main():
    return render_template("GAMES/OPPOSITES/opposites.html")

@app.route('/numbers')
def numbers_main():
    return render_template("GAMES/NUMBERS/numbers.html")

@app.route('/bodyparts')
def bodyparts_main():
    return render_template("GAMES/BODYPARTS/bodyparts.html")




# -------------------------------
# ADMIN PAGE
# -------------------------------
@app.route('/admin_dashboard')
def admin_dashboard():
    admin_id = session.get('user_id')
    if not admin_id:
        return redirect(url_for('login'))

    admin_user = supabase.table("users") \
        .select("*") \
        .eq("id", admin_id) \
        .single() \
        .execute().data

    detail_res = supabase.table("admin_details") \
        .select("*") \
        .eq("user_id", admin_id) \
        .maybe_single() \
        .execute()

    admin_details = detail_res.data if detail_res and detail_res.data else {}

    total_teachers = supabase.table("teachers") \
        .select("id", count="exact") \
        .execute().count

    total_students = supabase.table("admin_student") \
        .select("id", count="exact") \
        .execute().count

    total_activities = supabase.table("activity") \
        .select("id", count="exact") \
        .execute().count

    return render_template(
        'ADMIN/admin_dashboard.html',
        admin=admin_user,
        details=admin_details,
        total_teachers=total_teachers,
        total_students=total_students,
        total_activities=total_activities
    )


@app.route('/admin/profile')
@admin_required
def admin_profile():
    admin_id = session.get('user_id')

    admin_user = supabase.table("users") \
        .select("*") \
        .eq("id", admin_id) \
        .single() \
        .execute().data

    detail_res = supabase.table("admin_details") \
        .select("*") \
        .eq("user_id", admin_id) \
        .maybe_single() \
        .execute()

    admin_details = detail_res.data if detail_res and detail_res.data else {}

    return render_template(
        'ADMIN/admin_profile.html',
        admin=admin_user,
        details=admin_details
    )



# ================================================
# ADMIN EDIT PROFILE (FIXED VERSION)
# ================================================
@app.route('/admin/edit_profile', methods=['GET', 'POST'])
@login_required
def admin_edit_profile():

    # Only Admin-like roles can edit profile
    if session.get("role") not in ["Admin", "SuperAdmin", "Administrator"]:
        return redirect(url_for("admin_dashboard"))

    admin_id = session.get("user_id")

    # Load admin data
    admin_user_res = supabase.table("users").select("*").eq("id", admin_id).single().execute()
    admin_user = admin_user_res.data or {}

    admin_details_res = supabase.table("admin_details").select("*").eq("user_id", admin_id).single().execute()
    admin_details = admin_details_res.data or {}

    if request.method == "POST":

        # ------------------------------------------
        # Prevent username duplication
        # ------------------------------------------
        new_username = request.form.get("username", "").strip()

        if new_username:
            existing = supabase.table("users").select("id").eq("username", new_username).neq("id", admin_id).execute().data
            if existing:
                flash("Username already exists. Choose another one.", "warning")
                return redirect(url_for("admin_edit_profile"))

        # ------------------------------------------
        # Update User table
        # ------------------------------------------
        supabase.table("users").update({
            "first_name": request.form.get("first_name"),
            "middle_name": request.form.get("middle_name"),
            "surname": request.form.get("surname"),
            "username": new_username
        }).eq("id", admin_id).execute()

        # ------------------------------------------
        # Profile image upload
        # ------------------------------------------
        profile_file = request.files.get("profile_image")
        new_filename = admin_details.get("profile_image")

        if profile_file and profile_file.filename.strip():
            raw_name = secure_filename(profile_file.filename)
            new_filename = f"{admin_user.get('first_name','').lower()}_{admin_user.get('surname','').lower()}_{raw_name}"

            save_path = os.path.join(app.config["ADMIN_UPLOAD_FOLDER"], new_filename)
            profile_file.save(save_path)

        # ------------------------------------------
        # Birthdate formatting
        # ------------------------------------------
        birth_raw = request.form.get("birth_date", "")
        birth_iso = None

        if birth_raw:
            try:
                birth_iso = datetime.strptime(birth_raw, "%Y-%m-%d").date().isoformat()
            except:
                birth_iso = None

        # ------------------------------------------
        # Update admin_details table
        # ------------------------------------------
        supabase.table("admin_details").update({
            "mobile": request.form.get("mobile"),
            "gender": request.form.get("gender"),
            "birth_date": birth_iso,
            "age": request.form.get("age"),
            "street": request.form.get("street"),
            "barangay": request.form.get("barangay"),
            "profile_image": new_filename
        }).eq("user_id", admin_id).execute()

        flash("Profile updated successfully!", "success")
        return redirect(url_for("admin_profile"))

    return render_template(
        "ADMIN/admin_edit_profile.html",
        admin=admin_user,
        details=admin_details
    )


@app.context_processor
def inject_admin_sidebar_data():
    if session.get("role") != "Admin":
        return {}

    admin_id = session.get("user_id")
    if not admin_id:
        return {}

    # CACHE to prevent multiple Supabase calls per request
    if not hasattr(g, "admin_sidebar_cache"):
        g.admin_sidebar_cache = {}

        user_res = supabase.table("users") \
            .select("*") \
            .eq("id", admin_id) \
            .single() \
            .execute()

        details_res = supabase.table("admin_details") \
            .select("*") \
            .eq("user_id", admin_id) \
            .maybe_single() \
            .execute()

        g.admin_sidebar_cache['admin'] = user_res.data if user_res else {}
        g.admin_sidebar_cache['details'] = details_res.data if details_res and details_res.data else {}

    return g.admin_sidebar_cache








@app.route('/admin_base')
def admin_base():
    return render_template('ADMIN/admin_base.html')

@app.route('/admin_students_accounts')
def admin_students_accounts():
    if session.get("role") != "Admin":
        return "Unauthorized", 403

    show_all = request.args.get("show") == "all"
    search_query = request.args.get("search", "").strip().lower()

    # ✔ FIX: use "users" (correct student accounts table)
    users_res = supabase.table("users") \
        .select("*") \
        .eq("role", "Student") \
        .order("created_at", desc=True) \
        .execute()

    users = users_res.data or []
    results = []

    for user in users:

        admin_student = supabase.table("admin_student") \
            .select("*") \
            .eq("user_id", user["id"]) \
            .maybe_single() \
            .execute().data

        if not admin_student:
            continue

        if not show_all and not user.get("is_active", True):
            continue

        full_name = f"{user['first_name']} {user['surname']}".lower()
        if search_query and search_query not in full_name:
            continue

        results.append(user)

    return render_template(
        "ADMIN/admin_students_accounts.html",
        student_accounts=results,
        show_all=show_all,
        search_query=search_query
    )








@app.route('/admin/archive_student/<int:id>', methods=['POST'])
def archive_student(id):
    if session.get("role") != "Admin":
        return "Unauthorized", 403

    supabase.table("admin_student").update({
        "status": "Archived",
        "archived_at": datetime.utcnow().isoformat()
    }).eq("id", id).execute()

    flash("Student archived.", "info")
    return redirect(url_for("admin_students"))


@app.route('/admin/archived_students')
def admin_archived_students():
    if session.get("role") != "Admin":
        return "Unauthorized", 403

    students = supabase.table("admin_student").select("*").eq("status", "Archived").execute().data

    return render_template("ADMIN/admin_archived_students.html", students=students)

@app.route('/admin/restore_student/<int:id>', methods=['POST'])
def restore_student(id):
    supabase.table("admin_student").update({"status": "Active"}).eq("id", id).execute()
    flash("Student restored.", "success")
    return redirect(url_for("admin_archived_students"))

@app.route('/delete_student_permanent/<int:id>', methods=['POST'])
def delete_student_permanent(id):
    supabase.table("admin_student").delete().eq("id", id).execute()
    flash("Student permanently deleted.", "danger")
    return redirect(url_for("admin_archived_students"))

@app.route('/admin_enrollment')
def admin_enrollment():
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    search_query = request.args.get('search', '').strip().lower()
    status_filter = request.args.get('status', '').strip()

    # Base: get all enrollments
    response = supabase.table("enrollment") \
        .select("*") \
        .order("date_applied", desc=True) \
        .execute()

    enrollments = response.data or []

    filtered = []

    for e in enrollments:
        full_name = f"{e.get('first_name','')} {e.get('middle_name','')} {e.get('last_name','')}".lower()

        if search_query and search_query not in full_name:
            continue

        if status_filter and e.get("status") != status_filter:
            continue

        filtered.append(e)

    return render_template(
        "ADMIN/admin_enrollment.html",
        enrollments=filtered,
        search_query=search_query,
        status_filter=status_filter
    )





from random import randint
from werkzeug.security import generate_password_hash

@app.post('/approve_enrollment/<int:id>')
def approve_enrollment(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    # 1) Fetch enrollment
    enrollment_res = supabase.table("enrollment") \
        .select("*") \
        .eq("id", id) \
        .single() \
        .execute()

    enrollment = enrollment_res.data
    if not enrollment:
        flash("Enrollment not found.", "danger")
        return redirect(url_for("admin_enrollment"))

    # 2) Block if already processed
    if enrollment["status"] != "Pending":
        flash(f"Cannot approve. Enrollment already {enrollment['status']}.", "warning")
        return redirect(url_for("admin_enrollment"))

    # 3) Mark as approved
    supabase.table("enrollment").update({
        "status": "Approved"
    }).eq("id", id).execute()

    # 4) Check if student already exists
    existing_student_res = supabase.table("admin_student") \
        .select("*") \
        .eq("enrollment_id", id) \
        .maybe_single() \
        .execute()

    existing_student = existing_student_res.data if existing_student_res and existing_student_res.data else None
    user_id = None

    # 5) Create user account if missing
    if not existing_student:

        base = (enrollment["first_name"] or "student").lower().replace(" ", "")
        username = f"{base}{randint(1000,9999)}"

        # ensure username is unique
        check = supabase.table("users").select("id").eq("username", username).execute()
        while check.data:
            username = f"{base}{randint(1000,9999)}"
            check = supabase.table("users").select("id").eq("username", username).execute()

        hashed_password = generate_password_hash("password123")

        new_user_res = supabase.table("users").insert({
            "first_name": enrollment["first_name"],
            "middle_name": enrollment.get("middle_name"),
            "surname": enrollment["last_name"],
            "age": enrollment.get("age"),
            "username": username,
            "password": hashed_password,
            "role": "Student",
            "is_active": True
        }).execute()

        user_id = new_user_res.data[0]["id"]

    else:
        # verify referenced user still exists
        check_user = supabase.table("users") \
            .select("id") \
            .eq("id", existing_student["user_id"]) \
            .maybe_single() \
            .execute()

        if check_user and check_user.data:
            user_id = existing_student["user_id"]
        else:
            existing_student = None  # recreate student record

    # 6) Load or create sections A and B
    def get_sec(name):
        res = supabase.table("section").select("*").eq("name", name).maybe_single().execute()
        if res and res.data:
            return res.data
        return supabase.table("section").insert({"name": name}).execute().data[0]

    sec_a = get_sec("A")
    sec_b = get_sec("B")

    # 7) FIXED — correct student counting (Supabase Python uses data length)
    count_a = len(
        supabase.table("admin_student")
        .select("id")
        .eq("section_id", sec_a["id"])
        .execute()
        .data or []
    )

    count_b = len(
        supabase.table("admin_student")
        .select("id")
        .eq("section_id", sec_b["id"])
        .execute()
        .data or []
    )

    # 8) Balanced assignment (NOT random)
    section_target = sec_a if count_a <= count_b else sec_b

    # 9) Insert or update admin_student
    if not existing_student:
        supabase.table("admin_student").insert({
            "first_name": enrollment["first_name"],
            "last_name": enrollment["last_name"],
            "age": enrollment.get("age"),
            "gender": enrollment.get("gender"),
            "enrollment_id": id,
            "user_id": user_id,
            "section": section_target["name"],
            "section_id": section_target["id"],
            "status": "Active"
        }).execute()

    else:
        supabase.table("admin_student").update({
            "section": section_target["name"],
            "section_id": section_target["id"],
            "status": "Active"
        }).eq("enrollment_id", id).execute()

    flash("Enrollment approved successfully!", "success")
    return redirect(url_for("admin_enrollment"))









@app.post('/reject_enrollment/<int:id>')
def reject_enrollment(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    # Fetch enrollment
    enroll_res = supabase.table("enrollment") \
        .select("*") \
        .eq("id", id) \
        .single() \
        .execute()

    enroll = enroll_res.data

    if not enroll:
        flash("Enrollment not found.", "danger")
        return redirect(url_for("admin_enrollment"))

    # BLOCK if already processed
    if enroll["status"] != "Pending":
        flash(f"Cannot reject. Enrollment already {enroll['status']}.", "warning")
        return redirect(url_for("admin_enrollment"))

    # UPDATE STATUS
    supabase.table("enrollment").update({
        "status": "Rejected"
    }).eq("id", id).execute()

    flash("Enrollment rejected.", "danger")
    return redirect(url_for("admin_enrollment"))



@app.route('/delete_enrollment/<int:id>', methods=['POST'])
def delete_enrollment(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    supabase.table("enrollment").delete().eq("id", id).execute()

    flash("Enrollment permanently deleted.", "success")
    return redirect(url_for("admin_enrollment"))

@app.route('/admin/add-enrollment', methods=['GET', 'POST'])
def admin_add_enrollment():
    if request.method == 'POST':

        # --- extract fields ---
        data = {
            "first_name": request.form.get("first_name"),
            "middle_name": request.form.get("middle_name"),
            "last_name": request.form.get("last_name"),
            "nickname": request.form.get("nickname"),
            "birthday": request.form.get("birthday"),
            "age": request.form.get("age"),
            "gender": request.form.get("gender"),
            "street": request.form.get("street"),
            "barangay": request.form.get("barangay"),

            "mother_first_name": request.form.get("mother_first_name"),
            "mother_middle_name": request.form.get("mother_middle_name"),
            "mother_last_name": request.form.get("mother_last_name"),
            "mother_occupation": request.form.get("mother_occupation"),
            "mother_contact": request.form.get("mother_contact"),
            "mother_street": request.form.get("mother_street"),
            "mother_barangay": request.form.get("mother_barangay"),
            "mother_education": request.form.get("mother_education"),
            "mother_school": request.form.get("mother_school"),
            "mother_year_graduated": request.form.get("mother_year_graduated"),

            "father_first_name": request.form.get("father_first_name"),
            "father_middle_name": request.form.get("father_middle_name"),
            "father_last_name": request.form.get("father_last_name"),
            "father_occupation": request.form.get("father_occupation"),
            "father_contact": request.form.get("father_contact"),
            "father_street": request.form.get("father_street"),
            "father_barangay": request.form.get("father_barangay"),
            "father_education": request.form.get("father_education"),
            "father_school": request.form.get("father_school"),
            "father_year_graduated": request.form.get("father_year_graduated"),

            "guardian_first_name": request.form.get("guardian_first_name"),
            "guardian_middle_name": request.form.get("guardian_middle_name"),
            "guardian_last_name": request.form.get("guardian_last_name"),
            "guardian_occupation": request.form.get("guardian_occupation"),
            "guardian_contact": request.form.get("guardian_contact"),
            "guardian_street": request.form.get("guardian_street"),
            "guardian_barangay": request.form.get("guardian_barangay"),

            "status": "Pending"
        }

        # --- handle image upload ---
        file = request.files.get("profile_image")
        filename = None
        if file and file.filename != "":
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['ENROLL_UPLOAD_FOLDER'], filename))
            data["profile_image"] = filename

        # Insert into Supabase
        supabase.table("enrollment").insert(data).execute()

        flash("Enrollment Submitted Successfully!", "success")
        return redirect(url_for('admin_enrollment'))

    return render_template("ADMIN/admin_add_enrollment.html")














@app.route('/admin_students')
def admin_students():
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    search_query = request.args.get('search', '').strip().lower()

    # Fetch all active students (not graduated, not archived)
    res = supabase.table("admin_student") \
        .select("*") \
        .neq("status", "Graduated") \
        .neq("status", "Archived") \
        .execute()

    students = res.data or []

    # Filter by search
    if search_query:
        students = [
            s for s in students
            if search_query in f"{s['first_name']} {s['last_name']}".lower()
        ]

    return render_template(
        'ADMIN/admin_students.html',
        students=students,
        view='active',
        search_query=search_query
    )




@app.route('/admin_graduated_students')
def admin_graduated_students():
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    search_query = request.args.get('search', '').strip().lower()

    res = supabase.table("admin_student") \
        .select("*") \
        .eq("status", "Graduated") \
        .execute()

    students = res.data or []

    if search_query:
     students = [
        s for s in students
        if search_query in f"{s['first_name']} {s['last_name']}".lower()
    ]


    return render_template(
        'ADMIN/admin_students.html',
        students=students,
        view='graduated',
        search_query=search_query
    )



@app.route('/mark_student_graduated/<int:id>', methods=['POST'])
def mark_student_graduated(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    supabase.table("admin_student").update({
        "status": "Graduated",
        "graduated_at": datetime.utcnow().isoformat()
    }).eq("id", id).execute()

    flash("Student marked as Graduated.", "success")
    return redirect(url_for('admin_students'))


@app.route('/admin/delete_graduated_student/<int:id>', methods=['POST'])
def delete_graduated_student(id):
    # Get student first
    res = supabase.table("admin_student").select("*").eq("id", id).single().execute()
    student = res.data

    if not student:
        return "Invalid operation", 400

    if student["status"] != "Graduated":
        return "Invalid operation", 400

    # Delete linked enrollment
    if student.get("enrollment_id"):
        supabase.table("enrollment").delete().eq("id", student["enrollment_id"]).execute()

    # Delete admin student record
    supabase.table("admin_student").delete().eq("id", id).execute()

    flash("Graduated student deleted.", "success")
    return redirect(url_for('admin_graduated_students'))




@app.route('/admin/view_enrollment/<int:id>')
def view_enrollment(id):
    res = supabase.table("enrollment").select("*").eq("id", id).single().execute()
    enroll = res.data

    if not enroll:
        flash("Enrollment not found", "danger")
        return redirect(url_for('admin_enrollment'))

    return render_template('ADMIN/admin_view_enrollment.html', enroll=enroll)


@app.route('/admin_activities')
def admin_activities():
    return render_template('ADMIN/admin_activities.html')

@app.route('/admin_teachers')
def admin_teachers():
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    search_query = request.args.get('search', '').strip().lower()

    # Fetch active teachers (status != Archived)
    res = supabase.table("teachers") \
        .select("*") \
        .neq("status", "Archived") \
        .order("created_at", desc=True) \
        .execute()

    teachers = res.data or []

    # Search by full name
    if search_query:
        teachers = [
            t for t in teachers
            if search_query in f"{t['first_name']} {t['surname']}".lower()
        ]

    return render_template(
        'ADMIN/admin_teachers.html',
        teachers=teachers,
        search_query=search_query
    )




@app.route('/admin/reports')
@admin_required
def admin_reports():
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    # Load all reports
    reports_res = supabase.table("reports").select("*").order("submitted_at", desc=True).execute()
    reports = reports_res.data or []

    final_reports = []

    for r in reports:
        # Load teacher info
        teacher = None
        if r.get("teacher_id"):
            t_res = supabase.table("teachers").select("*").eq("id", r["teacher_id"]).maybe_single().execute()
            teacher = t_res.data if t_res and t_res.data else None

        # Load student info
        student = None
        if r.get("student_id"):
            s_res = supabase.table("admin_student").select("*").eq("id", r["student_id"]).maybe_single().execute()
            student = s_res.data if s_res and s_res.data else None

        final_reports.append({
            **r,
            "teacher": teacher,
            "student": student
        })

    return render_template("ADMIN/admin_reports.html", reports=final_reports)




@app.route('/add_teacher_admin')
def add_teacher_admin():
    return render_template('ADMIN/add_teacher_admin.html')

@app.route('/api/barangays')
def get_barangays():
    try:
        json_path = os.path.join(app.static_folder, 'data', 'barangays.json')
        with open(json_path) as f:
            data = json.load(f)
            barangays = data.get('Pila', [])  # Extract the list under "Pila"
        return jsonify(barangays)
    except Exception as e:
        print("Error loading barangays.json:", e)
        return jsonify({"error": str(e)}), 500

# -------------------------
# SAVE TEACHER (FULL FIXED)
# -------------------------
@app.route('/save_teacher', methods=['POST'])
def save_teacher():
    if session.get("role") != "Admin":
        return "Unauthorized", 403

    # -----------------------------
    # SAFELY GET FORM FIELDS
    # -----------------------------
    first_name      = request.form.get("first_name")
    middle_name     = request.form.get("middle_name")
    surname         = request.form.get("surname")
    age             = request.form.get("age")
    birth_date_raw  = request.form.get("birth_date")
    gender          = request.form.get("gender")
    mobile_number   = request.form.get("mobile_number")
    email           = request.form.get("email")
    username        = request.form.get("username")
    password        = request.form.get("password")
    barangay        = request.form.get("barangay")
    street_address  = request.form.get("street_address")

    # -----------------------------
    # PARSE BIRTHDATE
    # -----------------------------
    try:
        birth_date = datetime.strptime(birth_date_raw, "%Y-%m-%d").date()
    except:
        flash("Invalid birth date!", "danger")
        return redirect(url_for("admin_teacher_manage"))

    hashed_password = generate_password_hash(password)

    # -----------------------------
    # HANDLE PROFILE PICTURE UPLOAD
    # -----------------------------
    uploaded_file = request.files.get("profile_picture")   # <--- MATCHES form input name!
    profile_filename = None

    if uploaded_file and uploaded_file.filename.strip() != "":
        # Secure and save filename
        filename = secure_filename(uploaded_file.filename)

        save_path = os.path.join(
            current_app.root_path,
            "static/uploads/teacher_profiles",
            filename
        )

        uploaded_file.save(save_path)

        # Important on Windows: ensure file write finishes
        import time
        time.sleep(0.05)

        profile_filename = filename

    # -----------------------------
    # AUTO SECTION ASSIGNMENT
    # -----------------------------
    def get_or_create_section(name):
        res = supabase.table("section").select("*").eq("name", name).maybe_single().execute()
        if res.data:
            return res.data
        return supabase.table("section").insert({"name": name}).execute().data[0]

    sec_a = get_or_create_section("A")
    sec_b = get_or_create_section("B")

    count_a = supabase.table("teachers").select("id", count="exact").eq("section_id", sec_a["id"]).execute().count
    count_b = supabase.table("teachers").select("id", count="exact").eq("section_id", sec_b["id"]).execute().count

    section_target = sec_a if count_a <= count_b else sec_b

    # -----------------------------
    # INSERT NEW TEACHER RECORD
    # -----------------------------
    new_teacher = {
        "first_name": first_name,
        "middle_name": middle_name,
        "surname": surname,
        "age": age,
        "birth_date": birth_date_raw,
        "gender": gender,
        "mobile_number": mobile_number,
        "email": email,
        "username": username,
        "password": hashed_password,
        "plain_password": password,
        "barangay": barangay,
        "street_address": street_address,
        "status": "Active",
        "position": "Teacher",
        "section_id": section_target["id"],
    }

    if profile_filename:
        new_teacher["profile_image"] = profile_filename   # <--- EXACT DB column

    supabase.table("teachers").insert(new_teacher).execute()

    flash("Teacher added successfully!", "success")
    return redirect(url_for("admin_teachers"))







@app.route("/view_teacher/<int:id>")
def view_teacher(id):
    teacher_res = supabase.table("teachers").select("*").eq("id", id).single().execute()
    teacher = teacher_res.data

    # Convert string to date safely
    try:
        teacher["birth_date"] = datetime.strptime(teacher["birth_date"], "%Y-%m-%d")
    except:
        teacher["birth_date"] = None  # fallback

    return render_template("ADMIN/view_teacher.html", teacher=teacher)


@app.route('/edit_teacher/<int:id>', methods=['GET', 'POST'])
def edit_teacher(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    # Fetch teacher
    teacher_res = supabase.table("teachers").select("*").eq("id", id).single().execute()
    teacher = teacher_res.data

    if not teacher:
        flash("Teacher not found", "danger")
        return redirect(url_for('admin_teachers'))

    # ------------------------------------
    # PROCESS FORM SUBMISSION
    # ------------------------------------
    if request.method == 'POST':

        updated = {
            "first_name": request.form.get('first_name'),
            "middle_name": request.form.get('middle_name'),
            "surname": request.form.get('surname'),
            "age": int(request.form.get('age', teacher["age"])),
            "birth_date": request.form.get('birth_date'),
            "gender": request.form.get('gender'),
            "mobile_number": request.form.get('mobile_number'),
            "email": request.form.get('email'),
            "username": request.form.get('username'),
            "barangay": request.form.get('barangay'),
            "street_address": request.form.get('street_address'),
        }

        # ------------------------------------
        # HANDLE PROFILE IMAGE UPLOAD
        # ------------------------------------
        file = request.files.get("profile_image")

        if file and file.filename.strip():
            filename = secure_filename(file.filename)

            # Correct upload path
            upload_folder = os.path.join(current_app.root_path, "static/uploads/teacher_profiles")

            # Ensure folder exists
            os.makedirs(upload_folder, exist_ok=True)

            save_path = os.path.join(upload_folder, filename)
            file.save(save_path)

            # Save filename to DB
            updated["profile_image"] = filename
        else:
            # Keep old photo
            updated["profile_image"] = teacher.get("profile_image")

        # ------------------------------------
        # SAVE TO SUPABASE
        # ------------------------------------
        supabase.table("teachers").update(updated).eq("id", id).execute()

        flash("Teacher updated successfully!", "success")
        return redirect(url_for('admin_teachers'))

    return render_template("ADMIN/edit_teacher.html", teacher=teacher)





@app.route('/delete_teacher/<int:id>')
def delete_teacher(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    supabase.table("teachers").delete().eq("id", id).execute()
    flash("Teacher deleted successfully.", "success")
    return redirect(url_for('admin_teachers'))


@app.route('/archive_teacher/<int:id>')
def archive_teacher(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    supabase.table("teachers").update({"status": "Archived"}).eq("id", id).execute()

    flash("Teacher archived successfully.", "warning")
    return redirect(url_for('admin_teachers'))


@app.route('/admin/archived_teachers')
def admin_archived_teachers():
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    search_query = request.args.get("search", "").strip().lower()

    res = supabase.table("teachers") \
        .select("*") \
        .eq("status", "Archived") \
        .order("created_at", desc=True) \
        .execute()

    teachers = res.data or []

    if search_query:
        teachers = [
            t for t in teachers
            if search_query in f"{t['first_name']} {t['surname']}".lower()
        ]

    return render_template(
        "ADMIN/admin_archived_teachers.html",
        teachers=teachers,
        search_query=search_query
    )


@app.route('/restore_teacher/<int:id>')
def restore_teacher(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    supabase.table("teachers").update({"status": "Active"}).eq("id", id).execute()

    flash("Teacher restored successfully.", "success")
    return redirect(url_for('admin_archived_teachers'))


@app.route('/delete_teacher_permanent/<int:id>')
def delete_teacher_permanent(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    supabase.table("teachers").delete().eq("id", id).execute()

    flash("Teacher permanently deleted.", "danger")
    return redirect(url_for('admin_archived_teachers'))





@app.route('/submit_report', methods=['GET', 'POST'])
@login_required
def submit_report():
    if session.get('role') != 'Teacher':
        return "Unauthorized", 403

    teacher_id = current_user.id

    if request.method == 'POST':
        student_id = request.form.get('student_id')
        report_type = request.form.get('report_type')
        content = request.form.get('content')
        uploaded_file = request.files.get("report_file")

        file_path = None

        # Save uploaded file
        if uploaded_file and uploaded_file.filename.strip():
            filename = secure_filename(uploaded_file.filename)
            timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
            unique_filename = f"{teacher_id}_{student_id}_{timestamp}_{filename}"

            save_dir = os.path.join(app.root_path, "static", "reports")
            os.makedirs(save_dir, exist_ok=True)

            abs_path = os.path.join(save_dir, unique_filename)
            uploaded_file.save(abs_path)

            file_path = f"reports/{unique_filename}"

        # Validate fields
        if not student_id or not report_type:
            flash("Please select a student and specify a report type.", "warning")
            return redirect(url_for('submit_report'))

        if not content and not file_path:
            flash("Please write a report or upload a file.", "danger")
            return redirect(url_for('submit_report'))

        # Save to reports table
        supabase.table("reports").insert({
            "teacher_id": teacher_id,
            "student_id": int(student_id),
            "activity_name": report_type,
            "report_type": report_type,
            "content": content if content else None,
            "file_path": file_path,
            "submitted_at": datetime.utcnow().isoformat()
        }).execute()

        flash("Report submitted successfully!", "success")
        return redirect(url_for('submit_report'))

    # ========================================================
    # FIX: SHOW ALL STUDENTS EXCEPT GRADUATED
    # ========================================================
    students_res = supabase.table("admin_student") \
        .select("*") \
        .neq("status", "Graduated") \
        .execute()

    students = students_res.data or []

    # Correct template for Teacher panel
    return render_template(
        'TEACHER/teacher_Reports.html',
        students=students
    )




@app.route('/delete_report/<int:report_id>', methods=['POST'])
def delete_report(report_id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    supabase.table("reports").delete().eq("id", report_id).execute()

    flash("Report deleted successfully!", "success")
    return redirect(url_for('admin_reports'))



# ================================
# EDIT STUDENT ACCOUNT - SHOW FORM
# ================================

@app.route('/edit_student_account/<int:id>', methods=['GET', 'POST'])
def edit_student_account(id):

    # Fetch the user from "users" table
    res = supabase.table("users").select("*").eq("id", id).maybe_single().execute()
    user = res.data

    if not user:
        flash("User account not found!", "danger")
        return redirect(url_for('admin_students_accounts'))

    # PROCESS UPDATE SUBMISSION
    if request.method == "POST":
        new_username = request.form.get("username")
        new_password = request.form.get("password")

        # CHECK IF USERNAME ALREADY EXISTS
        dup = supabase.table("users") \
            .select("id") \
            .eq("username", new_username) \
            .neq("id", id) \
            .execute()

        if dup.data:
            flash("Username already taken! Choose another one.", "danger")
            return redirect(url_for('edit_student_account', id=id))

        update_data = {
            "username": new_username
        }

        # Only update password if provided
        if new_password.strip():
            update_data["password"] = generate_password_hash(new_password)

        supabase.table("users").update(update_data).eq("id", id).execute()

        flash("Student account updated successfully!", "success")
        return redirect(url_for("admin_students_accounts"))

    # RENDER FORM
    return render_template(
        "ADMIN/edit_student_account.html",
        user=user
    )




@app.route('/update_student_account/<int:id>', methods=['POST'])
def update_student_account(id):

    new_username = request.form.get("username")
    new_password = request.form.get("password")

    # Prevent duplicate usernames
    dup = supabase.table("users") \
        .select("id") \
        .eq("username", new_username) \
        .neq("id", id) \
        .execute()

    if dup.data:
        flash("Username already exists.", "danger")
        return redirect(url_for("edit_student_account", id=id))

    update_data = {
        "username": new_username
    }

    # Update password only if provided
    if new_password.strip():
        update_data["password"] = generate_password_hash(new_password)

    # FIX: correct table
    supabase.table("users").update(update_data).eq("id", id).execute()

    flash("Student account updated successfully!", "success")
    return redirect(url_for('admin_students_accounts'))






#  Deactivate Student Account
@app.route('/deactivate_student_account/<int:id>')
def deactivate_student_account(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    supabase.table("users").update({"is_active": False}).eq("id", id).execute()
    supabase.table("admin_student").update({"status": "Inactive"}).eq("user_id", id).execute()

    flash("Student account deactivated.", "warning")
    return redirect(url_for('admin_students_accounts'))






#  Activate Student Account
@app.route('/activate_student_account/<int:id>')
def activate_student_account(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    supabase.table("users").update({"is_active": True}).eq("id", id).execute()
    supabase.table("admin_student").update({"status": "Active"}).eq("user_id", id).execute()

    flash("Student account activated.", "success")
    return redirect(url_for('admin_students_accounts'))






@app.route('/delete_student_account/<int:id>', methods=['POST'])
def delete_student_account(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    try:
        # Get AdminStudent record
        admin_res = supabase.table("admin_student").select("*").eq("user_id", id).maybe_single().execute()
        admin_student = admin_res.data

        if admin_student:
            student_admin_id = admin_student["id"]

            # Delete attendance
            supabase.table("attendance").delete().eq("student_id", student_admin_id).execute()

            # Delete reports
            supabase.table("reports").delete().eq("student_id", student_admin_id).execute()

            # Delete activities (old students table, if used)
            supabase.table("activity").delete().eq("student_id", student_admin_id).execute()

            # Delete linked enrollment
            if admin_student.get("enrollment_id"):
                supabase.table("enrollment").delete().eq("id", admin_student["enrollment_id"]).execute()

            # Delete admin_student record
            supabase.table("admin_student").delete().eq("id", student_admin_id).execute()

        # Delete user account
        supabase.table("users").delete().eq("id", id).execute()

        flash("Student account and all linked records deleted successfully!", "success")

    except Exception as e:
        flash(f"Error deleting student: {str(e)}", "danger")

    return redirect(url_for('admin_students_accounts'))



@app.route('/view_admin_student/<int:id>')
def view_admin_student(id):
    if session.get('role') != 'Admin':
        return "Unauthorized", 403

    res_student = supabase.table("admin_student").select("*").eq("id", id).single().execute()
    student = res_student.data

    if not student:
        flash("Student not found", "danger")
        return redirect(url_for('admin_students'))

    res_enroll = supabase.table("enrollment").select("*").eq("id", student["enrollment_id"]).single().execute()
    enrollment = res_enroll.data

    return render_template('ADMIN/view_admin_student.html', student=student, enrollment=enrollment)


@app.route('/view_student/<int:id>')
def view_student(id):
    res = supabase.table("admin_student").select("*").eq("id", id).single().execute()
    student = res.data

    return render_template('ADMIN/view_student.html', student=student)


@app.route('/admin/students/assign-section/<int:id>', methods=['POST'])
def assign_section(id):
    section_name = request.form.get("section")

    if not section_name:
        flash("Please select a section.", "warning")
        return redirect(url_for('admin_students'))

    # Update section text ONLY
    supabase.table("admin_student").update({"section": section_name}).eq("id", id).execute()

    flash("Section assigned successfully!", "success")
    return redirect(url_for('admin_students'))

@app.route('/teacherdashboard')
def teacherdashboard():
    if session.get('role') != 'Teacher':
        return "Unauthorized", 403

    teacher_id = session.get('user_id')
    if not teacher_id:
        return redirect(url_for('login'))

    # 🔹 Load teacher record (may profile_image, name, username, etc.)
    teacher_res = supabase.table("teachers") \
        .select("*") \
        .eq("id", teacher_id) \
        .single() \
        .execute()
    teacher = teacher_res.data

    # 🔹 Count ALL active (non-graduated) students
    total_students = supabase.table("admin_student") \
        .select("id", count="exact") \
        .neq("status", "Graduated") \
        .execute().count

    # 🔹 Reports created by this teacher
    total_reports = supabase.table("reports") \
        .select("id", count="exact") \
        .eq("teacher_id", teacher_id) \
        .execute().count

    # 🔹 Activities created by this teacher (gamit username)
    total_activities = supabase.table("activity") \
        .select("id", count="exact") \
        .eq("created_by", teacher["username"]) \
        .execute().count

    return render_template(
        "TEACHER/teacherDashboard.html",
        teacher=teacher,
        total_students=total_students,
        total_reports=total_reports,
        total_activities=total_activities
    )



@app.route('/teacher/attendance/calendar', methods=['GET'])
def teacher_attendance_calendar():
    if session.get('role') != 'Teacher':
        return redirect(url_for('login'))

    current_month = int(request.args.get("month", datetime.today().month))
    current_year = int(request.args.get("year", datetime.today().year))

    cal = calendar.Calendar(firstweekday=6)
    days = [
        datetime(current_year, current_month, day)
        for day in cal.itermonthdays(current_year, current_month)
        if day != 0
    ]

    month_name = datetime(current_year, current_month, 1).strftime("%B")

    return render_template(
        "TEACHER/teacher_attendance_calendar.html",
        days=days,
        month=month_name,
        current_month=current_month,
        year=current_year
    )

@app.route('/teacher/attendance/<string:selected_date>', methods=['GET', 'POST'])
def teacher_attendance_date(selected_date):
    if session.get('role') != 'Teacher':
        return redirect(url_for('login'))

    # Try to parse date (for template + safety)
    try:
        date_obj = datetime.strptime(selected_date, "%Y-%m-%d")
    except ValueError:
        flash("Invalid date format.", "danger")
        return redirect(url_for('teacher_attendance_calendar'))

    # Load ACTIVE (non-graduated) students
    students_res = supabase.table("admin_student") \
        .select("*") \
        .neq("status", "Graduated") \
        .execute()

    students = students_res.data or []

    # Get teacher info safely
    teacher_res = supabase.table("teachers") \
        .select("*") \
        .eq("id", session.get("user_id")) \
        .maybe_single() \
        .execute()

    teacher = teacher_res.data if teacher_res and teacher_res.data else None
    recorded_by_name = ""
    if teacher:
        recorded_by_name = f"{teacher.get('first_name','')} {teacher.get('surname','')}".strip()

    # -------------------------
    #  SAVE ATTENDANCE (POST)
    # -------------------------
    if request.method == 'POST':
        for student in students:
            status = request.form.get(f"attendance_{student['id']}")

            if not status:
                continue

            # Check for existing attendance record (SAFE)
            existing_res = supabase.table("attendance") \
                .select("*") \
                .eq("student_id", student["id"]) \
                .eq("date", selected_date) \
                .maybe_single() \
                .execute()

            existing = existing_res.data if (existing_res and existing_res.data) else None

            if existing:
                # UPDATE existing record
                supabase.table("attendance").update({
                    "status": status,
                    "recorded_by": recorded_by_name
                }).eq("id", existing["id"]).execute()
            else:
                # INSERT new attendance record
                supabase.table("attendance").insert({
                    "student_id": student["id"],
                    "date": selected_date,
                    "status": status,
                    "recorded_by": recorded_by_name
                }).execute()

        flash("Attendance saved!", "success")
        return redirect(url_for('teacher_attendance_date', selected_date=selected_date))

    # -------------------------
    #  LOAD SAVED ATTENDANCE
    # -------------------------
    attendance_res = supabase.table("attendance") \
        .select("*, student:admin_student(first_name, last_name)") \
        .eq("date", selected_date) \
        .execute()

    saved_attendance = attendance_res.data or []

    return render_template(
        "TEACHER/teacher_attendance_date.html",
        students=students,
        saved_attendance=saved_attendance,
        date=date_obj
    )





@app.route('/teacher/students')
@login_required
def teacher_Students():
    if session.get('role') != 'Teacher':
        return "Unauthorized", 403

    # Filters
    section = request.args.get('section', '').strip()
    search = request.args.get('search', '').strip().lower()

    # Load admin_student (REAL status comes from here)
    admin_students_res = supabase.table("admin_student").select("*").execute()
    admin_students = admin_students_res.data or []

    # Tabs
    active_students = []
    graduated_students = []
    archived_students = []

    for s in admin_students:

        # Load corresponding enrollment record
        enroll_res = (
            supabase.table("enrollment")
            .select("*")
            .eq("id", s.get("enrollment_id"))
            .maybe_single()
            .execute()
        )
        enroll = enroll_res.data if enroll_res and enroll_res.data else None

        # Skip if broken link
        if not enroll:
            continue

        # Search filter
        full_name = f"{enroll.get('first_name', '')} {enroll.get('last_name', '')}".lower()
        if search and search not in full_name:
            continue

        # Section filter
        if section and s.get("section") != section:
            continue

        # Build unified data
        base_data = {
            "id": s.get("id"),
            "gender": s.get("gender", ""),
            "section": s.get("section", ""),
            "status": s.get("status", ""),
            "enrolled_at": s.get("enrolled_at"),
            "graduated_at": s.get("graduated_at"),
            "enrollment": enroll,
        }

        # FIXED STATUS CLASSIFICATION
        if s.get("status") == "Graduated":
            graduated_students.append(base_data)
        elif s.get("status") == "Active":
            active_students.append(base_data)
        elif s.get("status") == "Archived":
            archived_students.append(base_data)

    # Load sections for filter dropdown
    sections = sorted({s.get("section") for s in admin_students if s.get("section")})

    return render_template(
        "TEACHER/teacher_Students.html",
        active_students=active_students,
        graduated_students=graduated_students,
        archived_students=archived_students,
        sections=sections,
        selected_section=section,
        search_query=search,
    )


@app.route('/teacher/view_student/<int:id>')
def teacher_view_student(id):
    if session.get('role') != 'Teacher':
        return "Unauthorized", 403

    res_student = supabase.table("admin_student").select("*").eq("id", id).single().execute()
    student = res_student.data

    res_enroll = supabase.table("enrollment").select("*").eq("id", student["enrollment_id"]).single().execute()
    enroll = res_enroll.data

    return render_template('TEACHER/teacher_view_student.html', enroll=enroll)


@app.route('/teacher_Progress', methods=['GET'])
def teacher_Progress():
    if session.get('role') != 'Teacher':
        return "Unauthorized", 403

    # Load all APPROVED students
    students_res = supabase.table("enrollment") \
        .select("*") \
        .eq("status", "Approved") \
        .execute()

    students = students_res.data or []

    # Loop to calculate progress for each student automatically
    for student in students:
        sid = student["id"]

        # Fetch all game scores for this student
        scores_res = supabase.table("game_scores") \
            .select("*") \
            .eq("student_id", sid) \
            .execute()

        scores = scores_res.data or []

        if scores:
            total_score = sum([s["score"] for s in scores])
            total_max = sum([s["max_score"] for s in scores])

            percentage = round((total_score / total_max) * 100, 2) if total_max > 0 else 0
        else:
            percentage = 0

        # Save automatically to enrollment table
        supabase.table("enrollment") \
            .update({"progress": percentage}) \
            .eq("id", sid) \
            .execute()

        # Add to template data
        student["progress"] = percentage

    return render_template("TEACHER/teacher_Progress.html", students=students)




@app.route('/save_score', methods=['POST'])
def save_score():
    data = request.json

    student_id = data.get("student_id")
    game_name = data.get("game_name")
    score = data.get("score")
    max_score = data.get("max_score")

    # Validate required fields
    if not student_id or not game_name:
        return {"status": "error", "message": "Missing required fields"}, 400

    # Prepare insert data
    insert_data = {
        "student_id": student_id,
        "game_name": game_name,
        "score": score,
        "max_score": max_score,
    }

    # Safe retry loop (up to 3 attempts)
    for attempt in range(3):
        try:
            print(f"[Supabase] Attempt {attempt+1} saving score...")

            # Make request with timeout
            response = supabase.table("game_scores") \
                .insert(insert_data) \
                .execute()

            print("[Supabase] Save success:", response)
            return {"status": "success"}, 200

        except Exception as e:
            print(f"[Supabase Error] Attempt {attempt+1}: {e}")

            # If last attempt, return error
            if attempt == 2:
                return {
                    "status": "error",
                    "message": "Failed to save to Supabase. Please try again."
                }, 500

            time.sleep(0.5)  # Wait before retrying

    return {"status": "error", "message": "Unknown error"}, 500



@app.route('/teacher/reports', methods=['GET', 'POST'])
def teacher_Reports():
    if session.get('role') != 'Teacher':
        return redirect(url_for('login'))

    teacher_id = session["user_id"]

    # Load ACTIVE students only
    students = supabase.table("admin_student") \
        .select("*") \
        .eq("status", "Active") \
        .execute().data

    if request.method == "POST":
        student_id = request.form.get("student_id")
        report_type = request.form.get("report_type", "").strip()
        content = request.form.get("content", "").strip()
        uploaded_file = request.files.get("report_file")

        file_path = None

        # -----------------------------
        # SAVE FILE (if uploaded)
        # -----------------------------
        if uploaded_file and uploaded_file.filename.strip():
            filename = secure_filename(uploaded_file.filename)
            timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
            unique_filename = f"{teacher_id}_{student_id}_{timestamp}_{filename}"

            save_dir = os.path.join(app.root_path, "static", "reports")
            os.makedirs(save_dir, exist_ok=True)

            abs_path = os.path.join(save_dir, unique_filename)
            uploaded_file.save(abs_path)

            file_path = f"reports/{unique_filename}"

        # -----------------------------
        # Validate inputs
        # -----------------------------
        if not student_id or not report_type:
            flash("Please select a student and specify report type.", "warning")
            return redirect(url_for('teacher_Reports'))

        if not content and not file_path:
            flash("Please write a report or upload a file.", "danger")
            return redirect(url_for('teacher_Reports'))

        # -----------------------------
        # INSERT INTO SUPABASE
        # -----------------------------
        supabase.table("reports").insert({
            "teacher_id": teacher_id,
            "student_id": int(student_id),
            "activity_name": report_type,  # ✅ Fix: always provide a value
            "report_type": report_type,
            "content": content if content else None,
            "file_path": file_path,
            "submitted_at": datetime.utcnow().isoformat()
        }).execute()

        flash("✅ Report submitted successfully!", "success")
        return redirect(url_for('teacher_Reports'))

    return render_template("TEACHER/teacher_Reports.html", students=students)


# -------------------------------
# SUPERADMIN ROUTES
# -------------------------------
@app.route('/super_admin/dashboard')
@superadmin_required
def super_admin_dashboard():

    # Count Admins
    total_admins = supabase.table("users") \
        .select("id", count="exact") \
        .eq("role", "Admin") \
        .execute().count

    # Count Teachers
    total_teachers = supabase.table("teachers") \
        .select("id", count="exact") \
        .execute().count

    # Count Active Students
    total_students = supabase.table("admin_student") \
        .select("id", count="exact") \
        .neq("status", "Graduated") \
        .execute().count

    # Count Activities
    total_activities = supabase.table("activity") \
        .select("id", count="exact") \
        .execute().count

    # Recent 6 students
    recent_students = supabase.table("admin_student") \
        .select("*") \
        .order("created_at", desc=True) \
        .limit(6) \
        .execute().data

    return render_template(
        "SUPERADMIN/superadmin_dashboard.html",
        total_admins=total_admins,
        total_teachers=total_teachers,
        total_students=total_students,
        total_activities=total_activities,
        recent_students=recent_students,
        active_page="dashboard"
    )



@app.route('/super_admin/admins')
@superadmin_required
def superadmins_admins():
    search_query = request.args.get('search', '').strip().lower()

    res = supabase.table("users") \
        .select("*") \
        .eq("role", "Admin") \
        .order("created_at", desc=True) \
        .execute()

    admins = res.data or []

    if search_query:
        admins = [
            a for a in admins
            if search_query in a["username"].lower()
            or search_query in f"{a['first_name']} {a['surname']}".lower()
        ]

    return render_template(
        "SUPERADMIN/superadmins_admins.html",
        admins=admins,
        search_query=search_query,
        active_page="admins"
    )



@app.post('/super_admin/admins/<int:uid>/reset')
@superadmin_required
def superadmin_reset_admin_password(uid):
    supabase.table("users").update({
        "password": generate_password_hash("password123")
    }).eq("id", uid).execute()

    flash("Password reset to 'password123'.", "success")
    return redirect(url_for("superadmins_admins"))


@app.post("/super_admin/admins/<int:uid>/toggle")
@superadmin_required
def superadmin_toggle_admin(uid):

    # Fetch admin
    admin = supabase.table("users").select("*").eq("id", uid).single().execute().data

    new_role = "InactiveAdmin" if admin["role"] == "Admin" else "Admin"

    supabase.table("users").update({"role": new_role}).eq("id", uid).execute()

    flash("Admin status changed.", "info")
    return redirect(url_for("superadmins_admins"))


@app.route("/superadmin/view_admin/<int:uid>")
@superadmin_required
def superadmin_view_admin(uid):

    # Fetch account from user table
    admin = supabase.table("users") \
        .select("*") \
        .eq("id", uid) \
        .single() \
        .execute().data

    if not admin:
        flash("Admin not found.", "danger")
        return redirect(url_for("superadmins_admins"))

    # Fetch admin details safely
    details_res = supabase.table("admin_details") \
        .select("*") \
        .eq("user_id", uid) \
        .maybe_single() \
        .execute()

    details = details_res.data if details_res and details_res.data else {}

    return render_template(
        "SUPERADMIN/view_admin.html",
        admin=admin,
        details=details
    )




@app.post("/superadmin/archive_admin/<int:uid>")
@superadmin_required
def superadmin_archive_admin(uid):
    supabase.table("users").update({"role": "InactiveAdmin"}).eq("id", uid).execute()

    flash("Admin archived successfully.", "warning")
    return redirect(url_for('superadmins_admins'))



@app.post("/superadmin/restore_admin/<int:uid>")
@superadmin_required
def superadmin_restore_admin(uid):
    supabase.table("users").update({"role": "Admin"}).eq("id", uid).execute()

    flash("Admin restored successfully.", "success")
    return redirect(url_for("superadmin_archived_admins"))


@app.route("/superadmin/archived_admins")
@superadmin_required
def superadmin_archived_admins():

    admins = supabase.table("users") \
        .select("*") \
        .eq("role", "InactiveAdmin") \
        .execute().data

    # Convert created_at to datetime
    for a in admins:
        if a.get("created_at"):
            a["created_at_obj"] = to_date(a["created_at"])
        else:
            a["created_at_obj"] = None

    return render_template("SUPERADMIN/superadmin_archived_admins.html", admins=admins)




@app.post("/superadmin/delete_admin/<int:uid>")
@superadmin_required
def superadmin_delete_admin(uid):

    # Delete admin details
    supabase.table("admin_details").delete().eq("user_id", uid).execute()

    # Delete admin
    supabase.table("users").delete().eq("id", uid).execute()

    flash("Admin permanently deleted.", "danger")
    return redirect(url_for("superadmin_archived_admins"))



@app.route('/super_admin/teachers')
@superadmin_required
def superadmin_teachers():
    search_query = request.args.get('search', '').strip().lower()

    # Load only ACTIVE teachers
    res = supabase.table("teachers") \
        .select("*") \
        .eq("status", "Active") \
        .order("created_at", desc=True) \
        .execute()

    teachers = res.data or []

    # Apply search filter manually
    if search_query:
        teachers = [
            t for t in teachers
            if search_query in t["username"].lower()
            or search_query in t["email"].lower()
            or search_query in t["mobile_number"].lower()
            or search_query in f"{t['first_name']} {t['surname']}".lower()
        ]

    return render_template(
        'SUPERADMIN/superadmin_teachers.html',
        teachers=teachers,
        search_query=search_query,
        active_page='teachers'
    )



@app.route('/superadmin/archived_teachers')
@superadmin_required
def superadmin_archived_teachers():

    res = supabase.table("teachers") \
        .select("*") \
        .eq("status", "Archived") \
        .order("created_at", desc=True) \
        .execute()

    teachers = res.data or []

    return render_template("SUPERADMIN/archived_teacher.html", teachers=teachers)


@app.post('/superadmin/archive_teacher/<int:id>')
@superadmin_required
def superadmin_archive_teacher(id):

    supabase.table("teachers") \
        .update({"status": "Archived"}) \
        .eq("id", id) \
        .execute()

    flash("Teacher archived successfully.", "info")
    return redirect(url_for('superadmin_teachers'))


@app.post('/superadmin/restore_teacher/<int:id>')
@superadmin_required
def superadmin_restore_teacher(id):

    supabase.table("teachers") \
        .update({"status": "Active"}) \
        .eq("id", id) \
        .execute()

    flash("Teacher restored successfully!", "success")
    return redirect(url_for('superadmin_archived_teachers'))


@app.post('/superadmin/delete_teacher_permanent/<int:id>')
@superadmin_required
def superadmin_delete_teacher_permanent(id):

    supabase.table("teachers") \
        .delete() \
        .eq("id", id) \
        .execute()

    flash("Teacher permanently deleted.", "danger")
    return redirect(url_for('superadmin_archived_teachers'))



@app.post('/superadmin_delete_teacher/<int:id>')
@superadmin_required
def superadmin_delete_teacher(id):

    supabase.table("teachers") \
        .delete() \
        .eq("id", id) \
        .execute()

    flash("Teacher deleted successfully.", "success")
    return redirect(url_for('superadmin_teachers'))


@app.route('/superadmin/view_teacher/<int:id>')
@superadmin_required
def superadmin_view_teacher(id):

    teacher_res = supabase.table("teachers") \
        .select("*") \
        .eq("id", id) \
        .single() \
        .execute()

    teacher = teacher_res.data

    if not teacher:
        flash("Teacher not found.", "danger")
        return redirect(url_for("superadmin_teachers"))

    return render_template("SUPERADMIN/view_teacher.html", teacher=teacher)

@app.route('/super_admin/students')
@superadmin_required
def superadmin_students():
    selected_year = request.args.get("year", "").strip()
    search_query = request.args.get("search", "").strip().lower()

    # -------------------------------------------
    # 1️⃣ Load ALL non-archived students
    # -------------------------------------------
    students_res = supabase.table("admin_student") \
        .select("*") \
        .neq("status", "Archived") \
        .order("created_at", desc=True) \
        .execute()

    students = students_res.data or []

    # -------------------------------------------
    # 2️⃣ Build a distinct list of enrollment years
    # -------------------------------------------
    years = []
    for s in students:
        if s.get("enrolled_at"):
            year = str(s["enrolled_at"])[:4]  # Extract YYYY
            if year not in years:
                years.append(year)

    years.sort(reverse=True)

    # -------------------------------------------
    # 3️⃣ YEAR FILTER
    # -------------------------------------------
    if selected_year:
        students = [
            s for s in students
            if s.get("enrolled_at") and str(s["enrolled_at"])[:4] == selected_year
        ]

    # -------------------------------------------
    # 4️⃣ SEARCH FILTER
    # -------------------------------------------
    if search_query:
        students = [
            s for s in students
            if search_query in f"{s['first_name']} {s['last_name']}".lower()
            or search_query in (s.get("section") or "").lower()
            or search_query in (s.get("status") or "").lower()
        ]

    # -------------------------------------------
    # 5️⃣ Render
    # -------------------------------------------
    return render_template(
        "SUPERADMIN/superadmin_students.html",
        students=students,
        years=years,
        selected_year=selected_year,
        search_query=search_query
    )



@app.route("/superadmin/students/<int:sid>", methods=["GET"])
@superadmin_required
def superadmin_view_student(sid):

    res = supabase.table("admin_student") \
        .select("*") \
        .eq("id", sid) \
        .single() \
        .execute()

    student = res.data

    if not student:
        flash("Student not found.", "danger")
        return redirect(url_for("superadmin_students"))

    return render_template(
        "SUPERADMIN/superadmin_student_view.html",
        student=student,
    )



@app.route("/superadmin/students/archived", methods=["GET"])
@superadmin_required
def superadmin_students_archived():

    year = request.args.get("year", "").strip()
    search = request.args.get("search", "").strip().lower()

    # --------------------------------------------------
    # 1️⃣ Load ALL archived students
    # --------------------------------------------------
    res = supabase.table("admin_student") \
        .select("*") \
        .eq("status", "Archived") \
        .order("last_name", desc=False) \
        .order("first_name", desc=False) \
        .execute()

    students = res.data or []

    # --------------------------------------------------
    # 2️⃣ Build list of distinct enrollment years
    # --------------------------------------------------
    years = []
    for s in students:
        if s.get("enrolled_at"):
            y = str(s["enrolled_at"])[:4]   # extract YYYY
            if y not in years:
                years.append(y)

    years.sort()

    # --------------------------------------------------
    # 3️⃣ FILTER BY YEAR
    # --------------------------------------------------
    if year:
        students = [
            s for s in students
            if s.get("enrolled_at") and str(s["enrolled_at"])[:4] == year
        ]

    # --------------------------------------------------
    # 4️⃣ FILTER BY SEARCH QUERY
    # --------------------------------------------------
    if search:
        students = [
            s for s in students
            if search in s["first_name"].lower()
            or search in s["last_name"].lower()
            or search in f"{s['first_name']} {s['last_name']}".lower()
        ]

    # --------------------------------------------------
    # 5️⃣ Render Template
    # --------------------------------------------------
    return render_template(
        "SUPERADMIN/superadmin_students_archived.html",
        students=students,
        years=years,
        selected_year=year or "",
        search_query=search
    )

@app.post("/superadmin/students/<int:sid>/archive")
def superadmin_archive_student(sid):
    # Fetch student from Supabase
    student_res = supabase.table("admin_student").select("*").eq("id", sid).single().execute()
    student = student_res.data

    if not student:
        flash("Student not found.", "danger")
        return redirect(url_for("superadmin_students"))

    if student["status"] == "Archived":
        flash("Student is already archived.", "info")
    else:
        supabase.table("admin_student").update({"status": "Archived"}).eq("id", sid).execute()
        flash(f"{student['first_name']} {student['last_name']} archived successfully.", "warning")

    return redirect(url_for("superadmin_students"))



@app.post('/super_admin/students/<int:sid>/toggle_graduated')
@superadmin_required
def superadmin_toggle_graduated(sid):
    # Fetch record from old "students" table
    res = supabase.table("students").select("*").eq("id", sid).single().execute()
    s = res.data

    if not s:
        flash("Student not found.", "danger")
        return redirect(url_for('superadmin_students'))

    # Toggle graduated flag
    new_status = not s.get("graduated", False)

    supabase.table("students").update({"graduated": new_status}).eq("id", sid).execute()

    flash(f"{s['name']} graduated status updated.", "success")
    return redirect(url_for('superadmin_students'))


@app.post('/superadmin_delete_student/<int:sid>')
@superadmin_required
def superadmin_delete_student(sid):

    # Fetch student
    res = supabase.table("admin_student").select("*").eq("id", sid).single().execute()
    student = res.data

    if not student:
        flash("Student not found.", "danger")
        return redirect(url_for('superadmin_students'))

    user_id = student["user_id"]

    # Delete linked user account
    if user_id:
        supabase.table("users").delete().eq("id", user_id).execute()

    # Delete AdminStudent record
    supabase.table("admin_student").delete().eq("id", sid).execute()

    flash(f"Student {student['first_name']} {student['last_name']} has been deleted.", "success")
    return redirect(url_for('superadmin_students'))


@app.route('/super_admin/gamified')
@superadmin_required
def superadmin_gamified():

    res = supabase.table("activity") \
        .select("*") \
        .order("created_at", desc=True) \
        .execute()

    activities = res.data or []

    return render_template(
        'SUPERADMIN/superadmin_gamified.html',
        activities=activities,
        active_page='gamified'
    )


@app.route('/super_admin/gamified/<int:aid>/update', methods=['POST'])
@superadmin_required
def superadmin_update_activity(aid):

    progress = int(request.form.get("progress", 0))
    score = int(request.form.get("score", 0))

    supabase.table("activity").update({
        "progress": progress,
        "score": score
    }).eq("id", aid).execute()

    flash("Activity updated.", "success")
    return redirect(url_for('superadmin_gamified'))


@app.route('/superadmin/api/barangays')
@superadmin_required
def api_barangays():
    json_path = os.path.join(current_app.root_path, 'static', 'data', 'laguna_address.json')

    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    barangays = []
    for muni in data.values():
        barangays.extend(muni)

    return jsonify(barangays)


# -------------------------------
# FIXED: REGISTER ADMIN
@app.post('/super_admin/admins/add')
@superadmin_required
def super_admin_register_admin():

    print("\n===== FORM DEBUG =====")
    for key, value in request.form.items():
        print(f"{key} = {value}")
    print("===== END DEBUG =====\n")

    # ------------- GET FORM VALUES -------------
    first_name = request.form.get("first_name", "").strip()
    middle_name = request.form.get("middle_name", "").strip()
    surname = request.form.get("surname", "").strip()

    birth_date_str = request.form.get("birth_date", "").strip()
    gender = request.form.get("gender", "").strip()
    mobile = request.form.get("mobile", "").strip()
    email = request.form.get("email", "").strip()

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    barangay = request.form.get("barangay", "").strip()
    street = request.form.get("street", "").strip()
    age = request.form.get("age", "").strip()

    # ------------- PROFILE IMAGE -------------
    profile_file = request.files.get("profile_image")
    profile_filename = None

    if profile_file and profile_file.filename.strip():
        safe = secure_filename(profile_file.filename)
        profile_filename = f"{first_name.lower()}_{surname.lower()}_{safe}"
        save_path = os.path.join(app.config["ADMIN_UPLOAD_FOLDER"], profile_filename)
        profile_file.save(save_path)

    # ------------- REQUIRED CHECKS -------------
    required = {
        "First name": first_name,
        "Surname": surname,
        "Email": email,
        "Mobile": mobile,
        "Barangay": barangay
    }

    missing = [k for k, v in required.items() if not v]
    if missing:
        flash("Missing: " + ", ".join(missing), "warning")
        return redirect(url_for("superadmins_admins"))

    # ------------- UNIQUE USERNAME BUILDER -------------
    base = (username or f"{first_name}{surname}").lower()
    base = re.sub(r"[^a-z0-9]", "", base)

    candidate = base
    counter = 1

    while True:
        exists = supabase.table("users").select("id").eq("username", candidate).execute().data
        if not exists:
            break
        candidate = f"{base}{counter}"
        counter += 1

    username = candidate

    # ------------- PASSWORD VALIDATION -------------
    if not password or password != confirm_password or len(password) < 6:
        flash("Password invalid or does not match.", "danger")
        return redirect(url_for("superadmins_admins"))

    hashed_pw = generate_password_hash(password)

    # ------------- BIRTH DATE HANDLING -------------
    birth_date_iso = None
    if birth_date_str:
        try:
            birth_date_iso = datetime.strptime(birth_date_str, "%Y-%m-%d").date().isoformat()
        except:
            birth_date_iso = None

    # ------------- INSERT INTO USER TABLE -------------
    user_res = supabase.table("users").insert({
        "first_name": first_name,
        "middle_name": middle_name,
        "surname": surname,
        "email": email,
        "username": username,
        "password": hashed_pw,
        "role": "Admin",
        "age": age or None,
        "address": ", ".join([street, barangay])
    }).execute()

    if not user_res.data:
        flash("Failed to create admin user.", "danger")
        return redirect(url_for("superadmins_admins"))

    new_user_id = user_res.data[0]["id"]

    # ------------- INSERT INTO ADMIN DETAILS -------------
    details_res = supabase.table("admin_details").insert({
        "user_id": new_user_id,
        "birth_date": birth_date_iso,
        "mobile": mobile,
        "age": age or None,
        "gender": gender,
        "barangay": barangay,
        "street": street,
        "profile_image": profile_filename
    }).execute()

    # FIXED ❗ — No ".error" attribute. Use `.data` to detect failure.
    if not details_res.data:
        print("ADMIN DETAILS INSERT FAILED:", details_res)

    flash("Admin created successfully!", "success")
    return redirect(url_for("superadmins_admins"))


@app.post('/api/mobile/superadmin/register-admin')
def mobile_superadmin_register_admin():
    data = request.get_json(silent=True) or {}

    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    # Verify requester is SuperAdmin
    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") != "SuperAdmin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. SuperAdmin only."
        }), 403

    # Get form values
    first_name = (data.get("first_name") or "").strip()
    middle_name = (data.get("middle_name") or "").strip()
    surname = (data.get("surname") or "").strip()

    birth_date_str = (data.get("birth_date") or "").strip()
    gender = (data.get("gender") or "").strip()
    mobile = (data.get("mobile") or "").strip()
    email = (data.get("email") or "").strip()

    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""

    barangay = (data.get("barangay") or "").strip()
    street = (data.get("street") or "").strip()
    age = data.get("age")

    # Required checks
    required = {
        "First name": first_name,
        "Surname": surname,
        "Email": email,
        "Mobile": mobile,
        "Barangay": barangay,
        "Password": password,
        "Confirm password": confirm_password,
    }

    missing = [key for key, value in required.items() if not value]

    if missing:
        return jsonify({
            "success": False,
            "message": "Missing: " + ", ".join(missing)
        }), 400

    if password != confirm_password:
        return jsonify({
            "success": False,
            "message": "Passwords do not match."
        }), 400

    if len(password) < 6:
        return jsonify({
            "success": False,
            "message": "Password must be at least 6 characters."
        }), 400

    # Unique username builder
    base = (username or f"{first_name}{surname}").lower()
    base = re.sub(r"[^a-z0-9]", "", base)

    if not base:
        base = "admin"

    candidate = base
    counter = 1

    while True:
        exists = (
            supabase.table("users")
            .select("id")
            .eq("username", candidate)
            .execute()
            .data
        )

        if not exists:
            break

        candidate = f"{base}{counter}"
        counter += 1

    username = candidate

    # Birth date handling
    birth_date_iso = None

    if birth_date_str:
        try:
            birth_date_iso = datetime.strptime(
                birth_date_str,
                "%Y-%m-%d"
            ).date().isoformat()
        except:
            birth_date_iso = None

    hashed_pw = generate_password_hash(password)

    try:
        # Insert into users table
        user_res = supabase.table("users").insert({
            "first_name": first_name,
            "middle_name": middle_name,
            "surname": surname,
            "email": email,
            "username": username,
            "password": hashed_pw,
            "role": "Admin",
            "age": age,
            "address": ", ".join([street, barangay]),
            "is_active": True,
            "created_at": datetime.utcnow().isoformat()
        }).execute()

        if not user_res.data:
            return jsonify({
                "success": False,
                "message": "Failed to create admin user."
            }), 500

        new_user_id = user_res.data[0]["id"]

        # Insert into admin_details table
        details_res = supabase.table("admin_details").insert({
            "user_id": new_user_id,
            "birth_date": birth_date_iso,
            "mobile": mobile,
            "age": age,
            "gender": gender,
            "barangay": barangay,
            "street": street,
            "created_at": datetime.utcnow().isoformat()
        }).execute()

        if not details_res.data:
            print("ADMIN DETAILS INSERT FAILED:", details_res)

        return jsonify({
            "success": True,
            "message": "Admin created successfully.",
            "admin": {
                "id": new_user_id,
                "username": username,
                "first_name": first_name,
                "surname": surname,
                "role": "Admin"
            }
        }), 201

    except Exception as e:
        print("Mobile register admin error:", e)

        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

@app.post('/api/mobile/superadmin/admins/<int:uid>/restore')
def mobile_superadmin_restore_admin(uid):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") != "SuperAdmin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. SuperAdmin only."
        }), 403

    admin_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", uid)
        .maybe_single()
        .execute()
    )

    admin = admin_res.data if admin_res and admin_res.data else None

    if not admin:
        return jsonify({
            "success": False,
            "message": "Admin not found."
        }), 404

    if admin.get("role") != "InactiveAdmin":
        return jsonify({
            "success": False,
            "message": "Only archived admins can be restored."
        }), 400

    supabase.table("users").update({
        "role": "Admin"
    }).eq("id", uid).execute()

    return jsonify({
        "success": True,
        "message": "Admin restored successfully."
    }), 200


@app.post('/api/mobile/superadmin/admins/<int:uid>/delete-permanent')
def mobile_superadmin_delete_admin_permanent(uid):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") != "SuperAdmin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. SuperAdmin only."
        }), 403

    admin_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", uid)
        .maybe_single()
        .execute()
    )

    admin = admin_res.data if admin_res and admin_res.data else None

    if not admin:
        return jsonify({
            "success": False,
            "message": "Admin not found."
        }), 404

    if admin.get("role") != "InactiveAdmin":
        return jsonify({
            "success": False,
            "message": "Only archived admins can be deleted permanently."
        }), 400

    supabase.table("admin_details").delete().eq("user_id", uid).execute()
    supabase.table("users").delete().eq("id", uid).execute()

    return jsonify({
        "success": True,
        "message": "Admin permanently deleted."
    }), 200


@app.post('/api/mobile/superadmin/teachers/<int:teacher_id>/archive')
def mobile_superadmin_archive_teacher(teacher_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") != "SuperAdmin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. SuperAdmin only."
        }), 403

    teacher_res = (
        supabase.table("teachers")
        .select("id, status")
        .eq("id", teacher_id)
        .maybe_single()
        .execute()
    )

    teacher = teacher_res.data if teacher_res and teacher_res.data else None

    if not teacher:
        return jsonify({
            "success": False,
            "message": "Teacher not found."
        }), 404

    if teacher.get("status") != "Active":
        return jsonify({
            "success": False,
            "message": "Only active teachers can be archived."
        }), 400

    supabase.table("teachers").update({
        "status": "Archived"
    }).eq("id", teacher_id).execute()

    return jsonify({
        "success": True,
        "message": "Teacher archived successfully."
    }), 200


@app.post('/api/mobile/superadmin/teachers/<int:teacher_id>/restore')
def mobile_superadmin_restore_teacher(teacher_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") != "SuperAdmin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. SuperAdmin only."
        }), 403

    teacher_res = (
        supabase.table("teachers")
        .select("id, status")
        .eq("id", teacher_id)
        .maybe_single()
        .execute()
    )

    teacher = teacher_res.data if teacher_res and teacher_res.data else None

    if not teacher:
        return jsonify({
            "success": False,
            "message": "Teacher not found."
        }), 404

    if teacher.get("status") != "Archived":
        return jsonify({
            "success": False,
            "message": "Only archived teachers can be restored."
        }), 400

    supabase.table("teachers").update({
        "status": "Active"
    }).eq("id", teacher_id).execute()

    return jsonify({
        "success": True,
        "message": "Teacher restored successfully."
    }), 200


@app.post('/api/mobile/superadmin/teachers/<int:teacher_id>/delete-permanent')
def mobile_superadmin_delete_teacher_permanent(teacher_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") != "SuperAdmin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. SuperAdmin only."
        }), 403

    teacher_res = (
        supabase.table("teachers")
        .select("id, status")
        .eq("id", teacher_id)
        .maybe_single()
        .execute()
    )

    teacher = teacher_res.data if teacher_res and teacher_res.data else None

    if not teacher:
        return jsonify({
            "success": False,
            "message": "Teacher not found."
        }), 404

    if teacher.get("status") != "Archived":
        return jsonify({
            "success": False,
            "message": "Only archived teachers can be deleted permanently."
        }), 400

    supabase.table("teachers").delete().eq("id", teacher_id).execute()

    return jsonify({
        "success": True,
        "message": "Teacher permanently deleted."
    }), 200


@app.post('/api/mobile/superadmin/students/<int:student_id>/archive')
def mobile_superadmin_archive_student(student_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") != "SuperAdmin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. SuperAdmin only."
        }), 403

    student_res = (
        supabase.table("admin_student")
        .select("id, status")
        .eq("id", student_id)
        .maybe_single()
        .execute()
    )

    student = student_res.data if student_res and student_res.data else None

    if not student:
        return jsonify({
            "success": False,
            "message": "Student not found."
        }), 404

    if student.get("status") == "Archived":
        return jsonify({
            "success": False,
            "message": "Student is already archived."
        }), 400

    supabase.table("admin_student").update({
        "status": "Archived"
    }).eq("id", student_id).execute()

    return jsonify({
        "success": True,
        "message": "Student archived successfully."
    }), 200


@app.post('/api/mobile/superadmin/students/<int:student_id>/delete-permanent')
def mobile_superadmin_delete_student_permanent(student_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") != "SuperAdmin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. SuperAdmin only."
        }), 403

    student_res = (
        supabase.table("admin_student")
        .select("*")
        .eq("id", student_id)
        .maybe_single()
        .execute()
    )

    student = student_res.data if student_res and student_res.data else None

    if not student:
        return jsonify({
            "success": False,
            "message": "Student not found."
        }), 404

    if student.get("status") != "Archived":
        return jsonify({
            "success": False,
            "message": "Only archived students can be deleted permanently."
        }), 400

    user_id = student.get("user_id")

    # Delete linked user account if present
    if user_id:
        supabase.table("users").delete().eq("id", user_id).execute()

    # Delete admin_student record
    supabase.table("admin_student").delete().eq("id", student_id).execute()

    return jsonify({
        "success": True,
        "message": "Student permanently deleted."
    }), 200


@app.post('/api/mobile/superadmin/activities/<int:activity_id>/update')
def mobile_superadmin_update_activity(activity_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") != "SuperAdmin":
        return jsonify({
            "success": False,
            "message": "Unauthorized. SuperAdmin only."
        }), 403

    progress = data.get("progress")
    score = data.get("score")

    try:
        progress = int(progress) if progress is not None else 0
        score = int(score) if score is not None else 0
    except:
        return jsonify({
            "success": False,
            "message": "Progress and score must be numbers."
        }), 400

    if progress < 0 or progress > 100:
        return jsonify({
            "success": False,
            "message": "Progress must be between 0 and 100."
        }), 400

    activity_res = (
        supabase.table("activity")
        .select("id")
        .eq("id", activity_id)
        .maybe_single()
        .execute()
    )

    activity = activity_res.data if activity_res and activity_res.data else None

    if not activity:
        return jsonify({
            "success": False,
            "message": "Activity not found."
        }), 404

    supabase.table("activity").update({
        "progress": progress,
        "score": score,
        "updated_at": datetime.utcnow().isoformat()
    }).eq("id", activity_id).execute()

    return jsonify({
        "success": True,
        "message": "Activity updated successfully."
    }), 200


@app.post('/api/mobile/admin/teachers/<int:teacher_id>/archive')
def mobile_admin_archive_teacher(teacher_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    teacher_res = (
        supabase.table("teachers")
        .select("id, status")
        .eq("id", teacher_id)
        .maybe_single()
        .execute()
    )

    teacher = teacher_res.data if teacher_res and teacher_res.data else None

    if not teacher:
        return jsonify({
            "success": False,
            "message": "Teacher not found."
        }), 404

    if teacher.get("status") == "Archived":
        return jsonify({
            "success": False,
            "message": "Teacher is already archived."
        }), 400

    supabase.table("teachers").update({
        "status": "Archived"
    }).eq("id", teacher_id).execute()

    return jsonify({
        "success": True,
        "message": "Teacher archived successfully."
    }), 200


@app.post('/api/mobile/admin/teachers/<int:teacher_id>/delete')
def mobile_admin_delete_teacher(teacher_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    teacher_res = (
        supabase.table("teachers")
        .select("id")
        .eq("id", teacher_id)
        .maybe_single()
        .execute()
    )

    teacher = teacher_res.data if teacher_res and teacher_res.data else None

    if not teacher:
        return jsonify({
            "success": False,
            "message": "Teacher not found."
        }), 404

    supabase.table("teachers").delete().eq("id", teacher_id).execute()

    return jsonify({
        "success": True,
        "message": "Teacher deleted successfully."
    }), 200


@app.post('/api/mobile/admin/teachers/add')
def mobile_admin_add_teacher():
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    first_name = (data.get("first_name") or "").strip()
    middle_name = (data.get("middle_name") or "").strip()
    surname = (data.get("surname") or "").strip()
    birth_date = (data.get("birth_date") or "").strip()
    age = data.get("age")
    gender = (data.get("gender") or "").strip()
    mobile_number = (data.get("mobile_number") or "").strip()
    email = (data.get("email") or "").strip()
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    confirm_password = data.get("confirm_password") or ""
    barangay = (data.get("barangay") or "").strip()
    street_address = (data.get("street_address") or "").strip()

    required = {
        "First name": first_name,
        "Surname": surname,
        "Birthday": birth_date,
        "Age": age,
        "Gender": gender,
        "Mobile number": mobile_number,
        "Email": email,
        "Username": username,
        "Password": password,
        "Confirm password": confirm_password,
        "Barangay": barangay,
        "Street address": street_address,
    }

    missing = [key for key, value in required.items() if value in [None, ""]]

    if missing:
        return jsonify({
            "success": False,
            "message": "Missing: " + ", ".join(missing)
        }), 400

    if password != confirm_password:
        return jsonify({
            "success": False,
            "message": "Passwords do not match."
        }), 400

    if len(password) < 6:
        return jsonify({
            "success": False,
            "message": "Password must be at least 6 characters."
        }), 400

    if len(mobile_number) != 11 or not mobile_number.isdigit():
        return jsonify({
            "success": False,
            "message": "Mobile number must be 11 digits."
        }), 400

    existing_username = (
        supabase.table("teachers")
        .select("id")
        .eq("username", username)
        .execute()
        .data
    )

    if existing_username:
        return jsonify({
            "success": False,
            "message": "Username already exists."
        }), 400

    existing_email = (
        supabase.table("teachers")
        .select("id")
        .eq("email", email)
        .execute()
        .data
    )

    if existing_email:
        return jsonify({
            "success": False,
            "message": "Email already exists."
        }), 400

    existing_mobile = (
        supabase.table("teachers")
        .select("id")
        .eq("mobile_number", mobile_number)
        .execute()
        .data
    )

    if existing_mobile:
        return jsonify({
            "success": False,
            "message": "Mobile number already exists."
        }), 400

    hashed_pw = generate_password_hash(password)

    try:
        teacher_res = supabase.table("teachers").insert({
            "first_name": first_name,
            "middle_name": middle_name,
            "surname": surname,
            "age": age,
            "birth_date": birth_date,
            "gender": gender,
            "mobile_number": mobile_number,
            "email": email,
            "username": username,
            "password": hashed_pw,
            "barangay": barangay,
            "street_address": street_address,
            "position": "Teacher",
            "status": "Active",
            "created_at": datetime.utcnow().isoformat()
        }).execute()

        if not teacher_res.data:
            return jsonify({
                "success": False,
                "message": "Failed to create teacher."
            }), 500

        teacher = teacher_res.data[0]

        return jsonify({
            "success": True,
            "message": "Teacher created successfully.",
            "teacher": teacher
        }), 201

    except Exception as e:
        print("Mobile add teacher error:", e)
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500
    

@app.post('/api/mobile/admin/teachers/<int:teacher_id>/update')
def mobile_admin_update_teacher(teacher_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    teacher_res = (
        supabase.table("teachers")
        .select("*")
        .eq("id", teacher_id)
        .maybe_single()
        .execute()
    )

    teacher = teacher_res.data if teacher_res and teacher_res.data else None

    if not teacher:
        return jsonify({
            "success": False,
            "message": "Teacher not found."
        }), 404

    first_name = (data.get("first_name") or "").strip()
    middle_name = (data.get("middle_name") or "").strip()
    surname = (data.get("surname") or "").strip()
    age = data.get("age")
    birth_date = (data.get("birth_date") or "").strip()
    gender = (data.get("gender") or "").strip()
    mobile_number = (data.get("mobile_number") or "").strip()
    email = (data.get("email") or "").strip()
    username = (data.get("username") or "").strip()
    barangay = (data.get("barangay") or "").strip()
    street_address = (data.get("street_address") or "").strip()

    required = {
        "First name": first_name,
        "Surname": surname,
        "Age": age,
        "Birthday": birth_date,
        "Gender": gender,
        "Mobile number": mobile_number,
        "Email": email,
        "Username": username,
        "Barangay": barangay,
        "Street address": street_address,
    }

    missing = [key for key, value in required.items() if value in [None, ""]]

    if missing:
        return jsonify({
            "success": False,
            "message": "Missing: " + ", ".join(missing)
        }), 400

    if len(mobile_number) != 11 or not mobile_number.isdigit():
        return jsonify({
            "success": False,
            "message": "Mobile number must be 11 digits."
        }), 400

    # Username duplicate check, excluding current teacher
    username_matches = (
        supabase.table("teachers")
        .select("id")
        .eq("username", username)
        .execute()
        .data
    ) or []

    for match in username_matches:
        if match.get("id") != teacher_id:
            return jsonify({
                "success": False,
                "message": "Username already exists."
            }), 400

    # Email duplicate check, excluding current teacher
    email_matches = (
        supabase.table("teachers")
        .select("id")
        .eq("email", email)
        .execute()
        .data
    ) or []

    for match in email_matches:
        if match.get("id") != teacher_id:
            return jsonify({
                "success": False,
                "message": "Email already exists."
            }), 400

    # Mobile duplicate check, excluding current teacher
    mobile_matches = (
        supabase.table("teachers")
        .select("id")
        .eq("mobile_number", mobile_number)
        .execute()
        .data
    ) or []

    for match in mobile_matches:
        if match.get("id") != teacher_id:
            return jsonify({
                "success": False,
                "message": "Mobile number already exists."
            }), 400

    try:
        supabase.table("teachers").update({
            "first_name": first_name,
            "middle_name": middle_name,
            "surname": surname,
            "age": age,
            "birth_date": birth_date,
            "gender": gender,
            "mobile_number": mobile_number,
            "email": email,
            "username": username,
            "barangay": barangay,
            "street_address": street_address,
        }).eq("id", teacher_id).execute()

        return jsonify({
            "success": True,
            "message": "Teacher updated successfully."
        }), 200

    except Exception as e:
        print("Mobile update teacher error:", e)
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@app.post('/api/mobile/admin/teachers/<int:teacher_id>/restore')
def mobile_admin_restore_teacher(teacher_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    teacher_res = (
        supabase.table("teachers")
        .select("id, status")
        .eq("id", teacher_id)
        .maybe_single()
        .execute()
    )

    teacher = teacher_res.data if teacher_res and teacher_res.data else None

    if not teacher:
        return jsonify({
            "success": False,
            "message": "Teacher not found."
        }), 404

    if teacher.get("status") != "Archived":
        return jsonify({
            "success": False,
            "message": "Only archived teachers can be restored."
        }), 400

    supabase.table("teachers").update({
        "status": "Active"
    }).eq("id", teacher_id).execute()

    return jsonify({
        "success": True,
        "message": "Teacher restored successfully."
    }), 200


@app.post('/api/mobile/admin/teachers/<int:teacher_id>/delete-permanent')
def mobile_admin_delete_teacher_permanent(teacher_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    teacher_res = (
        supabase.table("teachers")
        .select("id, status")
        .eq("id", teacher_id)
        .maybe_single()
        .execute()
    )

    teacher = teacher_res.data if teacher_res and teacher_res.data else None

    if not teacher:
        return jsonify({
            "success": False,
            "message": "Teacher not found."
        }), 404

    if teacher.get("status") != "Archived":
        return jsonify({
            "success": False,
            "message": "Only archived teachers can be permanently deleted."
        }), 400

    supabase.table("teachers").delete().eq("id", teacher_id).execute()

    return jsonify({
        "success": True,
        "message": "Teacher permanently deleted."
    }), 200


@app.post('/api/mobile/admin/enrollments/<int:enrollment_id>/approve')
def mobile_admin_approve_enrollment(enrollment_id):
    from random import randint

    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    enrollment_res = (
        supabase.table("enrollment")
        .select("*")
        .eq("id", enrollment_id)
        .maybe_single()
        .execute()
    )

    enrollment = enrollment_res.data if enrollment_res and enrollment_res.data else None

    if not enrollment:
        return jsonify({
            "success": False,
            "message": "Enrollment not found."
        }), 404

    if enrollment.get("status") != "Pending":
        return jsonify({
            "success": False,
            "message": f"Cannot approve. Enrollment already {enrollment.get('status')}."
        }), 400

    supabase.table("enrollment").update({
        "status": "Approved"
    }).eq("id", enrollment_id).execute()

    existing_student_res = (
        supabase.table("admin_student")
        .select("*")
        .eq("enrollment_id", enrollment_id)
        .maybe_single()
        .execute()
    )

    existing_student = (
        existing_student_res.data
        if existing_student_res and existing_student_res.data
        else None
    )

    user_id = None

    if not existing_student:
        base = (enrollment.get("first_name") or "student").lower().replace(" ", "")
        username = f"{base}{randint(1000, 9999)}"

        check = supabase.table("users").select("id").eq("username", username).execute()

        while check.data:
            username = f"{base}{randint(1000, 9999)}"
            check = supabase.table("users").select("id").eq("username", username).execute()

        hashed_password = generate_password_hash("password123")

        new_user_res = supabase.table("users").insert({
            "first_name": enrollment.get("first_name"),
            "middle_name": enrollment.get("middle_name"),
            "surname": enrollment.get("last_name"),
            "age": enrollment.get("age"),
            "username": username,
            "password": hashed_password,
            "role": "Student",
            "is_active": True,
            "created_at": datetime.utcnow().isoformat()
        }).execute()

        if not new_user_res.data:
            return jsonify({
                "success": False,
                "message": "Failed to create student user account."
            }), 500

        user_id = new_user_res.data[0]["id"]

    else:
        existing_user_id = existing_student.get("user_id")

        check_user = None

        if existing_user_id:
            check_user_res = (
                supabase.table("users")
                .select("id")
                .eq("id", existing_user_id)
                .maybe_single()
                .execute()
            )

            check_user = check_user_res.data if check_user_res and check_user_res.data else None

        if check_user:
            user_id = existing_user_id
        else:
            existing_student = None

    def get_section(name):
        section_res = (
            supabase.table("section")
            .select("*")
            .eq("name", name)
            .maybe_single()
            .execute()
        )

        if section_res and section_res.data:
            return section_res.data

        return supabase.table("section").insert({
            "name": name
        }).execute().data[0]

    sec_a = get_section("A")
    sec_b = get_section("B")

    count_a = len(
        supabase.table("admin_student")
        .select("id")
        .eq("section_id", sec_a["id"])
        .execute()
        .data or []
    )

    count_b = len(
        supabase.table("admin_student")
        .select("id")
        .eq("section_id", sec_b["id"])
        .execute()
        .data or []
    )

    section_target = sec_a if count_a <= count_b else sec_b

    if not existing_student:
        supabase.table("admin_student").insert({
            "first_name": enrollment.get("first_name"),
            "last_name": enrollment.get("last_name"),
            "age": enrollment.get("age"),
            "gender": enrollment.get("gender"),
            "enrollment_id": enrollment_id,
            "user_id": user_id,
            "section": section_target["name"],
            "section_id": section_target["id"],
            "status": "Active",
            "created_at": datetime.utcnow().isoformat(),
            "enrolled_at": datetime.utcnow().isoformat()
        }).execute()
    else:
        supabase.table("admin_student").update({
            "section": section_target["name"],
            "section_id": section_target["id"],
            "status": "Active",
            "enrolled_at": datetime.utcnow().isoformat()
        }).eq("enrollment_id", enrollment_id).execute()

    return jsonify({
        "success": True,
        "message": "Enrollment approved successfully."
    }), 200


@app.post('/api/mobile/admin/enrollments/<int:enrollment_id>/reject')
def mobile_admin_reject_enrollment(enrollment_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    enrollment_res = (
        supabase.table("enrollment")
        .select("*")
        .eq("id", enrollment_id)
        .maybe_single()
        .execute()
    )

    enrollment = enrollment_res.data if enrollment_res and enrollment_res.data else None

    if not enrollment:
        return jsonify({
            "success": False,
            "message": "Enrollment not found."
        }), 404

    if enrollment.get("status") != "Pending":
        return jsonify({
            "success": False,
            "message": f"Cannot reject. Enrollment already {enrollment.get('status')}."
        }), 400

    supabase.table("enrollment").update({
        "status": "Rejected"
    }).eq("id", enrollment_id).execute()

    return jsonify({
        "success": True,
        "message": "Enrollment rejected."
    }), 200


@app.post('/api/mobile/admin/enrollments/<int:enrollment_id>/delete')
def mobile_admin_delete_enrollment(enrollment_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    enrollment_res = (
        supabase.table("enrollment")
        .select("id")
        .eq("id", enrollment_id)
        .maybe_single()
        .execute()
    )

    enrollment = enrollment_res.data if enrollment_res and enrollment_res.data else None

    if not enrollment:
        return jsonify({
            "success": False,
            "message": "Enrollment not found."
        }), 404

    supabase.table("enrollment").delete().eq("id", enrollment_id).execute()

    return jsonify({
        "success": True,
        "message": "Enrollment permanently deleted."
    }), 200


@app.post('/api/mobile/admin/enrollments/add')
def mobile_admin_add_enrollment():
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    first_name = (data.get("first_name") or "").strip()
    middle_name = (data.get("middle_name") or "").strip()
    last_name = (data.get("last_name") or "").strip()
    nickname = (data.get("nickname") or "").strip()
    birthday = (data.get("birthday") or "").strip()
    age = data.get("age")
    gender = (data.get("gender") or "").strip()
    street = (data.get("street") or "").strip()
    barangay = (data.get("barangay") or "").strip()

    mother_first_name = (data.get("mother_first_name") or "").strip()
    mother_middle_name = (data.get("mother_middle_name") or "").strip()
    mother_last_name = (data.get("mother_last_name") or "").strip()
    mother_occupation = (data.get("mother_occupation") or "").strip()
    mother_contact = (data.get("mother_contact") or "").strip()
    mother_street = (data.get("mother_street") or "").strip()
    mother_barangay = (data.get("mother_barangay") or "").strip()
    mother_education = (data.get("mother_education") or "").strip()
    mother_school = (data.get("mother_school") or "").strip()
    mother_year_graduated = (data.get("mother_year_graduated") or "").strip()

    father_first_name = (data.get("father_first_name") or "").strip()
    father_middle_name = (data.get("father_middle_name") or "").strip()
    father_last_name = (data.get("father_last_name") or "").strip()
    father_occupation = (data.get("father_occupation") or "").strip()
    father_contact = (data.get("father_contact") or "").strip()
    father_street = (data.get("father_street") or "").strip()
    father_barangay = (data.get("father_barangay") or "").strip()
    father_education = (data.get("father_education") or "").strip()
    father_school = (data.get("father_school") or "").strip()
    father_year_graduated = (data.get("father_year_graduated") or "").strip()

    guardian_first_name = (data.get("guardian_first_name") or "").strip()
    guardian_middle_name = (data.get("guardian_middle_name") or "").strip()
    guardian_last_name = (data.get("guardian_last_name") or "").strip()
    guardian_occupation = (data.get("guardian_occupation") or "").strip()
    guardian_contact = (data.get("guardian_contact") or "").strip()
    guardian_street = (data.get("guardian_street") or "").strip()
    guardian_barangay = (data.get("guardian_barangay") or "").strip()

    required = {
        "Child first name": first_name,
        "Child last name": last_name,
        "Birthday": birthday,
        "Age": age,
        "Gender": gender,
        "Street": street,
        "Barangay": barangay,
        "Mother first name": mother_first_name,
        "Mother last name": mother_last_name,
        "Mother occupation": mother_occupation,
        "Mother contact": mother_contact,
        "Father first name": father_first_name,
        "Father last name": father_last_name,
        "Father occupation": father_occupation,
        "Father contact": father_contact,
    }

    missing = [key for key, value in required.items() if value in [None, ""]]

    if missing:
        return jsonify({
            "success": False,
            "message": "Missing: " + ", ".join(missing)
        }), 400

    if not mother_contact.isdigit() or len(mother_contact) != 11:
        return jsonify({
            "success": False,
            "message": "Mother contact must be 11 digits."
        }), 400

    if not father_contact.isdigit() or len(father_contact) != 11:
        return jsonify({
            "success": False,
            "message": "Father contact must be 11 digits."
        }), 400

    if guardian_contact and (not guardian_contact.isdigit() or len(guardian_contact) != 11):
        return jsonify({
            "success": False,
            "message": "Guardian contact must be 11 digits."
        }), 400

    try:
        enrollment_res = supabase.table("enrollment").insert({
            "first_name": first_name,
            "middle_name": middle_name,
            "last_name": last_name,
            "nickname": nickname,
            "birthday": birthday,
            "age": age,
            "gender": gender,

            "street": street,
            "barangay": barangay,

            "mother_first_name": mother_first_name,
            "mother_middle_name": mother_middle_name,
            "mother_last_name": mother_last_name,
            "mother_occupation": mother_occupation,
            "mother_contact": mother_contact,
            "mother_street": mother_street,
            "mother_barangay": mother_barangay,
            "mother_education": mother_education,
            "mother_school": mother_school,
            "mother_year_graduated": mother_year_graduated,

            "father_first_name": father_first_name,
            "father_middle_name": father_middle_name,
            "father_last_name": father_last_name,
            "father_occupation": father_occupation,
            "father_contact": father_contact,
            "father_street": father_street,
            "father_barangay": father_barangay,
            "father_education": father_education,
            "father_school": father_school,
            "father_year_graduated": father_year_graduated,

            "guardian_first_name": guardian_first_name,
            "guardian_middle_name": guardian_middle_name,
            "guardian_last_name": guardian_last_name,
            "guardian_occupation": guardian_occupation,
            "guardian_contact": guardian_contact,
            "guardian_street": guardian_street,
            "guardian_barangay": guardian_barangay,

            "status": "Pending",
            "date_applied": datetime.utcnow().isoformat()
        }).execute()

        if not enrollment_res.data:
            return jsonify({
                "success": False,
                "message": "Failed to create enrollment."
            }), 500

        return jsonify({
            "success": True,
            "message": "Enrollment created successfully.",
            "enrollment": enrollment_res.data[0]
        }), 201

    except Exception as e:
        print("Mobile add enrollment error:", e)
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@app.post('/api/mobile/admin/students/<int:student_id>/archive')
def mobile_admin_archive_student(student_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    student_res = (
        supabase.table("admin_student")
        .select("id, status")
        .eq("id", student_id)
        .maybe_single()
        .execute()
    )

    student = student_res.data if student_res and student_res.data else None

    if not student:
        return jsonify({
            "success": False,
            "message": "Student not found."
        }), 404

    if student.get("status") != "Active":
        return jsonify({
            "success": False,
            "message": "Only active students can be archived."
        }), 400

    supabase.table("admin_student").update({
        "status": "Archived"
    }).eq("id", student_id).execute()

    return jsonify({
        "success": True,
        "message": "Student archived successfully."
    }), 200


@app.post('/api/mobile/admin/students/<int:student_id>/graduate')
def mobile_admin_graduate_student(student_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    student_res = (
        supabase.table("admin_student")
        .select("id, status")
        .eq("id", student_id)
        .maybe_single()
        .execute()
    )

    student = student_res.data if student_res and student_res.data else None

    if not student:
        return jsonify({
            "success": False,
            "message": "Student not found."
        }), 404

    if student.get("status") != "Active":
        return jsonify({
            "success": False,
            "message": "Only active students can be marked as graduated."
        }), 400

    supabase.table("admin_student").update({
        "status": "Graduated",
        "graduated_at": datetime.utcnow().isoformat()
    }).eq("id", student_id).execute()

    return jsonify({
        "success": True,
        "message": "Student marked as graduated."
    }), 200


@app.post('/api/mobile/admin/students/<int:student_id>/delete')
def mobile_admin_delete_graduated_student(student_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    student_res = (
        supabase.table("admin_student")
        .select("*")
        .eq("id", student_id)
        .maybe_single()
        .execute()
    )

    student = student_res.data if student_res and student_res.data else None

    if not student:
        return jsonify({
            "success": False,
            "message": "Student not found."
        }), 404

    if student.get("status") != "Graduated":
        return jsonify({
            "success": False,
            "message": "Only graduated students can be deleted from this page."
        }), 400

    user_id = student.get("user_id")

    supabase.table("admin_student").delete().eq("id", student_id).execute()

    if user_id:
        supabase.table("users").delete().eq("id", user_id).execute()

    return jsonify({
        "success": True,
        "message": "Student deleted successfully."
    }), 200

@app.post('/api/mobile/admin/student-accounts/<int:user_id>/activate')
def mobile_admin_activate_student_account(user_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    user_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", user_id)
        .maybe_single()
        .execute()
    )

    student_user = user_res.data if user_res and user_res.data else None

    if not student_user:
        return jsonify({
            "success": False,
            "message": "Student account not found."
        }), 404

    if student_user.get("role") != "Student":
        return jsonify({
            "success": False,
            "message": "Only student accounts can be activated."
        }), 400

    supabase.table("users").update({
        "is_active": True
    }).eq("id", user_id).execute()

    return jsonify({
        "success": True,
        "message": "Student account activated."
    }), 200


@app.post('/api/mobile/admin/student-accounts/<int:user_id>/deactivate')
def mobile_admin_deactivate_student_account(user_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    user_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", user_id)
        .maybe_single()
        .execute()
    )

    student_user = user_res.data if user_res and user_res.data else None

    if not student_user:
        return jsonify({
            "success": False,
            "message": "Student account not found."
        }), 404

    if student_user.get("role") != "Student":
        return jsonify({
            "success": False,
            "message": "Only student accounts can be deactivated."
        }), 400

    supabase.table("users").update({
        "is_active": False
    }).eq("id", user_id).execute()

    return jsonify({
        "success": True,
        "message": "Student account deactivated."
    }), 200


@app.post('/api/mobile/admin/student-accounts/<int:user_id>/delete')
def mobile_admin_delete_student_account(user_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    user_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", user_id)
        .maybe_single()
        .execute()
    )

    student_user = user_res.data if user_res and user_res.data else None

    if not student_user:
        return jsonify({
            "success": False,
            "message": "Student account not found."
        }), 404

    if student_user.get("role") != "Student":
        return jsonify({
            "success": False,
            "message": "Only student accounts can be deleted here."
        }), 400

    # Because admin_student.user_id has ON DELETE CASCADE,
    # deleting the user may also delete the linked admin_student row.
    supabase.table("users").delete().eq("id", user_id).execute()

    return jsonify({
        "success": True,
        "message": "Student account deleted successfully."
    }), 200


@app.post('/api/mobile/admin/student-accounts/<int:user_id>/update')
def mobile_admin_update_student_account(user_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    user_res = (
        supabase.table("users")
        .select("*")
        .eq("id", user_id)
        .maybe_single()
        .execute()
    )

    student_user = user_res.data if user_res and user_res.data else None

    if not student_user:
        return jsonify({
            "success": False,
            "message": "Student account not found."
        }), 404

    if student_user.get("role") != "Student":
        return jsonify({
            "success": False,
            "message": "Only student accounts can be edited here."
        }), 400

    username = (data.get("username") or "").strip()
    password = data.get("password") or ""

    if not username:
        return jsonify({
            "success": False,
            "message": "Username is required."
        }), 400

    if not password:
        return jsonify({
            "success": False,
            "message": "New password is required."
        }), 400

    if len(password) < 6:
        return jsonify({
            "success": False,
            "message": "Password must be at least 6 characters."
        }), 400

    username_matches = (
        supabase.table("users")
        .select("id")
        .eq("username", username)
        .execute()
        .data
    ) or []

    for match in username_matches:
        if match.get("id") != user_id:
            return jsonify({
                "success": False,
                "message": "Username already exists."
            }), 400

    try:
        supabase.table("users").update({
            "username": username,
            "password": generate_password_hash(password)
        }).eq("id", user_id).execute()

        return jsonify({
            "success": True,
            "message": "Student account updated successfully."
        }), 200

    except Exception as e:
        print("Mobile update student account error:", e)
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@app.post('/api/mobile/admin/students/<int:student_id>/restore')
def mobile_admin_restore_archived_student(student_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    student_res = (
        supabase.table("admin_student")
        .select("id, status")
        .eq("id", student_id)
        .maybe_single()
        .execute()
    )

    student = student_res.data if student_res and student_res.data else None

    if not student:
        return jsonify({
            "success": False,
            "message": "Student not found."
        }), 404

    if student.get("status") != "Archived":
        return jsonify({
            "success": False,
            "message": "Only archived students can be restored."
        }), 400

    supabase.table("admin_student").update({
        "status": "Active"
    }).eq("id", student_id).execute()

    return jsonify({
        "success": True,
        "message": "Student restored successfully."
    }), 200


@app.post('/api/mobile/admin/students/<int:student_id>/delete-permanent')
def mobile_admin_delete_archived_student_permanent(student_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    student_res = (
        supabase.table("admin_student")
        .select("*")
        .eq("id", student_id)
        .maybe_single()
        .execute()
    )

    student = student_res.data if student_res and student_res.data else None

    if not student:
        return jsonify({
            "success": False,
            "message": "Student not found."
        }), 404

    if student.get("status") != "Archived":
        return jsonify({
            "success": False,
            "message": "Only archived students can be permanently deleted."
        }), 400

    user_id = student.get("user_id")

    supabase.table("admin_student").delete().eq("id", student_id).execute()

    if user_id:
        supabase.table("users").delete().eq("id", user_id).execute()

    return jsonify({
        "success": True,
        "message": "Student permanently deleted."
    }), 200


@app.post('/api/mobile/admin/reports/<int:report_id>/delete')
def mobile_admin_delete_report(report_id):
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("id, role")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    report_res = (
        supabase.table("reports")
        .select("id")
        .eq("id", report_id)
        .maybe_single()
        .execute()
    )

    report = report_res.data if report_res and report_res.data else None

    if not report:
        return jsonify({
            "success": False,
            "message": "Report not found."
        }), 404

    supabase.table("reports").delete().eq("id", report_id).execute()

    return jsonify({
        "success": True,
        "message": "Report deleted successfully."
    }), 200


@app.post('/api/mobile/admin/profile/update')
def mobile_admin_update_profile():
    data = request.get_json(silent=True) or {}
    requester_id = data.get("requester_id")

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    requester_res = (
        supabase.table("users")
        .select("*")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    requester = requester_res.data if requester_res and requester_res.data else None

    if not requester or requester.get("role") not in ["Admin", "SuperAdmin"]:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Admin only."
        }), 403

    first_name = (data.get("first_name") or "").strip()
    middle_name = (data.get("middle_name") or "").strip()
    surname = (data.get("surname") or "").strip()
    gender = (data.get("gender") or "").strip()
    mobile = (data.get("mobile") or "").strip()
    age = data.get("age")
    birth_date = (data.get("birth_date") or "").strip()
    barangay = (data.get("barangay") or "").strip()
    street = (data.get("street") or "").strip()

    required = {
        "First name": first_name,
        "Surname": surname,
        "Gender": gender,
        "Age": age,
        "Birth date": birth_date,
    }

    missing = [key for key, value in required.items() if value in [None, ""]]

    if missing:
        return jsonify({
            "success": False,
            "message": "Missing: " + ", ".join(missing)
        }), 400

    if mobile and (not mobile.isdigit() or len(mobile) != 11):
        return jsonify({
            "success": False,
            "message": "Mobile number must be 11 digits."
        }), 400

    try:
        supabase.table("users").update({
            "first_name": first_name,
            "middle_name": middle_name,
            "surname": surname,
            "age": age,
        }).eq("id", requester_id).execute()

        details_res = (
            supabase.table("admin_details")
            .select("id")
            .eq("user_id", requester_id)
            .maybe_single()
            .execute()
        )

        existing_details = details_res.data if details_res and details_res.data else None

        details_payload = {
            "user_id": requester_id,
            "birth_date": birth_date,
            "mobile": mobile,
            "age": age,
            "barangay": barangay,
            "street": street,
            "gender": gender,
        }

        if existing_details:
            supabase.table("admin_details").update(details_payload).eq(
                "user_id", requester_id
            ).execute()
        else:
            details_payload["created_at"] = datetime.utcnow().isoformat()
            supabase.table("admin_details").insert(details_payload).execute()

        return jsonify({
            "success": True,
            "message": "Profile updated successfully."
        }), 200

    except Exception as e:
        print("Mobile update admin profile error:", e)
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

@app.post('/api/mobile/teacher/attendance/save')
def mobile_teacher_save_attendance():
    data = request.get_json(silent=True) or {}

    requester_id = data.get("requester_id")
    selected_date = (data.get("date") or "").strip()
    records = data.get("records") or []

    if not requester_id:
        return jsonify({
            "success": False,
            "message": "Missing requester ID."
        }), 400

    if not selected_date:
        return jsonify({
            "success": False,
            "message": "Missing attendance date."
        }), 400

    teacher_res = (
        supabase.table("teachers")
        .select("id, first_name, surname, username, status")
        .eq("id", requester_id)
        .maybe_single()
        .execute()
    )

    teacher = teacher_res.data if teacher_res and teacher_res.data else None

    if not teacher:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Teacher account not found."
        }), 403

    if teacher.get("status") == "Archived":
        return jsonify({
            "success": False,
            "message": "Teacher account is archived."
        }), 403

    if not isinstance(records, list) or len(records) == 0:
        return jsonify({
            "success": False,
            "message": "No attendance records submitted."
        }), 400

    recorded_by = f"{teacher.get('first_name', '')} {teacher.get('surname', '')}".strip()
    if not recorded_by:
        recorded_by = teacher.get("username") or "Teacher"

    saved_count = 0

    try:
        for item in records:
            enrollment_id = item.get("enrollment_id")
            status = (item.get("status") or "").strip()

            if not enrollment_id or status not in ["Present", "Absent"]:
                continue

            # Remove existing record for same student/date first
            supabase.table("attendance").delete() \
                .eq("student_id", enrollment_id) \
                .eq("date", selected_date) \
                .execute()

            supabase.table("attendance").insert({
                "student_id": enrollment_id,
                "date": selected_date,
                "status": status,
                "recorded_by": recorded_by,
                "created_at": datetime.utcnow().isoformat()
            }).execute()

            saved_count += 1

        return jsonify({
            "success": True,
            "message": f"Attendance saved successfully. ({saved_count} record/s)"
        }), 200

    except Exception as e:
        print("Mobile teacher save attendance error:", e)
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


@app.post('/api/mobile/teacher/reports/submit')
def mobile_teacher_submit_report():
    data = request.get_json(silent=True) or {}

    requester_id = data.get("requester_id")
    requester_username = (data.get("requester_username") or "").strip()
    admin_student_id = data.get("admin_student_id")
    report_type = (data.get("report_type") or "").strip()
    content = (data.get("content") or "").strip()

    if not requester_id and not requester_username:
        return jsonify({
            "success": False,
            "message": "Missing teacher session."
        }), 400

    if not admin_student_id:
        return jsonify({
            "success": False,
            "message": "Please select a student."
        }), 400

    if not report_type:
        return jsonify({
            "success": False,
            "message": "Please select a report type."
        }), 400

    if not content:
        return jsonify({
            "success": False,
            "message": "Report content is required."
        }), 400

    teacher = None

    if requester_id:
        teacher_res = (
            supabase.table("teachers")
            .select("*")
            .eq("id", requester_id)
            .maybe_single()
            .execute()
        )
        teacher = teacher_res.data if teacher_res and teacher_res.data else None

    if not teacher and requester_username:
        teacher_res = (
            supabase.table("teachers")
            .select("*")
            .eq("username", requester_username)
            .maybe_single()
            .execute()
        )
        teacher = teacher_res.data if teacher_res and teacher_res.data else None

    if not teacher:
        return jsonify({
            "success": False,
            "message": "Unauthorized. Teacher account not found."
        }), 403

    if teacher.get("status") == "Archived":
        return jsonify({
            "success": False,
            "message": "Teacher account is archived."
        }), 403

    student_res = (
        supabase.table("admin_student")
        .select("*")
        .eq("id", admin_student_id)
        .maybe_single()
        .execute()
    )

    admin_student = student_res.data if student_res and student_res.data else None

    if not admin_student:
        return jsonify({
            "success": False,
            "message": "Student not found in admin_student table."
        }), 404

    report_type_labels = {
        "progress": "Learning Progress",
        "attendance": "Attendance Summary",
        "behavior": "Behavior Notes"
    }

    activity_name = report_type_labels.get(report_type, report_type)

    try:
        report_res = supabase.table("reports").insert({
            "teacher_id": teacher["id"],
            "student_id": admin_student["id"],
            "activity_name": activity_name,
            "submitted_at": datetime.utcnow().isoformat(),
            "content": content,
            "report_type": report_type,
            "remarks": ""
        }).execute()

        if not report_res.data:
            return jsonify({
                "success": False,
                "message": "Failed to submit report."
            }), 500

        return jsonify({
            "success": True,
            "message": "Report submitted successfully.",
            "report": report_res.data[0]
        }), 201

    except Exception as e:
        print("Mobile teacher submit report error:", e)
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# -------------------------------
# API Endpoint example
# -------------------------------
@app.route('/api/students')
@superadmin_required
def api_students():

    res = supabase.table("students").select("*").execute()
    students = res.data or []

    return {
        "students": [
            {
                "id": s["id"],
                "student_id": s.get("student_id"),
                "name": s.get("name"),
                "address": s.get("address"),
                "age": s.get("age"),
                "year_enrolled": s.get("year_enrolled"),
                "graduated": s.get("graduated")
            }
            for s in students
        ]
    }


# -------------------------------
# RUN APP
# -------------------------------
if __name__ == '__main__':
    app.run(host='0.0.0.0',debug=True)
