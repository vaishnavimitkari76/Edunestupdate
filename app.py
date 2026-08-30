from flask import Flask, request, render_template, redirect, session, send_from_directory, url_for, jsonify
import os
from datetime import datetime, date, timedelta
from werkzeug.utils import secure_filename
from flask_mysqldb import MySQL

# =========================================================
# FLASK SETUP
# =========================================================

app = Flask(__name__)

app.secret_key = "edunest123"

# =========================================================
# PROFILE PHOTO UPLOAD
# =========================================================

UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


# =========================================================
# MYSQL CONFIGURATION
# =========================================================

app.config["MYSQL_HOST"] = "127.0.0.1"
app.config["MYSQL_USER"] = "root"
app.config["MYSQL_PASSWORD"] = ""
app.config["MYSQL_DB"] = "edunest"

mysql = MySQL(app)


# =========================================================
# AUTOMATIC STUDY STREAK
# =========================================================

def update_user_activity(username):

    today = date.today()

    cur = mysql.connection.cursor()

    cur.execute(
        """
        SELECT current_streak, best_streak, last_activity
        FROM study_streak
        WHERE username=%s
        """,
        (username,)
    )

    data = cur.fetchone()

    if data is None:

        cur.execute(
            """
            INSERT INTO study_streak
            (username, current_streak, best_streak, last_activity)
            VALUES (%s, %s, %s, %s)
            """,
            (username, 1, 1, today)
        )

    else:

        current_streak = data[0]
        best_streak = data[1]
        last_activity = data[2]

        if last_activity == today:

            cur.close()
            return

        elif last_activity == today - timedelta(days=1):

            current_streak += 1

        else:

            current_streak = 1

        if current_streak > best_streak:
            best_streak = current_streak

        cur.execute(
            """
            UPDATE study_streak
            SET current_streak=%s,
                best_streak=%s,
                last_activity=%s
            WHERE username=%s
            """,
            (
                current_streak,
                best_streak,
                today,
                username
            )
        )

    mysql.connection.commit()
    cur.close()

# =========================================================
# AUTOMATIC ACHIEVEMENT SYSTEM
# =========================================================

def check_achievements(username):

    cur = None

    try:

        cur = mysql.connection.cursor()

        # =================================================
        # NOTES
        # =================================================

        note_count = 0

        try:

            cur.execute(
                """
                SELECT COUNT(*)
                FROM notes
                WHERE username=%s
                """,
                (username,)
            )

            result = cur.fetchone()

            if result:
                note_count = int(result[0] or 0)

        except Exception as e:

            print(
                "Achievement - Notes skipped:",
                e
            )


        # =================================================
        # ASSIGNMENTS
        # =================================================

        assignment_count = 0
        completed_assignments = 0

        try:

            cur.execute(
                """
                SELECT COUNT(*)
                FROM assignments
                WHERE username=%s
                """,
                (username,)
            )

            result = cur.fetchone()

            if result:
                assignment_count = int(
                    result[0] or 0
                )


            cur.execute(
                """
                SELECT COUNT(*)
                FROM assignments
                WHERE username=%s
                AND LOWER(status)=LOWER('Completed')
                """,
                (username,)
            )

            result = cur.fetchone()

            if result:
                completed_assignments = int(
                    result[0] or 0
                )

        except Exception as e:

            print(
                "Achievement - Assignments skipped:",
                e
            )


        # =================================================
        # DAILY MISSIONS
        # =================================================

        mission_count = 0
        completed_missions = 0

        try:

            cur.execute(
                """
                SELECT COUNT(*)
                FROM daily_missions
                WHERE username=%s
                """,
                (username,)
            )

            result = cur.fetchone()

            if result:
                mission_count = int(
                    result[0] or 0
                )


            cur.execute(
                """
                SELECT COUNT(*)
                FROM daily_missions
                WHERE username=%s
                AND is_completed=1
                """,
                (username,)
            )

            result = cur.fetchone()

            if result:
                completed_missions = int(
                    result[0] or 0
                )

        except Exception as e:

            print(
                "Achievement - Missions skipped:",
                e
            )


        # =================================================
        # STUDY STREAK
        # =================================================

        current_streak = 0
        best_streak = 0

        try:

            cur.execute(
                """
                SELECT
                    current_streak,
                    best_streak
                FROM study_streak
                WHERE username=%s
                LIMIT 1
                """,
                (username,)
            )

            result = cur.fetchone()

            if result:

                current_streak = int(
                    result[0] or 0
                )

                best_streak = int(
                    result[1] or 0
                )

        except Exception as e:

            print(
                "Achievement - Streak skipped:",
                e
            )


        # =================================================
        # ATTENDANCE
        # =================================================

        attendance_percentage = 0

        try:

            cur.execute(
                """
                SELECT
                    COALESCE(SUM(attended),0),
                    COALESCE(SUM(total),0)
                FROM attendance
                WHERE username=%s
                """,
                (username,)
            )

            result = cur.fetchone()

            if result:

                attended = float(
                    result[0] or 0
                )

                total = float(
                    result[1] or 0
                )

                if total > 0:

                    attendance_percentage = (
                        attended / total
                    ) * 100

        except Exception as e:

            print(
                "Achievement - Attendance skipped:",
                e
            )


        # =================================================
        # TOTAL ACTIVITY
        # =================================================

        total_activity = (
            mission_count
            + assignment_count
            + note_count
        )


        # =================================================
        # BADGE UNLOCK
        #
        # Uses the structure expected by your
        # /achievements route:
        # username + badge_code
        # =================================================

        def unlock(badge_code):

            try:

                cur.execute(
                    """
                    INSERT IGNORE INTO user_achievements
                    (
                        username,
                        badge_code
                    )
                    VALUES (%s,%s)
                    """,
                    (
                        username,
                        badge_code
                    )
                )

            except Exception as e:

                print(
                    "Achievement badge skipped:",
                    badge_code,
                    e
                )


        # =================================================
        # BADGES
        # =================================================

        if total_activity >= 1:

            unlock("first_step")


        if mission_count >= 10:

            unlock("mission_master")


        if current_streak >= 7:

            unlock("seven_day_warrior")


        if completed_assignments >= 5:

            unlock("assignment_ace")


        if note_count >= 10:

            unlock("note_master")


        if attendance_percentage >= 85:

            unlock("attendance_star")


        if total_activity >= 25:

            unlock("productivity_pro")


        # =================================================
        # EDUNEST CHAMPION
        # =================================================

        try:

            cur.execute(
                """
                SELECT COUNT(*)
                FROM user_achievements
                WHERE username=%s
                AND badge_code!='edunest_champion'
                """,
                (username,)
            )

            result = cur.fetchone()

            unlocked_other_badges = int(
                result[0] or 0
            ) if result else 0

            if unlocked_other_badges >= 5:

                unlock("edunest_champion")

        except Exception as e:

            print(
                "Achievement - Champion skipped:",
                e
            )


        mysql.connection.commit()

        print(
            "Achievements checked successfully for:",
            username
        )


    except Exception as e:

        print(
            "Achievement system error:",
            e
        )

        try:
            mysql.connection.rollback()
        except Exception:
            pass


    finally:

        if cur:

            try:
                cur.close()
            except Exception:
                pass

        # -------------------------------------------------
        # Daily Missions
        # -------------------------------------------------

        completed_missions = 0

        try:

            cur.execute(
                """
                SELECT COUNT(*)
                FROM daily_missions
                WHERE username=%s
                AND is_completed=1
                """,
                (username,)
            )

            completed_missions = int(
                cur.fetchone()[0] or 0
            )

        except Exception as e:

            print(
                "Achievement missions skipped:",
                e
            )


        # -------------------------------------------------
        # Study Streak
        # -------------------------------------------------

        current_streak = 0
        best_streak = 0

        try:

            cur.execute(
                """
                SELECT
                    current_streak,
                    best_streak
                FROM study_streak
                WHERE username=%s
                LIMIT 1
                """,
                (username,)
            )

            streak = cur.fetchone()

            if streak:

                current_streak = int(
                    streak[0] or 0
                )

                best_streak = int(
                    streak[1] or 0
                )

        except Exception as e:

            print(
                "Achievement streak skipped:",
                e
            )


        # -------------------------------------------------
        # Safe achievement helper
        # -------------------------------------------------

        def add_achievement(
            achievement_name,
            description
        ):

            try:

                cur.execute(
                    """
                    SELECT id
                    FROM user_achievements
                    WHERE username=%s
                    AND achievement_name=%s
                    LIMIT 1
                    """,
                    (
                        username,
                        achievement_name
                    )
                )

                already_exists = cur.fetchone()

                if already_exists:
                    return

                cur.execute(
                    """
                    INSERT INTO user_achievements
                    (
                        username,
                        achievement_name,
                        description
                    )
                    VALUES (%s,%s,%s)
                    """,
                    (
                        username,
                        achievement_name,
                        description
                    )
                )

            except Exception as e:

                print(
                    "Achievement insert skipped:",
                    e
                )


# =========================================================
# DAILY MISSION
# =========================================================

@app.route("/daily-mission")
def daily_mission():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    from datetime import date

    today = date.today()

    cur = mysql.connection.cursor()

    # Get today's missions
    cur.execute(
        """
        SELECT
            id,
            username,
            mission_text,
            mission_date,
            is_completed
        FROM daily_missions
        WHERE username=%s
        AND mission_date=%s
        ORDER BY id DESC
        """,
        (
            username,
            today
        )
    )

    missions = cur.fetchall()

    # Total missions
    total_missions = len(missions)

    # Completed missions
    completed_missions = sum(
        1
        for mission in missions
        if int(mission[4] or 0) == 1
    )

    # Pending missions
    pending_missions = (
        total_missions -
        completed_missions
    )

    # Completion percentage
    if total_missions > 0:

        mission_percentage = round(
            (
                completed_missions /
                total_missions
            ) * 100
        )

    else:

        mission_percentage = 0

    cur.close()

    return render_template(
        "daily-mission.html",
        missions=missions,
        total_missions=total_missions,
        completed_missions=completed_missions,
        pending_missions=pending_missions,
        mission_percentage=mission_percentage
    )


# =========================================================
# ADD DAILY MISSION
# =========================================================

@app.route("/add-daily-mission", methods=["POST"])
def add_daily_mission():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    mission_text = request.form.get(
        "mission_text",
        ""
    ).strip()

    if not mission_text:
        return redirect("/daily-mission")

    from datetime import date

    today = date.today()

    cur = mysql.connection.cursor()

    cur.execute(
        """
        INSERT INTO daily_missions
        (
            username,
            mission_text,
            mission_date,
            is_completed
        )
        VALUES (%s, %s, %s, 0)
        """,
        (
            username,
            mission_text,
            today
        )
    )

    mysql.connection.commit()

    cur.close()

    try:
        update_user_activity(username)
        check_achievements(username)
    except Exception:
        pass

    return redirect("/daily-mission")


