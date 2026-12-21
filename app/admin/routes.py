
from flask import Blueprint, render_template, abort, redirect, url_for, flash, request
from flask_login import login_required, current_user

from app.database.connection import get_db_connection

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@login_required
def dashboard():

    if current_user.email != "abhishekgupta90058@gmail.com":
        abort(403)

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("SELECT COUNT(*) AS total_users FROM users")
        total_users = cursor.fetchone()["total_users"]

        cursor.execute("SELECT COUNT(*) AS total_equipment FROM equipment")
        total_equipment = cursor.fetchone()["total_equipment"]

        cursor.execute("SELECT COUNT(*) AS total_bookings FROM bookings")
        total_bookings = cursor.fetchone()["total_bookings"]

        return render_template(
            "admin/dashboard.html",
            total_users=total_users,
            total_equipment=total_equipment,
            total_bookings=total_bookings
        )

    finally:
        cursor.close()
        connection.close()



@admin_bp.route("/users")
@login_required
def manage_users():

    if current_user.email != "abhishekgupta90058@gmail.com":
        abort(403)

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                user_id,
                name,
                email,
                phone,
                role,
                is_blocked
            FROM users
            ORDER BY user_id DESC
        """)

        users = cursor.fetchall()

        return render_template(
            "admin/users.html",
            users=users
        )

    finally:
        cursor.close()
        connection.close()


@admin_bp.route("/equipment")
@login_required
def manage_equipment():

    if current_user.email != "abhishekgupta90058@gmail.com":
        abort(403)

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT *
            FROM equipment
            ORDER BY equipment_id DESC
        """)

        equipment_list = cursor.fetchall()

        return render_template(
            "admin/equipment.html",
            equipment_list=equipment_list
        )

    finally:
        cursor.close()
        connection.close()

@admin_bp.route("/bookings")
@login_required
def manage_bookings():

    if current_user.email != "abhishekgupta90058@gmail.com":
        abort(403)

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        
        cursor.execute("""
           SELECT
              b.*,
              renter.name AS renter_name,
              renter.email AS renter_email,
              e.name AS equipment_name,
              e.location,
              owner.name AS owner_name

             FROM bookings b

             JOIN users renter
                 ON b.renter_id = renter.user_id

             JOIN equipment e
                 ON b.equipment_id = e.equipment_id

             JOIN users owner
                 ON e.owner_id = owner.user_id

             ORDER BY b.booking_id DESC
        """)

        bookings = cursor.fetchall()

        return render_template(
            "admin/bookings.html",
            bookings=bookings
        )

    finally:
        cursor.close()
        connection.close()
        

@admin_bp.route("/users/toggle-block/<int:user_id>", methods=["POST"])
@login_required
def toggle_user_block(user_id):

    if current_user.email != "abhishekgupta90058@gmail.com":
        abort(403)

    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT user_id, email, role, is_blocked
            FROM users
            WHERE user_id = %s
        """, (user_id,))

        target_user = cursor.fetchone()

        if not target_user:
            abort(404)

        if target_user["email"] == "abhishekgupta90058@gmail.com":
            flash("Admin account cannot be blocked.", "danger")
            return redirect(url_for("admin.manage_users"))

        if target_user["role"] not in ("owner", "renter"):
            abort(403)

        new_status = 0 if target_user["is_blocked"] else 1

        cursor.execute("""
            UPDATE users
            SET is_blocked = %s
            WHERE user_id = %s
        """, (new_status, user_id))

        connection.commit()

        if new_status:
            flash("User blocked successfully.", "success")
        else:
            flash("User unblocked successfully.", "success")

        return redirect(url_for("admin.manage_users"))

    finally:
        cursor.close()
        connection.close()
       
