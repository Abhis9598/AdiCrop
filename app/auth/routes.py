
import re

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from flask_login import (
    login_user,
    logout_user,
    login_required
)

from mysql.connector import IntegrityError

from app.extensions import bcrypt
from app.database.connection import get_db_connection
from app.auth.user import User


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def validate_name(name):
    name = name.strip()

    if len(name) < 2 or len(name) > 60:
        return False, "Name must contain 2 to 60 characters."

    allowed_separators = " .'-"

    if not all(
        char.isalpha() or char in allowed_separators
        for char in name
    ):
        return False, "Name can contain only letters, spaces, hyphens and apostrophes."

    if sum(char.isalpha() for char in name) < 2:
        return False, "Please enter a valid full name."

    return True, ""


def validate_email(email):
    email = email.strip().lower()

    if len(email) > 254:
        return False, "Email address is too long."

    pattern = r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"

    if not re.fullmatch(pattern, email):
        return False, "Please enter a valid email address."

    if ".." in email:
        return False, "Email cannot contain consecutive dots."

    local_part, domain = email.rsplit("@", 1)

    if len(local_part) > 64:
        return False, "Invalid email address."

    if local_part.startswith(".") or local_part.endswith("."):
        return False, "Invalid email address."

    domain_parts = domain.split(".")

    if any(
        not part or
        part.startswith("-") or
        part.endswith("-")
        for part in domain_parts
    ):
        return False, "Please enter a valid email domain."

    return True, ""


def validate_phone(phone):
    phone = phone.strip()

    if not phone:
        return True, ""

    pattern = r"^(?:\+91[\s-]?)?[6-9]\d{9}$"

    if not re.fullmatch(pattern, phone):
        return False, "Enter a valid 10-digit Indian mobile number."

    return True, ""


def validate_password(password):

    if len(password) < 8:
        return False, "Password must contain at least 8 characters."

    if len(password) > 128:
        return False, "Password cannot exceed 128 characters."

    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter."

    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter."

    if not re.search(r"\d", password):
        return False, "Password must contain at least one number."

    if not re.search(r"[^A-Za-z0-9]", password):
        return False, "Password must contain at least one special character."

    return True, ""


@auth_bp.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        role = request.form.get("role", "").strip().lower()

        # NAME VALIDATION
        valid, message = validate_name(name)

        if not valid:
            flash(message, "danger")
            return render_template(
                "auth/register.html",
                form_data=request.form
            )

        # EMAIL VALIDATION
        valid, message = validate_email(email)

        if not valid:
            flash(message, "danger")
            return render_template(
                "auth/register.html",
                form_data=request.form
            )

        # PHONE VALIDATION
        valid, message = validate_phone(phone)

        if not valid:
            flash(message, "danger")
            return render_template(
                "auth/register.html",
                form_data=request.form
            )

        # CONFIRM PASSWORD VALIDATION
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template(
                "auth/register.html",
                form_data=request.form
            )

        # PASSWORD VALIDATION
        valid, message = validate_password(password)

        if not valid:
            flash(message, "danger")
            return render_template(
                "auth/register.html",
                form_data=request.form
            )

        # ROLE VALIDATION
        if role not in ["owner", "renter"]:
            flash("Please select a valid account type.", "danger")
            return render_template(
                "auth/register.html",
                form_data=request.form
            )

        connection = None
        cursor = None

        try:

            connection = get_db_connection()
            cursor = connection.cursor()

            password_hash = bcrypt.generate_password_hash(
                password
            ).decode("utf-8")

            cursor.execute(
                """
                INSERT INTO users
                (name, email, password_hash, phone, role)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (name, email, password_hash, phone, role)
            )

            connection.commit()

            flash(
                "Registration successful. Please login.",
                "success"
            )

            return redirect(url_for("auth.login"))

        except IntegrityError:

            if connection:
                connection.rollback()

            flash(
                "This email is already registered.",
                "danger"
            )

        except Exception:

            if connection:
                connection.rollback()

            flash(
                "Something went wrong during registration.",
                "danger"
            )

        finally:

            if cursor:
                cursor.close()

            if connection:
                connection.close()

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        valid, message = validate_email(email)

        if not valid:
            flash("Please enter a valid email address.", "danger")
            return render_template("auth/login.html")

        if not password:
            flash("Please enter your password.", "danger")
            return render_template("auth/login.html")

        connection = None
        cursor = None

        try:

            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT
                    user_id,
                    name,
                    email,
                    password_hash,
                    role,
                    is_blocked
                FROM users
                WHERE email = %s
                """,
                (email,)
            )

            user_data = cursor.fetchone()

            if (
                user_data
                and bcrypt.check_password_hash(
                    user_data["password_hash"],
                    password
                )
            ):

                # BLOCKED USER CHECK
                if (
                    user_data["is_blocked"]
                    and user_data["email"] != "abhishekgupta90058@gmail.com"
                ):
                    flash(
                        "Your account has been blocked by the administrator. Please contact support.",
                        "danger"
                    )
                    return render_template("auth/login.html")

                user = User(
                    user_data["user_id"],
                    user_data["name"],
                    user_data["email"],
                    user_data["role"]
                )

                login_user(user)

                if user.email == "abhishekgupta90058@gmail.com":
                    return redirect(url_for("admin.dashboard"))

                elif user.role == "owner":
                    return redirect(url_for("owner.dashboard"))

                elif user.role == "renter":
                    return redirect(url_for("renter.dashboard"))

                return redirect(url_for("auth.login"))

            flash("Invalid email or password.", "danger")

        except Exception:

            flash(
                "Something went wrong during login.",
                "danger"
            )

        finally:

            if cursor:
                cursor.close()

            if connection:
                connection.close()

    return render_template("auth/login.html")



@auth_bp.route("/dashboard")
@login_required
def dashboard():

    return render_template("auth/dashboard.html")

@auth_bp.route("/logout")
@login_required
def logout():

    logout_user()

    flash(
        "You have been logged out successfully.",
        "success"
    )

    return redirect(url_for("landing"))