# =========================================================
# COMPLETE DAILY MISSION
# =========================================================

@app.route("/complete-mission/<int:id>")
def complete_mission(id):

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    cur.execute(
        """
        UPDATE daily_missions
        SET is_completed=1
        WHERE id=%s
        AND username=%s
        """,
        (
            id,
            username
        )
    )

    mysql.connection.commit()

    cur.close()

    try:
        update_user_activity(username)
        check_achievements(username)
    except Exception:
        pass

    return redirect("/daily-mission")


# =========================================================
# DELETE DAILY MISSION
# =========================================================

@app.route("/delete-mission/<int:id>")
def delete_mission(id):

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    cur.execute(
        """
        DELETE FROM daily_missions
        WHERE id=%s
        AND username=%s
        """,
        (
            id,
            username
        )
    )

    mysql.connection.commit()

    cur.close()

    return redirect("/daily-mission")

       
# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():

    return render_template("index.html")


# =========================================================
# REGISTER
# =========================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        fullname = request.form["fullname"]
        email = request.form["email"]
        username = request.form["username"]
        password = request.form["password"]

        cur = mysql.connection.cursor()

        cur.execute(
            """
            INSERT INTO users
            (fullname, email, username, password)
            VALUES (%s, %s, %s, %s)
            """,
            (
                fullname,
                email,
                username,
                password
            )
        )

        mysql.connection.commit()

        cur.close()

        return redirect("/")

    return render_template("register.html")


# =========================================================
# LOGIN
# =========================================================

@app.route("/login", methods=["POST"])
def login_user():

    username = request.form["username"]
    password = request.form["password"]

    cur = mysql.connection.cursor()

    cur.execute(
        """
        SELECT *
        FROM users
        WHERE username=%s
        AND password=%s
        """,
        (
            username,
            password
        )
    )

    user = cur.fetchone()

    cur.close()

    if user:

        session["username"] = username

        update_user_activity(username)
        check_achievements(username)

        return redirect("/dashboard")

    return "Invalid Username or Password"


# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
def dashboard():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    # -------------------------
    # ATTENDANCE
    # -------------------------

    cur.execute(
        """
        SELECT SUM(attended), SUM(total)
        FROM attendance
        WHERE username=%s
        """,
        (username,)
    )

    attendance_data = cur.fetchone()

    if (
        attendance_data
        and attendance_data[1]
    ):

        attendance_percentage = round(
            (
                attendance_data[0]
                / attendance_data[1]
            ) * 100,
            1
        )

    else:

        attendance_percentage = 0

    # -------------------------
    # ASSIGNMENTS
    # -------------------------

    cur.execute(
        """
        SELECT COUNT(*)
        FROM assignments
        WHERE username=%s
        AND status!='Completed'
        """,
        (username,)
    )

    pending_assignments = cur.fetchone()[0]

    # -------------------------
    # REMINDERS
    # -------------------------

    cur.execute(
        """
        SELECT COUNT(*)
        FROM reminders
        WHERE username=%s
        AND status!='Completed'
        """,
        (username,)
    )

    upcoming_reminders = cur.fetchone()[0]

      # -------------------------
    # PERCENTAGE
    # -------------------------

    overall_percentage = 0

    try:
        cur.execute(
            """
            SELECT percentage
            FROM percentage
            WHERE `username`=%s
            """,
            (username,)
        )

        percentage_data = cur.fetchall()

        if percentage_data:

            total_percentage = sum(
                float(row[0] or 0)
                for row in percentage_data
            )

            overall_percentage = round(
                total_percentage / len(percentage_data),
                1
            )

    except Exception as e:

        print("Dashboard percentage skipped:", e)

        overall_percentage = 0
    # -------------------------
    # STREAK
    # -------------------------

    cur.execute(
        """
        SELECT current_streak, best_streak
        FROM study_streak
        WHERE username=%s
        """,
        (username,)
    )

    streak_data = cur.fetchone()

    if streak_data:

        current_streak = streak_data[0]
        best_streak = streak_data[1]

    else:

        current_streak = 0
        best_streak = 0

    # -------------------------
    # ACHIEVEMENTS
    # -------------------------

    cur.execute(
        """
        SELECT COUNT(*)
        FROM user_achievements
        WHERE username=%s
        """,
        (username,)
    )

    achievement_count = cur.fetchone()[0]

    cur.close()

    return render_template(
        "dashboard.html",
        username=username,
        attendance_percentage=attendance_percentage,
        pending_assignments=pending_assignments,
        upcoming_reminders=upcoming_reminders,
        overall_percentage=overall_percentage,
        current_streak=current_streak,
        best_streak=best_streak,
        achievement_count=achievement_count
    )


# =========================================================
# NOTES - FULL WORKING BACKEND
# =========================================================

@app.route("/notes")
def notes():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    # Get logged-in user's ID
    cur.execute(
        "SELECT id FROM users WHERE username=%s",
        (username,)
    )

    user = cur.fetchone()

    if not user:
        cur.close()
        session.clear()
        return redirect("/")

    user_id = user[0]

    # Get user's notes
    cur.execute(
        """
        SELECT
            id,
            user_id,
            title,
            content,
            subject,
            created_at,
            image_file,
            attachment_file,
            is_pinned
        FROM notes
        WHERE user_id=%s
        ORDER BY is_pinned DESC, id DESC
        """,
        (user_id,)
    )

    notes_data = cur.fetchall()

    # Count attachments
    cur.execute(
        """
        SELECT COUNT(*)
        FROM notes
        WHERE user_id=%s
        AND (
            image_file IS NOT NULL
            OR attachment_file IS NOT NULL
        )
        """,
        (user_id,)
    )

    attachment_count = cur.fetchone()[0]

    cur.close()

    return render_template(
        "notes.html",
        notes=notes_data,
        attachment_count=attachment_count
    )


# =========================================================
# ADD NOTE
# =========================================================

@app.route("/add_note", methods=["POST"])
def add_note():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    title = request.form.get("title", "").strip()
    subject = request.form.get("subject", "").strip()
    content = request.form.get("description", "").strip()

    image_file = request.files.get("image_file")
    attachment_file = request.files.get("attachment_file")

    if not title:
        return redirect("/notes")

    # Get user ID
    cur = mysql.connection.cursor()

    cur.execute(
        "SELECT id FROM users WHERE username=%s",
        (username,)
    )

    user = cur.fetchone()

    if not user:
        cur.close()
        return redirect("/")

    user_id = user[0]

    # -----------------------------------------------------
    # CREATE UPLOAD FOLDERS
    # -----------------------------------------------------

    notes_folder = os.path.join(
        app.config["UPLOAD_FOLDER"],
        "notes"
    )

    images_folder = os.path.join(
        notes_folder,
        "images"
    )

    files_folder = os.path.join(
        notes_folder,
        "files"
    )

    os.makedirs(images_folder, exist_ok=True)
    os.makedirs(files_folder, exist_ok=True)

    image_filename = None
    attachment_filename = None

    # -----------------------------------------------------
    # IMAGE UPLOAD
    # -----------------------------------------------------

    if image_file and image_file.filename:

        original_name = secure_filename(
            image_file.filename
        )

        if original_name and allowed_file(original_name):

            extension = original_name.rsplit(
                ".",
                1
            )[1].lower()

            image_filename = (
                username
                + "_"
                + datetime.now().strftime(
                    "%Y%m%d%H%M%S%f"
                )
                + "."
                + extension
            )

            image_file.save(
                os.path.join(
                    images_folder,
                    image_filename
                )
            )

    # -----------------------------------------------------
    # DOCUMENT ATTACHMENT
    # -----------------------------------------------------

    if attachment_file and attachment_file.filename:

        original_name = secure_filename(
            attachment_file.filename
        )

        if "." in original_name:

            extension = original_name.rsplit(
                ".",
                1
            )[1].lower()

            allowed_documents = {
                "pdf",
                "doc",
                "docx",
                "txt"
            }

            if extension in allowed_documents:

                attachment_filename = (
                    username
                    + "_"
                    + datetime.now().strftime(
                        "%Y%m%d%H%M%S%f"
                    )
                    + "."
                    + extension
                )

                attachment_file.save(
                    os.path.join(
                        files_folder,
                        attachment_filename
                    )
                )

    # -----------------------------------------------------
    # SAVE NOTE
    # -----------------------------------------------------

    cur.execute(
        """
        INSERT INTO notes
        (
            user_id,
            title,
            content,
            subject,
            image_file,
            attachment_file,
            is_pinned
        )
        VALUES (%s, %s, %s, %s, %s, %s, 0)
        """,
        (
            user_id,
            title,
            content,
            subject,
            image_filename,
            attachment_filename
        )
    )

    mysql.connection.commit()

    cur.close()

    # Update activity safely
    try:
        update_user_activity(username)
        check_achievements(username)
    except Exception:
        pass

    return redirect("/notes")


# =========================================================
# DELETE NOTE
# =========================================================

@app.route("/delete_note/<int:id>")
def delete_note(id):

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    # Get user ID
    cur.execute(
        "SELECT id FROM users WHERE username=%s",
        (username,)
    )

    user = cur.fetchone()

    if not user:
        cur.close()
        return redirect("/")

    user_id = user[0]

    # Get attached files before deleting
    cur.execute(
        """
        SELECT image_file, attachment_file
        FROM notes
        WHERE id=%s
        AND user_id=%s
        """,
        (id, user_id)
    )

    note = cur.fetchone()

    if note:

        image_filename = note[0]
        attachment_filename = note[1]

        # Delete database record
        cur.execute(
            """
            DELETE FROM notes
            WHERE id=%s
            AND user_id=%s
            """,
            (id, user_id)
        )

        mysql.connection.commit()

        # Delete image from disk
        if image_filename:

            image_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                "notes",
                "images",
                image_filename
            )

            if os.path.exists(image_path):
                os.remove(image_path)

        # Delete attachment from disk
        if attachment_filename:

            attachment_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                "notes",
                "files",
                attachment_filename
            )

            if os.path.exists(attachment_path):
                os.remove(attachment_path)

    cur.close()

    return redirect("/notes")


# =========================================================
# PIN / UNPIN NOTE
# =========================================================

@app.route("/toggle_pin_note/<int:id>")
def toggle_pin_note(id):

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    cur.execute(
        "SELECT id FROM users WHERE username=%s",
        (username,)
    )

    user = cur.fetchone()

    if not user:
        cur.close()
        return redirect("/")

    user_id = user[0]

    # Get current pin status
    cur.execute(
        """
        SELECT is_pinned
        FROM notes
        WHERE id=%s
        AND user_id=%s
        """,
        (id, user_id)
    )

    note = cur.fetchone()

    if note:

        current_status = int(note[0] or 0)

        new_status = 0 if current_status == 1 else 1

        cur.execute(
            """
            UPDATE notes
            SET is_pinned=%s
            WHERE id=%s
            AND user_id=%s
            """,
            (
                new_status,
                id,
                user_id
            )
        )

        mysql.connection.commit()

    cur.close()

    return redirect("/notes")

# =========================================================
# PROFILE
# =========================================================

@app.route("/profile", methods=["GET", "POST"])
def profile():

    if "username" not in session:
        return redirect("/")

    current_username = session["username"]

    cur = mysql.connection.cursor()

    # =====================================================
    # GET CURRENT USER
    # =====================================================

    cur.execute(
        """
        SELECT
            id,
            fullname,
            email,
            username,
            course,
            year,
            created_at
        FROM users
        WHERE username=%s
        LIMIT 1
        """,
        (current_username,)
    )

    user = cur.fetchone()

    if not user:
        cur.close()
        session.clear()
        return redirect("/")

    user_id = user[0]

    # =====================================================
    # SAVE PROFILE
    # =====================================================

    if request.method == "POST":

        fullname = request.form.get(
            "fullname", ""
        ).strip()

        email = request.form.get(
            "email", ""
        ).strip()

        new_username = request.form.get(
            "username", ""
        ).strip()

        course = request.form.get(
            "course", ""
        ).strip()

        year = request.form.get(
            "year", ""
        ).strip()

        if not fullname or not email or not new_username:
            cur.close()
            return redirect("/profile")

        # -------------------------------------------------
        # CHECK USERNAME
        # -------------------------------------------------

        cur.execute(
            """
            SELECT id
            FROM users
            WHERE username=%s
            AND id!=%s
            LIMIT 1
            """,
            (
                new_username,
                user_id
            )
        )

        existing_user = cur.fetchone()

        if existing_user:
            cur.close()
            return redirect("/profile")

        # -------------------------------------------------
        # UPDATE USER
        # -------------------------------------------------

        cur.execute(
            """
            UPDATE users
            SET
                fullname=%s,
                email=%s,
                username=%s,
                course=%s,
                year=%s
            WHERE id=%s
            """,
            (
                fullname,
                email,
                new_username,
                course or None,
                year or None,
                user_id
            )
        )

        mysql.connection.commit()

        # -------------------------------------------------
        # PROFILE PHOTO
        # -------------------------------------------------

        profile_photo = request.files.get(
            "profile_photo"
        )

        if profile_photo and profile_photo.filename:

            original_name = secure_filename(
                profile_photo.filename
            )

            if "." in original_name:

                extension = original_name.rsplit(
                    ".",
                    1
                )[1].lower()

                allowed_images = {
                    "jpg",
                    "jpeg",
                    "png",
                    "webp"
                }

                if extension in allowed_images:

                    profile_folder = os.path.join(
                        app.config["UPLOAD_FOLDER"],
                        "profile"
                    )

                    os.makedirs(
                        profile_folder,
                        exist_ok=True
                    )

                    # Remove old profile images
                    for old_extension in allowed_images:

                        old_name = (
                            "profile_"
                            + str(user_id)
                            + "."
                            + old_extension
                        )

                        old_path = os.path.join(
                            profile_folder,
                            old_name
                        )

                        if os.path.exists(old_path):
                            os.remove(old_path)

                    # Save new image
                    new_name = (
                        "profile_"
                        + str(user_id)
                        + "."
                        + extension
                    )

                    profile_photo.save(
                        os.path.join(
                            profile_folder,
                            new_name
                        )
                    )

        session["username"] = new_username

        cur.close()

        return redirect("/profile")

    # =====================================================
    # PROFILE PHOTO FOR DISPLAY
    # =====================================================

    profile_photo_url = None

    profile_folder = os.path.join(
        app.config["UPLOAD_FOLDER"],
        "profile"
    )

    allowed_extensions = [
        "jpg",
        "jpeg",
        "png",
        "webp"
    ]

    for extension in allowed_extensions:

        filename = (
            "profile_"
            + str(user_id)
            + "."
            + extension
        )

        file_path = os.path.join(
            profile_folder,
            filename
        )

        if os.path.isfile(file_path):

            profile_photo_url = (
                "/profile-image/"
                + str(user_id)
            )

            break

    # =====================================================
    # SHOW PROFILE
    # =====================================================

    cur.close()

    return render_template(
        "profile.html",
        user=user,
        profile_photo=profile_photo_url
    )


# =========================================================
# PROFILE IMAGE
# =========================================================

@app.route("/profile-image/<int:user_id>")
def profile_image(user_id):

    if "username" not in session:
        return redirect("/")

    profile_folder = os.path.join(
        app.config["UPLOAD_FOLDER"],
        "profile"
    )

    allowed_extensions = [
        "jpg",
        "jpeg",
        "png",
        "webp"
    ]

    for extension in allowed_extensions:

        filename = (
            "profile_"
            + str(user_id)
            + "."
            + extension
        )

        file_path = os.path.join(
            profile_folder,
            filename
        )

        if os.path.isfile(file_path):

            return send_from_directory(
                profile_folder,
                filename
            )

    return "Profile image not found", 404
# =========================================================
# ASSIGNMENTS
# =========================================================

@app.route("/assignment")
def assignment():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    cur.execute(
        """
        SELECT *
        FROM assignments
        WHERE username=%s
        ORDER BY id DESC
        """,
        (username,)
    )

    assignments = cur.fetchall()

    cur.close()

    return render_template(
        "assignment.html",
        assignments=assignments
    )

# =========================================================
# ADD ASSIGNMENT
# =========================================================

@app.route("/add_assignment", methods=["POST"])
def add_assignment():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    subject = request.form.get("subject", "").strip()
    title = request.form.get("title", "").strip()
    due_date = request.form.get("due_date", "").strip()
    status = request.form.get("status", "Pending").strip()

    if not subject or not title or not due_date:
        return redirect("/assignment")

    cur = mysql.connection.cursor()

    # Get the real user_id from users table
    cur.execute(
        """
        SELECT id
        FROM users
        WHERE username=%s
        LIMIT 1
        """,
        (username,)
    )

    user = cur.fetchone()

    if not user:
        cur.close()
        session.clear()
        return redirect("/")

    user_id = user[0]

    # Insert assignment with valid foreign-key user_id
    cur.execute(
        """
        INSERT INTO assignments
        (
            username,
            user_id,
            subject,
            title,
            due_date,
            status
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            username,
            user_id,
            subject,
            title,
            due_date,
            status
        )
    )

    mysql.connection.commit()

    cur.close()

    try:
        update_user_activity(username)
        check_achievements(username)
    except Exception:
        pass

    return redirect("/assignment")

# =========================================================
# DELETE ASSIGNMENT
# =========================================================

@app.route("/delete_assignment/<int:id>")
def delete_assignment(id):

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    cur.execute(
        """
        DELETE FROM assignments
        WHERE id=%s
        AND username=%s
        """,
        (
            id,
            username
        )
    )

    mysql.connection.commit()

    cur.close()

    return redirect("/assignment")
# =========================================================
# TIMETABLE
# =========================================================

@app.route("/timetable")
def timetable():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    # Get logged-in user's ID
    cur.execute(
        """
        SELECT id
        FROM users
        WHERE username=%s
        LIMIT 1
        """,
        (username,)
    )

    user = cur.fetchone()

    if not user:
        cur.close()
        session.clear()
        return redirect("/")

    user_id = user[0]

    # Get timetable using the ACTUAL database columns
    cur.execute(
        """
        SELECT
            id,
            user_id,
            day_name,
            start_time,
            end_time,
            subject,
            room,
            faculty
        FROM timetable
        WHERE user_id=%s
        ORDER BY
            FIELD(
                day_name,
                'Monday',
                'Tuesday',
                'Wednesday',
                'Thursday',
                'Friday',
                'Saturday',
                'Sunday'
            ),
            start_time
        """,
        (user_id,)
    )

    timetable_data = cur.fetchall()

    cur.close()

    return render_template(
        "timetable.html",
        timetable=timetable_data
    )


# =========================================================
# ADD TIMETABLE
# =========================================================

@app.route("/add_timetable", methods=["POST"])
def add_timetable():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    day_name = request.form.get("day_name", "").strip()
    start_time = request.form.get("start_time", "").strip()
    end_time = request.form.get("end_time", "").strip()
    subject = request.form.get("subject", "").strip()
    room = request.form.get("room", "").strip()
    faculty = request.form.get("faculty", "").strip()

    if not day_name or not start_time or not end_time or not subject:
        return redirect("/timetable")

    cur = mysql.connection.cursor()

    # Get logged-in user's ID
    cur.execute(
        """
        SELECT id
        FROM users
        WHERE username=%s
        LIMIT 1
        """,
        (username,)
    )

    user = cur.fetchone()

    if not user:
        cur.close()
        session.clear()
        return redirect("/")

    user_id = user[0]

    # Save timetable entry
    cur.execute(
        """
        INSERT INTO timetable
        (
            user_id,
            day_name,
            start_time,
            end_time,
            subject,
            room,
            faculty
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            day_name,
            start_time,
            end_time,
            subject,
            room or None,
            faculty or None
        )
    )

    mysql.connection.commit()

    cur.close()

    try:
        update_user_activity(username)
        check_achievements(username)
    except Exception:
        pass

    return redirect("/timetable")


# =========================================================
# DELETE TIMETABLE
# =========================================================

@app.route("/delete_timetable/<int:id>")
def delete_timetable(id):

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    # Get logged-in user's ID
    cur.execute(
        """
        SELECT id
        FROM users
        WHERE username=%s
        LIMIT 1
        """,
        (username,)
    )

    user = cur.fetchone()

    if not user:
        cur.close()
        session.clear()
        return redirect("/")

    user_id = user[0]

    # Delete only this user's timetable entry
    cur.execute(
        """
        DELETE FROM timetable
        WHERE id=%s
        AND user_id=%s
        """,
        (
            id,
            user_id
        )
    )

    mysql.connection.commit()

    cur.close()

    return redirect("/timetable")

# =========================================================
# ATTENDANCE
# =========================================================

@app.route("/attendance")
def attendance():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    # IMPORTANT:
    # Explicit column order matches attendance.html
    cur.execute(
        """
        SELECT
            id,
            user_id,
            subject,
            attended,
            total
        FROM attendance
        WHERE username=%s
        ORDER BY id DESC
        """,
        (username,)
    )

    attendance_data = cur.fetchall()

    cur.close()

    return render_template(
        "attendance.html",
        attendance=attendance_data
    )


# =========================================================
# ADD ATTENDANCE
# =========================================================

@app.route("/add_attendance", methods=["POST"])
def add_attendance():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    subject = request.form.get("subject", "").strip()
    attended = request.form.get("attended", "0").strip()
    total = request.form.get("total", "0").strip()

    if not subject:
        return redirect("/attendance")

    try:
        attended_value = int(attended)
        total_value = int(total)
    except ValueError:
        return redirect("/attendance")

    if attended_value < 0:
        attended_value = 0

    if total_value < 0:
        total_value = 0

    if attended_value > total_value:
        attended_value = total_value

    cur = mysql.connection.cursor()

    # Get logged-in user's ID
    cur.execute(
        """
        SELECT id
        FROM users
        WHERE username=%s
        LIMIT 1
        """,
        (username,)
    )

    user = cur.fetchone()

    if not user:
        cur.close()
        return redirect("/")

    user_id = user[0]

    # Save both user_id and username
    cur.execute(
        """
        INSERT INTO attendance
        (
            user_id,
            username,
            subject,
            attended,
            total
        )
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            user_id,
            username,
            subject,
            attended_value,
            total_value
        )
    )

    mysql.connection.commit()

    cur.close()

    try:
        update_user_activity(username)
        check_achievements(username)
    except Exception:
        pass

    return redirect("/attendance")


# =========================================================
# DELETE ATTENDANCE
# =========================================================

@app.route("/delete_attendance/<int:id>")
def delete_attendance(id):

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    cur.execute(
        """
        DELETE FROM attendance
        WHERE id=%s
        AND username=%s
        """,
        (
            id,
            username
        )
    )

    mysql.connection.commit()

    cur.close()

    return redirect("/attendance")

# =========================================================
# PERCENTAGE
# =========================================================

@app.route("/percentage")
def percentage():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    # Get all percentage records for this user
    cur.execute(
        """
        SELECT
            id,
            username,
            semester,
            percentage
        FROM percentage
        WHERE username=%s
        ORDER BY id DESC
        """,
        (username,)
    )

    percentage_data = cur.fetchall()

    # Calculate overall percentage
    if percentage_data:

        total_percentage = sum(
            float(row[3] or 0)
            for row in percentage_data
        )

        overall_percentage = round(
            total_percentage / len(percentage_data),
            2
        )

    else:

        overall_percentage = 0

    cur.close()

    return render_template(
        "percentage.html",
        percentage=percentage_data,
        overall_percentage=overall_percentage
    ) 

# =========================================================
# ADD PERCENTAGE
# =========================================================

@app.route("/add_percentage", methods=["POST"])
def add_percentage():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    semester = request.form.get("semester", "").strip()
    marks = request.form.get("marks", "").strip()
    total = request.form.get("total", "").strip()

    if not semester or not marks or not total:
        return redirect("/percentage")

    try:
        marks_value = float(marks)
        total_value = float(total)
    except ValueError:
        return redirect("/percentage")

    if total_value <= 0 or marks_value < 0:
        return redirect("/percentage")

    if marks_value > total_value:
        marks_value = total_value

    percentage_value = round(
        (marks_value / total_value) * 100,
        2
    )

    cur = mysql.connection.cursor()

    cur.execute(
        """
        INSERT INTO percentage
        (
            username,
            semester,
            percentage
        )
        VALUES (%s, %s, %s)
        """,
        (
            username,
            semester,
            percentage_value
        )
    )

    mysql.connection.commit()

    cur.close()

    try:
        update_user_activity(username)
        check_achievements(username)
    except Exception:
        pass

    return redirect("/percentage")


# =========================================================
# DELETE PERCENTAGE
# =========================================================

@app.route("/delete_percentage/<int:id>")
def delete_percentage(id):

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    cur.execute(
        """
        DELETE FROM percentage
        WHERE id=%s
        AND username=%s
        """,
        (
            id,
            username
        )
    )

    mysql.connection.commit()

    cur.close()

    return redirect("/percentage")


# =========================================================
# REMINDERS / STUDENT PLANNER
# =========================================================

@app.route("/reminder")
def reminder():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    cur.execute(
        """
        SELECT
            id,
            user_id,
            username,
            title,
            reminder_date,
            reminder_time,
            priority,
            completed,
            status
        FROM reminders
        WHERE username=%s
        ORDER BY reminder_date, reminder_time
        """,
        (username,)
    )

    reminders = cur.fetchall()

    cur.close()

    return render_template(
        "reminder.html",
        reminders=reminders
    )


# =========================================================
# ADD REMINDER
# =========================================================

@app.route("/add_reminder", methods=["POST"])
def add_reminder():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    title = request.form.get("title", "").strip()
    reminder_date = request.form.get("reminder_date", "").strip()
    reminder_time = request.form.get("reminder_time", "").strip()
    priority = request.form.get("priority", "Medium").strip()

    if not title or not reminder_date:
        return redirect("/reminder")

    cur = mysql.connection.cursor()

    # Get real user ID
    cur.execute(
        """
        SELECT id
        FROM users
        WHERE username=%s
        LIMIT 1
        """,
        (username,)
    )

    user = cur.fetchone()

    if not user:
        cur.close()
        session.clear()
        return redirect("/")

    user_id = user[0]

    # Save reminder
    cur.execute(
        """
        INSERT INTO reminders
        (
            user_id,
            username,
            title,
            reminder_date,
            reminder_time,
            priority,
            completed,
            status
        )
        VALUES (%s, %s, %s, %s, %s, %s, 0, 'Pending')
        """,
        (
            user_id,
            username,
            title,
            reminder_date,
            reminder_time or None,
            priority
        )
    )

    mysql.connection.commit()

    cur.close()

    try:
        update_user_activity(username)
        check_achievements(username)
    except Exception:
        pass

    return redirect("/reminder")


# =========================================================
# COMPLETE REMINDER
# =========================================================

@app.route("/complete_reminder/<int:id>")
def complete_reminder(id):

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    cur.execute(
        """
        UPDATE reminders
        SET
            completed=1,
            status='Completed'
        WHERE id=%s
        AND username=%s
        """,
        (
            id,
            username
        )
    )

    mysql.connection.commit()

    cur.close()

    try:
        update_user_activity(username)
        check_achievements(username)
    except Exception:
        pass

    return redirect("/reminder")


# =========================================================
# DELETE REMINDER
# =========================================================

@app.route("/delete_reminder/<int:id>")
def delete_reminder(id):

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    cur.execute(
        """
        DELETE FROM reminders
        WHERE id=%s
        AND username=%s
        """,
        (
            id,
            username
        )
    )

    mysql.connection.commit()

    cur.close()

    return redirect("/reminder")


# =========================================================
# EDUBOT COMMAND
# =========================================================

@app.route("/edubot_command", methods=["POST"])
def edubot_command():

    if "username" not in session:
        return jsonify({
            "success": False,
            "message": "Please login first."
        })

    username = session["username"]

    data = request.get_json(silent=True) or {}

    command = data.get("command", "").strip()
    command_lower = command.lower()

    if command_lower == "":
        return jsonify({
            "success": True,
            "message": "Tell me something."
        })

    cur = mysql.connection.cursor()

    response = None

    # =====================================================
    # OPEN PAGES
    # =====================================================

    if (
        "open notes" in command_lower
        or "go to notes" in command_lower
        or "show notes page" in command_lower
    ):

        cur.close()

        return jsonify({
            "success": True,
            "message": "Opening your notes.",
            "redirect": "/notes"
        })

    elif (
        "open timetable" in command_lower
        or "go to timetable" in command_lower
    ):

        cur.close()

        return jsonify({
            "success": True,
            "message": "Opening your timetable.",
            "redirect": "/timetable"
        })

    elif (
        "open assignments" in command_lower
        or "go to assignments" in command_lower
        or "open assignment" in command_lower
    ):

        cur.close()

        return jsonify({
            "success": True,
            "message": "Opening your assignments.",
            "redirect": "/assignment"
        })

    elif (
        "open attendance" in command_lower
        or "go to attendance" in command_lower
    ):

        cur.close()

        return jsonify({
            "success": True,
            "message": "Opening your attendance.",
            "redirect": "/attendance"
        })

    elif (
        "open reminders" in command_lower
        or "go to reminders" in command_lower
        or "open reminder" in command_lower
    ):

        cur.close()

        return jsonify({
            "success": True,
            "message": "Opening your reminders.",
            "redirect": "/reminder"
        })

    elif (
        "open profile" in command_lower
        or "go to profile" in command_lower
    ):

        cur.close()

        return jsonify({
            "success": True,
            "message": "Opening your profile.",
            "redirect": "/profile"
        })

    elif (
        "open dashboard" in command_lower
        or "go to dashboard" in command_lower
    ):

        cur.close()

        return jsonify({
            "success": True,
            "message": "Opening your dashboard.",
            "redirect": "/dashboard"
        })

    elif (
        "open achievements" in command_lower
        or "go to achievements" in command_lower
        or "show achievements" in command_lower
    ):

        cur.close()

        return jsonify({
            "success": True,
            "message": "Opening your achievements.",
            "redirect": "/achievements"
        })

    elif (
        "open daily mission" in command_lower
        or "go to daily mission" in command_lower
        or "show daily mission" in command_lower
    ):

        cur.close()

        return jsonify({
            "success": True,
            "message": "Opening your Daily Mission.",
            "redirect": "/daily-mission"
        })

    elif (
        "open streak" in command_lower
        or "go to streak" in command_lower
        or "show streak" in command_lower
    ):

        cur.close()

        return jsonify({
            "success": True,
            "message": "Opening your study streak.",
            "redirect": "/streak"
        })

    elif (
        "open analytics" in command_lower
        or "go to analytics" in command_lower
        or "show analytics" in command_lower
    ):

        cur.close()

        return jsonify({
            "success": True,
            "message": "Opening your Student Analytics.",
            "redirect": "/analytics"
        })

    elif (
        "open academic sos" in command_lower
        or "go to academic sos" in command_lower
        or command_lower == "academic sos"
    ):

        cur.close()

        return jsonify({
            "success": True,
            "message": "Opening Academic SOS.",
            "redirect": "/academic-sos"
        })

    # =====================================================
    # GREETINGS
    # =====================================================

    elif command_lower in [
        "hi",
        "hello",
        "hey",
        "hii",
        "hiii",
        "heyy",
        "helo",
        "hola"
    ]:

        response = "Hey! How can I help you?"

    elif "good morning" in command_lower:

        response = "Good morning! Hope you have a productive day."

    elif "good afternoon" in command_lower:

        response = "Good afternoon! How's your day going?"

    elif "good evening" in command_lower:

        response = "Good evening! What can I do for you?"

    elif "good night" in command_lower:

        response = "Good night! Sleep well and take care."

    # =====================================================
    # CASUAL CONVERSATION
    # =====================================================

    elif "how are you" in command_lower:

        response = "I'm doing great and ready to help."

    elif "how are u" in command_lower:

        response = "I'm doing great and ready to help."

    elif "what are you doing" in command_lower:

        response = "I'm waiting for your next command."

    elif "are you there" in command_lower:

        response = "Yep! I'm right here."

    elif "are you real" in command_lower:

        response = "I'm a virtual assistant built specially for EduNest."

    elif "are you a robot" in command_lower:

        response = "I'm EduBot, your programmed student assistant."

    elif "are you ai" in command_lower:

        response = "I'm an EduNest assistant created using programmed commands."

    elif "i am bored" in command_lower:

        response = "Take a short break and then get back to your studies."

    elif "i'm bored" in command_lower:

        response = "Take a short break and then get back to your studies."

    elif "i am tired" in command_lower:

        response = "Take some rest. Then continue with one small task."

    elif "i'm tired" in command_lower:

        response = "Take some rest. Then continue with one small task."

    elif "i need help" in command_lower:

        response = "Sure! Tell me what you need help with."

    elif "thank you" in command_lower:

        response = "You're welcome! Happy to help."

    elif "thanks" in command_lower:

        response = "You're welcome!"

    elif "thank u" in command_lower:

        response = "You're welcome!"

    elif "you are helpful" in command_lower:

        response = "Glad I could help."

    elif "you are good" in command_lower:

        response = "Thank you! I'm trying my best."

    elif command_lower == "nice":

        response = "Thanks! Glad you like it."

    # =====================================================
    # ABOUT EDUBOT
    # =====================================================

    elif (
        "who are you" in command_lower
        or "what are you" in command_lower
    ):

        response = "I'm EduBot, your student companion inside EduNest."

    elif (
        "what is your name" in command_lower
        or "whats your name" in command_lower
        or command_lower == "your name"
    ):

        response = "I'm EduBot."

    elif (
        "who created you" in command_lower
        or "who made you" in command_lower
        or "who built you" in command_lower
        or "who developed you" in command_lower
    ):

        response = (
            "I was created by Vaishnavi and Shrushti "
            "for the EduNest project."
        )

    elif (
        "who is your creator" in command_lower
        or "who are your creators" in command_lower
    ):

        response = (
            "Vaishnavi and Shrushti created me for EduNest."
        )

    elif (
        "what is edunest" in command_lower
        or "tell me about edunest" in command_lower
        or "about edunest" in command_lower
    ):

        response = (
            "EduNest is an all-in-one student companion "
            "designed to make college life easier."
        )

    elif (
        "what is your purpose" in command_lower
        or "why were you created" in command_lower
    ):

        response = (
            "I'm here to help students manage their "
            "academic activities more easily."
        )

    # =====================================================
    # DATE
    # =====================================================

    elif (
        "today's date" in command_lower
        or "todays date" in command_lower
        or "what is the date" in command_lower
        or "what's the date" in command_lower
        or "date today" in command_lower
    ):

        today = datetime.now()

        response = today.strftime(
            "Today is %A, %d %B %Y."
        )

    # =====================================================
    # DAY
    # =====================================================

    elif (
        "what day is today" in command_lower
        or "which day is today" in command_lower
        or "what day today" in command_lower
        or "day today" in command_lower
    ):

        today = datetime.now()

        response = today.strftime(
            "Today is %A."
        )

    # =====================================================
    # TIME
    # =====================================================

    elif (
        "what time is it" in command_lower
        or "current time" in command_lower
        or "what is the time" in command_lower
        or "whats the time" in command_lower
        or "time now" in command_lower
    ):

        now = datetime.now()

        response = now.strftime(
            "It's %I:%M %p."
        )

    # =====================================================
    # HELP
    # =====================================================

    elif (
        command_lower == "help"
        or "what can you do" in command_lower
        or "what do you do" in command_lower
        or "how can you help" in command_lower
    ):

        response = (
            "I can help you check attendance, assignments, "
            "notes, reminders, timetable, percentages and "
            "other EduNest features."
        )

    # =====================================================
    # ATTENDANCE
    # =====================================================

    elif (
        "attendance" in command_lower
        or "attendence" in command_lower
    ):

        cur.execute(
            """
            SELECT subject, attended, total
            FROM attendance
            WHERE username=%s
            """,
            (username,)
        )

        records = cur.fetchall()

        if not records:

            response = "You don't have any attendance records."

        else:

            parts = []

            for row in records:

                subject = row[0]
                attended = int(row[1])
                total = int(row[2])

                if total > 0:

                    percent = round(
                        (attended / total) * 100,
                        1
                    )

                else:

                    percent = 0

                parts.append(
                    f"{subject}: {percent}%"
                )

            response = (
                "Your attendance is: "
                + ", ".join(parts)
            )

    # =====================================================
    # ASSIGNMENTS
    # =====================================================

    elif "assignment" in command_lower:

        if (
            "complete" in command_lower
            or "finish" in command_lower
            or "done" in command_lower
        ):

            cur.execute(
                """
                SELECT id, title
                FROM assignments
                WHERE username=%s
                """,
                (username,)
            )

            assignments = cur.fetchall()

            found = None

            for row in assignments:

                title = str(row[1]).lower()

                if title in command_lower:

                    found = row
                    break

            if found:

                cur.execute(
                    """
                    UPDATE assignments
                    SET status='Completed'
                    WHERE id=%s
                    AND username=%s
                    """,
                    (
                        found[0],
                        username
                    )
                )

                mysql.connection.commit()

                update_user_activity(username)
                check_achievements(username)

                response = (
                    f"Done. '{found[1]}' is completed."
                )

            else:

                response = (
                    "I couldn't find that assignment. "
                    "Try saying its exact name."
                )

        else:

            cur.execute(
                """
                SELECT subject, title, due_date, status
                FROM assignments
                WHERE username=%s
                ORDER BY due_date
                """,
                (username,)
            )

            assignments = cur.fetchall()

            if not assignments:

                response = "You don't have any assignments."

            else:

                parts = []

                for row in assignments:

                    parts.append(
                        f"{row[1]} - Due {row[2]} - {row[3]}"
                    )

                response = (
                    "Your assignments: "
                    + " | ".join(parts)
                )

    # =====================================================
    # REMINDERS
    # =====================================================

    elif (
        "reminder" in command_lower
        or "reminders" in command_lower
    ):

        if (
            "delete" in command_lower
            or "remove" in command_lower
        ):

            cur.execute(
                """
                SELECT id, title
                FROM reminders
                WHERE username=%s
                """,
                (username,)
            )

            reminders = cur.fetchall()

            found = None

            for row in reminders:

                title = str(row[1]).lower()

                if title in command_lower:

                    found = row
                    break

            if found:

                cur.execute(
                    """
                    DELETE FROM reminders
                    WHERE id=%s
                    AND username=%s
                    """,
                    (
                        found[0],
                        username
                    )
                )

                mysql.connection.commit()

                response = (
                    f"Done. I deleted '{found[1]}'."
                )

            else:

                response = "Tell me the reminder name."

        elif (
            "complete" in command_lower
            or "finish" in command_lower
        ):

            cur.execute(
                """
                SELECT id, title
                FROM reminders
                WHERE username=%s
                """,
                (username,)
            )

            reminders = cur.fetchall()

            found = None

            for row in reminders:

                title = str(row[1]).lower()

                if title in command_lower:

                    found = row
                    break

            if found:

                cur.execute(
                    """
                    UPDATE reminders
                    SET status='Completed'
                    WHERE id=%s
                    AND username=%s
                    """,
                    (
                        found[0],
                        username
                    )
                )

                mysql.connection.commit()

                response = (
                    f"Done. '{found[1]}' is completed."
                )

            else:

                response = "Tell me the reminder name."

        else:

            cur.execute(
                """
                SELECT title, reminder_date,
                       reminder_time, priority, status
                FROM reminders
                WHERE username=%s
                ORDER BY reminder_date, reminder_time
                """,
                (username,)
            )

            reminders = cur.fetchall()

            if not reminders:

                response = "You don't have any reminders."

            else:

                parts = []

                for row in reminders:

                    parts.append(
                        f"{row[0]} - {row[1]} at {row[2]} "
                        f"- {row[3]} - {row[4]}"
                    )

                response = (
                    "Your reminders: "
                    + " | ".join(parts)
                )

    # =====================================================
    # TIMETABLE
    # =====================================================

    elif (
        "timetable" in command_lower
        or "schedule" in command_lower
        or "my classes" in command_lower
        or "class schedule" in command_lower
    ):

        cur.execute(
            """
            SELECT day, time, subject
            FROM timetable
            WHERE username=%s
            ORDER BY day, time
            """,
            (username,)
        )

        timetable_data = cur.fetchall()

        if not timetable_data:

            response = "Your timetable is empty."

        else:

            parts = []

            for row in timetable_data:

                parts.append(
                    f"{row[0]} - {row[1]} - {row[2]}"
                )

            response = (
                "Your timetable: "
                + " | ".join(parts)
            )

    # =====================================================
    # NOTES
    # =====================================================

    elif (
        "note" in command_lower
        or "notes" in command_lower
    ):

        if (
            "delete" in command_lower
            or "remove" in command_lower
        ):

            cur.execute(
                """
                SELECT id, title
                FROM notes
                WHERE username=%s
                """,
                (username,)
            )

            notes_data = cur.fetchall()

            found = None

            for row in notes_data:

                title = str(row[1]).lower()

                if title in command_lower:

                    found = row
                    break

            if found:

                cur.execute(
                    """
                    DELETE FROM notes
                    WHERE id=%s
                    AND username=%s
                    """,
                    (
                        found[0],
                        username
                    )
                )

                mysql.connection.commit()

                response = (
                    f"Done. I deleted '{found[1]}'."
                )

            else:

                response = "Tell me the note name."

        else:

            cur.execute(
                """
                SELECT title, description
                FROM notes
                WHERE username=%s
                ORDER BY id DESC
                """,
                (username,)
            )

            notes_data = cur.fetchall()

            if not notes_data:

                response = "You don't have any notes."

            else:

                parts = []

                for row in notes_data:

                    parts.append(
                        f"{row[0]}: {row[1]}"
                    )

                response = (
                    "Your notes: "
                    + " | ".join(parts)
                )

    # =====================================================
    # PERCENTAGE
    # =====================================================

    elif (
        "percentage" in command_lower
        or "percent" in command_lower
        or "marks" in command_lower
        or "result" in command_lower
    ):

        cur.execute(
            """
            SELECT semester, percentage
            FROM percentage
            WHERE username=%s
            ORDER BY id
            """,
            (username,)
        )

        percentages = cur.fetchall()

        if not percentages:

            response = (
                "You don't have any percentage records."
            )

        else:

            parts = []
            total = 0

            for row in percentages:

                value = float(row[1])

                total += value

                parts.append(
                    f"{row[0]}: {value}%"
                )

            overall = round(
                total / len(percentages),
                2
            )

            response = (
                "Your percentages: "
                + ", ".join(parts)
                + f". Overall: {overall}%."
            )

    # =====================================================
    # UNKNOWN COMMAND
    # =====================================================
        # =====================================================
    # EXTRA EDUBOT COMMANDS
    # =====================================================

    elif (
        "how many pending assignments" in command_lower
        or "pending assignments" in command_lower
        or "how many assignments are pending" in command_lower
    ):

        cur.execute(
            """
            SELECT COUNT(*)
            FROM assignments
            WHERE username=%s
            AND status!='Completed'
            """,
            (username,)
        )

        count = int(cur.fetchone()[0] or 0)

        response = (
            f"You have {count} pending assignments."
        )


    elif (
        "how many reminders" in command_lower
        or "pending reminders" in command_lower
        or "how many reminders" in command_lower
    ):

        cur.execute(
            """
            SELECT COUNT(*)
            FROM reminders
            WHERE username=%s
            AND status!='Completed'
            """,
            (username,)
        )

        count = int(cur.fetchone()[0] or 0)

        response = (
            f"You have {count} pending reminders."
        )


    elif (
        "how many notes" in command_lower
        or "total notes" in command_lower
    ):

        cur.execute(
            """
            SELECT id
            FROM users
            WHERE username=%s
            LIMIT 1
            """,
            (username,)
        )

        user_data = cur.fetchone()

        if user_data:

            cur.execute(
                """
                SELECT COUNT(*)
                FROM notes
                WHERE user_id=%s
                """,
                (user_data[0],)
            )

            count = int(cur.fetchone()[0] or 0)

        else:

            count = 0

        response = (
            f"You have {count} notes."
        )


    elif (
        "how many achievements" in command_lower
        or "how many badges" in command_lower
        or "badges unlocked" in command_lower
    ):

        cur.execute(
            """
            SELECT COUNT(*)
            FROM user_achievements
            WHERE username=%s
            """,
            (username,)
        )

        count = int(cur.fetchone()[0] or 0)

        response = (
            f"You have unlocked {count} achievements."
        )


    elif (
        "what is my best streak" in command_lower
        or "my best streak" in command_lower
    ):

        cur.execute(
            """
            SELECT best_streak
            FROM study_streak
            WHERE username=%s
            LIMIT 1
            """,
            (username,)
        )

        row = cur.fetchone()

        best = int(row[0] or 0) if row else 0

        response = (
            f"Your best study streak is {best} days."
        )


    elif (
        "what is my current streak" in command_lower
        or "my current streak" in command_lower
    ):

        cur.execute(
            """
            SELECT current_streak
            FROM study_streak
            WHERE username=%s
            LIMIT 1
            """,
            (username,)
        )

        row = cur.fetchone()

        current = int(row[0] or 0) if row else 0

        response = (
            f"Your current study streak is {current} days."
        )


    elif (
        "how many missions" in command_lower
        or "mission count" in command_lower
        or "missions completed" in command_lower
    ):

        cur.execute(
            """
            SELECT COUNT(*)
            FROM daily_missions
            WHERE username=%s
            AND is_completed=1
            """,
            (username,)
        )

        count = int(cur.fetchone()[0] or 0)

        response = (
            f"You have completed {count} missions."
        )


    elif (
        "show my academic score" in command_lower
        or "what is my academic score" in command_lower
        or "my academic score" in command_lower
    ):

        cur.execute(
            """
            SELECT
                COALESCE(SUM(attended),0),
                COALESCE(SUM(total),0)
            FROM attendance
            WHERE username=%s
            """,
            (username,)
        )

        attendance = cur.fetchone()

        attended = float(attendance[0] or 0)
        total = float(attendance[1] or 0)

        attendance_percentage = (
            (attended / total) * 100
            if total > 0
            else 0
        )


        cur.execute(
            """
            SELECT COUNT(*)
            FROM assignments
            WHERE username=%s
            """,
            (username,)
        )

        total_assignments = int(
            cur.fetchone()[0] or 0
        )


        cur.execute(
            """
            SELECT COUNT(*)
            FROM assignments
            WHERE username=%s
            AND status='Completed'
            """,
            (username,)
        )

        completed_assignments = int(
            cur.fetchone()[0] or 0
        )

        assignment_percentage = (
            (completed_assignments / total_assignments) * 100
            if total_assignments > 0
            else 0
        )


        cur.execute(
            """
            SELECT COUNT(*)
            FROM daily_missions
            WHERE username=%s
            """,
            (username,)
        )

        total_missions = int(
            cur.fetchone()[0] or 0
        )


        cur.execute(
            """
            SELECT COUNT(*)
            FROM daily_missions
            WHERE username=%s
            AND is_completed=1
            """,
            (username,)
        )

        completed_missions = int(
            cur.fetchone()[0] or 0
        )

        mission_percentage = (
            (completed_missions / total_missions) * 100
            if total_missions > 0
            else 0
        )


        values = []

        if total > 0:
            values.append(attendance_percentage)

        if total_assignments > 0:
            values.append(assignment_percentage)

        if total_missions > 0:
            values.append(mission_percentage)

        score = (
            round(sum(values) / len(values), 1)
            if values
            else 0
        )

        response = (
            f"Your current academic score is {score}%."
        )


    elif (
        "open edubot" in command_lower
        or "go to edubot" in command_lower
    ):

        response = (
            "You're already using EduBot."
        )
    else:

        response = (
            "I don't know that one yet. "
            "Try asking about attendance, assignments, "
            "notes, reminders, timetable, percentage, "
            "achievements, streak or analytics."
        )

    cur.close()

    return jsonify({
        "success": True,
        "message": response
    })


# =========================================================
# EDUBOT PAGE
# =========================================================

@app.route("/edubot")
def edubot():

    if "username" not in session:
        return redirect("/")

    return render_template("edubot.html")


# =========================================================
# ACADEMIC SOS
# =========================================================

@app.route("/academic-sos")
def academic_sos():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    # =====================================================
    # ATTENDANCE
    # =====================================================

    cur.execute(
        """
        SELECT SUM(attended), SUM(total)
        FROM attendance
        WHERE username=%s
        """,
        (username,)
    )

    attendance_data = cur.fetchone()

    if attendance_data and attendance_data[1]:

        attendance_percentage = round(
            (attendance_data[0] / attendance_data[1]) * 100,
            1
        )

    else:

        attendance_percentage = 0

    # =====================================================
    # ASSIGNMENTS
    # =====================================================

    cur.execute(
        """
        SELECT COUNT(*)
        FROM assignments
        WHERE username=%s
        AND status != 'Completed'
        """,
        (username,)
    )

    pending_assignments = cur.fetchone()[0]

    # =====================================================
    # REMINDERS
    # =====================================================

    cur.execute(
        """
        SELECT COUNT(*)
        FROM reminders
        WHERE username=%s
        AND status != 'Completed'
        """,
        (username,)
    )

    upcoming_reminders = cur.fetchone()[0]

    # =====================================================
    # NOTES
    # =====================================================

    cur.execute(
        """
        SELECT COUNT(*)
        FROM notes
        WHERE username=%s
        """,
        (username,)
    )

    notes_count = cur.fetchone()[0]

    # =====================================================
    # PERCENTAGE
    # =====================================================

    cur.execute(
        """
        SELECT percentage
        FROM percentage
        WHERE username=%s
        """,
        (username,)
    )

    percentage_rows = cur.fetchall()

    if percentage_rows:

        overall_percentage = round(
            sum(float(row[0]) for row in percentage_rows)
            / len(percentage_rows),
            1
        )

    else:

        overall_percentage = 0

    cur.close()

    # =====================================================
    # SOS LEVEL
    # =====================================================

    if attendance_percentage < 60 or pending_assignments >= 5:

        sos_level = "critical"

        sos_message = (
            "Your academic workload needs immediate attention. "
            "Start with the most urgent task first."
        )

    elif attendance_percentage < 75 or pending_assignments >= 3:

        sos_level = "warning"

        sos_message = (
            "Your academics need some attention. "
            "A focused study session can help you get back on track."
        )

    else:

        sos_level = "normal"

        sos_message = (
            "You're doing well! Academic SOS is here whenever "
            "you need quick help."
        )

    return render_template(
        "academic_sos.html",
        username=username,
        attendance_percentage=attendance_percentage,
        pending_assignments=pending_assignments,
        upcoming_reminders=upcoming_reminders,
        notes_count=notes_count,
        overall_percentage=overall_percentage,
        sos_level=sos_level,
        sos_message=sos_message
    )


# =========================================================
# # =========================================================
# ACHIEVEMENTS & BADGES
# =========================================================

@app.route("/achievements")
def achievements():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    # -----------------------------------------------------
    # GET ALL ACHIEVEMENTS
    # -----------------------------------------------------

    cur.execute(
        """
        SELECT
            a.badge_code,
            a.badge_name,
            a.badge_description,
            a.badge_icon,
            a.category,
            CASE
                WHEN ua.id IS NOT NULL THEN 1
                ELSE 0
            END AS unlocked
        FROM achievements a
        LEFT JOIN user_achievements ua
            ON a.badge_code = ua.badge_code
            AND ua.username = %s
        ORDER BY a.id
        """,
        (username,)
    )

    rows = cur.fetchall()

    badges = []

    for row in rows:

        badges.append({
            "code": row[0],
            "name": row[1],
            "description": row[2],
            "icon": row[3] if row[3] else "🏆",
            "category": row[4] if row[4] else "Achievement",
            "unlocked": int(row[5] or 0)
        })

    # -----------------------------------------------------
    # BADGE PROGRESS
    # -----------------------------------------------------

    total_badges = len(badges)

    unlocked_count = sum(
        1
        for badge in badges
        if badge["unlocked"] == 1
    )

    if total_badges > 0:

        progress = int(
            (unlocked_count / total_badges) * 100
        )

    else:

        progress = 0

    # -----------------------------------------------------
    # CURRENT STUDY STREAK
    # -----------------------------------------------------

    current_streak = 0

    try:

        cur.execute(
            """
            SELECT current_streak
            FROM study_streak
            WHERE username=%s
            LIMIT 1
            """,
            (username,)
        )

        streak_data = cur.fetchone()

        if streak_data:
            current_streak = int(
                streak_data[0] or 0
            )

    except Exception as e:

        print(
            "Achievements streak skipped:",
            e
        )


    # -----------------------------------------------------
    # COMPLETED MISSIONS
    # -----------------------------------------------------

    completed_missions = 0

    try:

        cur.execute(
            """
            SELECT COUNT(*)
            FROM daily_missions
            WHERE username=%s
            AND is_completed=1
            """,
            (username,)
        )

        mission_data = cur.fetchone()

        if mission_data:
            completed_missions = int(
                mission_data[0] or 0
            )

    except Exception as e:

        print(
            "Achievements missions skipped:",
            e
        )


    cur.close()

    # -----------------------------------------------------
    # RETURN PAGE
    # -----------------------------------------------------

    return render_template(
        "achievements.html",
        badges=badges,
        total_badges=total_badges,
        unlocked_count=unlocked_count,
        progress=progress,
        current_streak=current_streak,
        completed_missions=completed_missions
    )


# =========================================================
# STUDY STREAK
# =========================================================

@app.route("/streak")
def streak():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    # Get streak information
    cur.execute(
        """
        SELECT
            current_streak,
            best_streak,
            last_activity
        FROM study_streak
        WHERE username=%s
        LIMIT 1
        """,
        (username,)
    )

    streak_data = cur.fetchone()

    if streak_data:

        current_streak = int(streak_data[0] or 0)
        best_streak = int(streak_data[1] or 0)
        last_activity = streak_data[2]

    else:

        current_streak = 0
        best_streak = 0
        last_activity = None

    cur.close()

    return render_template(
        "streak.html",
        current_streak=current_streak,
        best_streak=best_streak,
        last_activity=last_activity
    )


# =========================================================
# MARK TODAY / UPDATE STREAK
# =========================================================

@app.route("/mark-streak", methods=["POST"])
def mark_streak():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    from datetime import date, timedelta

    today = date.today()

    cur = mysql.connection.cursor()

    # Check existing streak record
    cur.execute(
        """
        SELECT
            current_streak,
            best_streak,
            last_activity
        FROM study_streak
        WHERE username=%s
        LIMIT 1
        """,
        (username,)
    )

    streak_data = cur.fetchone()


    # -----------------------------------------------------
    # FIRST STREAK RECORD
    # -----------------------------------------------------

    if not streak_data:

        current_streak = 1
        best_streak = 1

        cur.execute(
            """
            INSERT INTO study_streak
            (
                username,
                current_streak,
                best_streak,
                last_activity
            )
            VALUES (%s, %s, %s, %s)
            """,
            (
                username,
                current_streak,
                best_streak,
                today
            )
        )

        mysql.connection.commit()

        cur.close()

        return redirect("/streak")


    current_streak = int(streak_data[0] or 0)
    best_streak = int(streak_data[1] or 0)
    last_activity = streak_data[2]


    # -----------------------------------------------------
    # ALREADY MARKED TODAY
    # -----------------------------------------------------

    if last_activity == today:

        cur.close()

        return redirect("/streak")


    # -----------------------------------------------------
    # CONTINUE STREAK
    # -----------------------------------------------------

    if last_activity:

        previous_day = today - timedelta(days=1)

        if last_activity == previous_day:

            current_streak += 1

        else:

            current_streak = 1

    else:

        current_streak = 1


    # -----------------------------------------------------
    # UPDATE BEST STREAK
    # -----------------------------------------------------

    if current_streak > best_streak:

        best_streak = current_streak


    # -----------------------------------------------------
    # SAVE
    # -----------------------------------------------------

    cur.execute(
        """
        UPDATE study_streak
        SET
            current_streak=%s,
            best_streak=%s,
            last_activity=%s
        WHERE username=%s
        """,
        (
            current_streak,
            best_streak,
            today,
            username
        )
    )

    mysql.connection.commit()

    cur.close()

    return redirect("/streak")

# =========================================================
# =========================================================
# STUDENT ANALYTICS
# =========================================================

@app.route("/analytics")
def analytics():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    # =====================================================
    # ATTENDANCE
    # =====================================================

    cur.execute(
        """
        SELECT
            COALESCE(SUM(attended), 0),
            COALESCE(SUM(total), 0)
        FROM attendance
        WHERE username=%s
        """,
        (username,)
    )

    attendance_data = cur.fetchone()

    attended_classes = int(attendance_data[0] or 0)
    total_classes = int(attendance_data[1] or 0)

    if total_classes > 0:

        attendance_percentage = round(
            (attended_classes / total_classes) * 100,
            1
        )

    else:

        attendance_percentage = 0


    # =====================================================
    # SUBJECT-WISE ATTENDANCE
    # =====================================================

    cur.execute(
        """
        SELECT
            subject,
            COALESCE(SUM(attended), 0),
            COALESCE(SUM(total), 0)
        FROM attendance
        WHERE username=%s
        GROUP BY subject
        ORDER BY subject
        """,
        (username,)
    )

    attendance_rows = cur.fetchall()

    subjects = []

    for row in attendance_rows:

        subject = row[0] or "Unknown"

        subject_attended = int(row[1] or 0)
        subject_total = int(row[2] or 0)

        if subject_total > 0:

            subject_percentage = round(
                (
                    subject_attended /
                    subject_total
                ) * 100,
                1
            )

        else:

            subject_percentage = 0

        subjects.append({
            "name": subject,
            "attended": subject_attended,
            "total": subject_total,
            "percentage": subject_percentage
        })


    # =====================================================
    # ASSIGNMENTS
    # =====================================================

    cur.execute(
        """
        SELECT COUNT(*)
        FROM assignments
        WHERE username=%s
        """,
        (username,)
    )

    total_assignments = int(
        cur.fetchone()[0] or 0
    )


    cur.execute(
        """
        SELECT COUNT(*)
        FROM assignments
        WHERE username=%s
        AND LOWER(status)=LOWER('Completed')
        """,
        (username,)
    )

    completed_assignments = int(
        cur.fetchone()[0] or 0
    )


    pending_assignments = max(
        total_assignments -
        completed_assignments,
        0
    )


    if total_assignments > 0:

        assignment_percentage = round(
            (
                completed_assignments /
                total_assignments
            ) * 100,
            1
        )

    else:

        assignment_percentage = 0


    # =====================================================
    # DAILY MISSIONS
    # =====================================================

    cur.execute(
        """
        SELECT COUNT(*)
        FROM daily_missions
        WHERE username=%s
        """,
        (username,)
    )

    total_missions = int(
        cur.fetchone()[0] or 0
    )


    cur.execute(
        """
        SELECT COUNT(*)
        FROM daily_missions
        WHERE username=%s
        AND is_completed=1
        """,
        (username,)
    )

    completed_missions = int(
        cur.fetchone()[0] or 0
    )


    pending_missions = max(
        total_missions -
        completed_missions,
        0
    )


    if total_missions > 0:

        mission_percentage = round(
            (
                completed_missions /
                total_missions
            ) * 100,
            1
        )

    else:

        mission_percentage = 0


    # =====================================================
    # STUDY STREAK
    # =====================================================

    cur.execute(
        """
        SELECT
            current_streak,
            best_streak,
            last_activity
        FROM study_streak
        WHERE username=%s
        """,
        (username,)
    )

    streak_data = cur.fetchone()


    if streak_data:

        current_streak = int(
            streak_data[0] or 0
        )

        best_streak = int(
            streak_data[1] or 0
        )

        last_activity = streak_data[2]

    else:

        current_streak = 0
        best_streak = 0
        last_activity = None


       # =====================================================
    # NOTES
    # =====================================================

    cur.execute(
        """
        SELECT id
        FROM users
        WHERE username=%s
        LIMIT 1
        """,
        (username,)
    )

    user_row = cur.fetchone()

    if user_row:

        user_id = user_row[0]

        cur.execute(
            """
            SELECT COUNT(*)
            FROM notes
            WHERE user_id=%s
            """,
            (user_id,)
        )

        total_notes = int(
            cur.fetchone()[0] or 0
        )

    else:

        total_notes = 0


    # =====================================================
    # REMINDERS
    # =====================================================

    cur.execute(
        """
        SELECT COUNT(*)
        FROM reminders
        WHERE username=%s
        """,
        (username,)
    )

    total_reminders = int(
        cur.fetchone()[0] or 0
    )


    # =====================================================
    # ACHIEVEMENTS
    # =====================================================

    cur.execute(
        """
        SELECT COUNT(*)
        FROM user_achievements
        WHERE username=%s
        """,
        (username,)
    )

    total_achievements = int(
        cur.fetchone()[0] or 0
    )


    # =====================================================
    # OVERALL ACADEMIC SCORE
    # =====================================================

    score_components = []

    if total_classes > 0:
        score_components.append(
            attendance_percentage
        )

    if total_assignments > 0:
        score_components.append(
            assignment_percentage
        )

    if total_missions > 0:
        score_components.append(
            mission_percentage
        )


    if score_components:

        academic_score = round(
            sum(score_components) /
            len(score_components)
        )

    else:

        academic_score = 0


    # =====================================================
    # PERFORMANCE LEVEL
    # =====================================================

    if academic_score >= 90:

        performance_level = "Excellent"
        performance_message = (
            "You're doing exceptionally well. "
            "Keep maintaining this consistency."
        )

    elif academic_score >= 75:

        performance_level = "Very Good"
        performance_message = (
            "Your academic performance is strong. "
            "A little more consistency can push it higher."
        )

    elif academic_score >= 60:

        performance_level = "Good"
        performance_message = (
            "You're on the right track. "
            "Focus on your weaker areas."
        )

    elif academic_score >= 40:

        performance_level = "Needs Focus"
        performance_message = (
            "Your performance needs attention. "
            "Start with the areas showing the lowest score."
        )

    else:

        performance_level = "Needs Improvement"
        performance_message = (
            "Let's build your academic routine "
            "step by step."
        )


    # =====================================================
    # SMART INSIGHTS
    # =====================================================

    insights = []


    # Attendance insight

    if total_classes == 0:

        insights.append({
            "type": "info",
            "icon": "📊",
            "title": "No attendance data",
            "message": (
                "Add your class attendance records "
                "to see your attendance performance."
            )
        })

    elif attendance_percentage >= 85:

        insights.append({
            "type": "success",
            "icon": "🟢",
            "title": "Strong attendance",
            "message": (
                f"Your attendance is {attendance_percentage}%. "
                "Keep maintaining it."
            )
        })

    elif attendance_percentage >= 75:

        insights.append({
            "type": "warning",
            "icon": "🟡",
            "title": "Attendance needs attention",
            "message": (
                f"Your attendance is {attendance_percentage}%. "
                "Try to attend upcoming classes regularly."
            )
        })

    else:

        insights.append({
            "type": "danger",
            "icon": "🔴",
            "title": "Low attendance",
            "message": (
                f"Your attendance is only "
                f"{attendance_percentage}%. "
                "Prioritize upcoming classes."
            )
        })


    # Assignment insight

    if total_assignments == 0:

        insights.append({
            "type": "info",
            "icon": "📝",
            "title": "No assignments yet",
            "message": (
                "Add assignments to track "
                "your submission progress."
            )
        })

    elif pending_assignments == 0:

        insights.append({
            "type": "success",
            "icon": "🎉",
            "title": "Assignments under control",
            "message": (
                "You have completed all "
                "your recorded assignments."
            )
        })

    elif pending_assignments == 1:

        insights.append({
            "type": "warning",
            "icon": "📝",
            "title": "One assignment pending",
            "message": (
                "Finish your remaining assignment "
                "to keep your workload clear."
            )
        })

    else:

        insights.append({
            "type": "danger",
            "icon": "⚠️",
            "title": "Pending assignments",
            "message": (
                f"You currently have "
                f"{pending_assignments} pending assignments."
            )
        })


    # Mission insight

    if total_missions > 0:

        if mission_percentage >= 80:

            insights.append({
                "type": "success",
                "icon": "🎯",
                "title": "Mission performance is excellent",
                "message": (
                    f"You completed "
                    f"{completed_missions} of "
                    f"{total_missions} missions."
                )
            })

        elif mission_percentage >= 50:

            insights.append({
                "type": "warning",
                "icon": "🎯",
                "title": "Keep completing missions",
                "message": (
                    "You're making progress. "
                    "Try completing your remaining missions."
                )
            })

        else:

            insights.append({
                "type": "danger",
                "icon": "💡",
                "title": "Mission completion is low",
                "message": (
                    "Complete small daily missions "
                    "to build a stronger study routine."
                )
            })


    # Streak insight

    if current_streak >= 7:

        insights.append({
            "type": "success",
            "icon": "🔥",
            "title": "Great study streak",
            "message": (
                f"You're on a {current_streak}-day streak. "
                "Keep the momentum going!"
            )
        })

    elif current_streak >= 3:

        insights.append({
            "type": "warning",
            "icon": "🔥",
            "title": "Streak is building",
            "message": (
                f"You have a {current_streak}-day streak. "
                "Keep showing up every day."
            )
        })

    else:

        insights.append({
            "type": "info",
            "icon": "🔥",
            "title": "Build your study streak",
            "message": (
                "Complete academic activities regularly "
                "to build your streak."
            )
        })


    # =====================================================
    # CLOSE DATABASE
    # =====================================================

    cur.close()


    # =====================================================
    # SEND DATA TO TEMPLATE
    # =====================================================

    return render_template(
        "analytics.html",

        attendance_percentage=
            attendance_percentage,

        attended_classes=
            attended_classes,

        total_classes=
            total_classes,

        total_assignments=
            total_assignments,

        completed_assignments=
            completed_assignments,

        pending_assignments=
            pending_assignments,

        assignment_percentage=
            assignment_percentage,

        total_missions=
            total_missions,

        completed_missions=
            completed_missions,

        pending_missions=
            pending_missions,

        mission_percentage=
            mission_percentage,

        current_streak=
            current_streak,

        best_streak=
            best_streak,

        last_activity=
            last_activity,

        total_notes=
            total_notes,

        total_reminders=
            total_reminders,

        total_achievements=
            total_achievements,

        academic_score=
            academic_score,

        performance_level=
            performance_level,

        performance_message=
            performance_message,

        subjects=
            subjects,

        insights=
            insights
    )
# =========================================================
# STUDY RESCUE MODE / PANIC MODE
# =========================================================

@app.route("/study-rescue")
def study_rescue():

    if "username" not in session:
        return redirect("/")

    username = session["username"]

    cur = mysql.connection.cursor()

    # -----------------------------------------------------
    # ATTENDANCE
    # -----------------------------------------------------

    cur.execute(
        """
        SELECT
            COALESCE(SUM(attended), 0),
            COALESCE(SUM(total), 0)
        FROM attendance
        WHERE username=%s
        """,
        (username,)
    )

    attendance_data = cur.fetchone()

    attended = int(attendance_data[0] or 0)
    total_classes = int(attendance_data[1] or 0)

    if total_classes > 0:
        attendance_percentage = round(
            (attended / total_classes) * 100,
            1
        )
    else:
        attendance_percentage = 0

    # -----------------------------------------------------
    # PENDING ASSIGNMENTS
    # -----------------------------------------------------

    cur.execute(
        """
        SELECT
            id,
            title,
            subject,
            due_date
        FROM assignments
        WHERE username=%s
        AND status!='Completed'
        ORDER BY due_date
        """,
        (username,)
    )

    pending_assignments = cur.fetchall()

    # -----------------------------------------------------
    # PENDING REMINDERS
    # -----------------------------------------------------

    cur.execute(
        """
        SELECT
            id,
            title,
            reminder_date,
            reminder_time,
            priority
        FROM reminders
        WHERE username=%s
        AND status!='Completed'
        ORDER BY reminder_date, reminder_time
        """,
        (username,)
    )

    pending_reminders = cur.fetchall()

    # -----------------------------------------------------
    # TODAY'S MISSIONS
    # -----------------------------------------------------

    cur.execute(
        """
        SELECT
            id,
            mission_text,
            is_completed
        FROM daily_missions
        WHERE username=%s
        AND mission_date=%s
        ORDER BY id DESC
        """,
        (
            username,
            date.today()
        )
    )

    today_missions = cur.fetchall()

    # -----------------------------------------------------
    # STREAK
    # -----------------------------------------------------

    cur.execute(
        """
        SELECT current_streak, best_streak
        FROM study_streak
        WHERE username=%s
        LIMIT 1
        """,
        (username,)
    )

    streak_data = cur.fetchone()

    if streak_data:
        current_streak = int(streak_data[0] or 0)
        best_streak = int(streak_data[1] or 0)
    else:
        current_streak = 0
        best_streak = 0

    cur.close()

    # -----------------------------------------------------
    # RESCUE SCORE
    # -----------------------------------------------------

    risk = 0

    if attendance_percentage < 60:
        risk += 40
    elif attendance_percentage < 75:
        risk += 20

    if len(pending_assignments) >= 5:
        risk += 35
    elif len(pending_assignments) >= 3:
        risk += 20
    elif len(pending_assignments) >= 1:
        risk += 10

    if len(pending_reminders) >= 5:
        risk += 15
    elif len(pending_reminders) >= 3:
        risk += 10

    pending_missions = sum(
        1
        for mission in today_missions
        if int(mission[2] or 0) == 0
    )

    if pending_missions >= 3:
        risk += 10

    risk = min(risk, 100)

    if risk >= 70:
        rescue_level = "CRITICAL"
        rescue_message = (
            "Your academic workload needs immediate attention."
        )
    elif risk >= 40:
        rescue_level = "WARNING"
        rescue_message = (
            "You're falling behind in a few areas. "
            "Let's recover one task at a time."
        )
    else:
        rescue_level = "STABLE"
        rescue_message = (
            "You're currently in a manageable position. "
            "Use Rescue Mode to stay ahead."
        )

    # -----------------------------------------------------
    # FIRST PRIORITY
    # -----------------------------------------------------

    priority_task = None

    if pending_assignments:
        priority_task = (
            "Finish assignment: "
            + str(pending_assignments[0][1])
        )

    elif pending_reminders:
        priority_task = (
            "Handle reminder: "
            + str(pending_reminders[0][1])
        )

    elif pending_missions > 0:
        priority_task = (
            "Complete one of today's Daily Missions"
        )

    else:
        priority_task = (
            "Do a focused revision session"
        )

    return render_template(
        "study-rescue.html",
        username=username,
        attendance_percentage=attendance_percentage,
        pending_assignments=pending_assignments,
        pending_reminders=pending_reminders,
        today_missions=today_missions,
        current_streak=current_streak,
        best_streak=best_streak,
        risk=risk,
        rescue_level=rescue_level,
        rescue_message=rescue_message,
        priority_task=priority_task
    )
# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect("/")


# =========================================================
# SERVE UPLOADED FILES
# =========================================================

@app.route("/uploads/<path:filename>")
def uploaded_file(filename):

    if "username" not in session:
        return redirect("/")

    upload_root = app.config["UPLOAD_FOLDER"]

    # First try the exact path
    exact_path = os.path.join(upload_root, filename)

    if os.path.isfile(exact_path):
        return send_from_directory(
            upload_root,
            filename
        )

    # Search inside notes/images and notes/files
    search_folders = [
        os.path.join(upload_root, "notes", "images"),
        os.path.join(upload_root, "notes", "files")
    ]

    for folder in search_folders:

        file_path = os.path.join(
            folder,
            os.path.basename(filename)
        )

        if os.path.isfile(file_path):

            return send_from_directory(
                folder,
                os.path.basename(filename)
            )

    return "File not found", 404
# =========================================================
# NOTE IMAGE
# =========================================================

@app.route("/note-image/<filename>")
def note_image(filename):

    if "username" not in session:
        return redirect("/")

    folder = os.path.join(
        app.config["UPLOAD_FOLDER"],
        "notes",
        "images"
    )

    return send_from_directory(
        folder,
        filename
    )


# =========================================================
# NOTE FILE
# =========================================================

@app.route("/note-file/<filename>")
def note_file(filename):

    if "username" not in session:
        return redirect("/")

    folder = os.path.join(
        app.config["UPLOAD_FOLDER"],
        "notes",
        "files"
    )

    return send_from_directory(
        folder,
        filename
    )
# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":

    app.run(
        debug=True
    )