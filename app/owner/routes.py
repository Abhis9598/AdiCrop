
from flask import (
    Blueprint,
    render_template,
    abort,
    flash,
    request,
    redirect,
    url_for
)
from datetime import datetime

from flask_login import login_required, current_user
from decimal import Decimal, InvalidOperation

from app.database.connection import get_db_connection

import os
from werkzeug.utils import secure_filename
from flask import current_app


owner_bp = Blueprint(
    "owner",
    __name__,
    url_prefix="/owner"
)


# =====================================================
# CONSTANTS
# =====================================================

ALLOWED_CATEGORIES = {
    "Tractor",
    "Harvester",
    "Rotavator",
    "Cultivator",
    "Seed Drill",
    "Plough",
    "Sprayer",
    "Thresher",
    "Trailer",
    "Other"
}

MAX_RATE = Decimal("99999999.99")


# =====================================================
# HELPER: VALIDATE PRICE
# =====================================================

def validate_price(value):

    if not value:
        raise ValueError

    price = Decimal(value)

    if not price.is_finite():
        raise ValueError

    if price <= 0 or price > MAX_RATE:
        raise ValueError

    if price.as_tuple().exponent < -2:
        raise ValueError

    return price


def get_equipment_image_url(equipment_id):

    upload_folder = os.path.join(
        current_app.static_folder,
        "uploads",
        "equipment"
    )

    allowed_extensions = ["jpg", "jpeg", "png", "webp"]

    for extension in allowed_extensions:

        filename = f"equipment_{equipment_id}.{extension}"

        image_path = os.path.join(upload_folder, filename)

        if os.path.isfile(image_path):

            return url_for(
                "static",
                filename=f"uploads/equipment/{filename}"
            )

    return None


# =====================================================
# OWNER DASHBOARD
# =====================================================

@owner_bp.route("/dashboard")
@login_required
def dashboard():

    if current_user.role != "owner":
        abort(403)

    connection = None
    cursor = None

    stats = {
        "total_equipment": 0,
        "available_equipment": 0,
        "total_bookings": 0,
        "pending_bookings": 0
    }

    recent_bookings = []

    try:

        connection = get_db_connection()
        connection.start_transaction()
        cursor = connection.cursor(dictionary=True)

        # Equipment statistics
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total_equipment,
                COALESCE(
                    SUM(
                        CASE
                            WHEN availability = 'available'
                            THEN 1
                            ELSE 0
                        END
                    ), 0
                ) AS available_equipment
            FROM equipment
            WHERE owner_id = %s
            """,
            (current_user.id,)
        )

        equipment_stats = cursor.fetchone()

        # Booking statistics
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total_bookings,
                COALESCE(
                    SUM(
                        CASE
                            WHEN b.booking_status = 'pending'
                            THEN 1
                            ELSE 0
                        END
                    ), 0
                ) AS pending_bookings
            FROM bookings b
            JOIN equipment e
                ON b.equipment_id = e.equipment_id
            WHERE e.owner_id = %s
            """,
            (current_user.id,)
        )

        booking_stats = cursor.fetchone()

        if equipment_stats:
            stats.update(equipment_stats)

        if booking_stats:
            stats.update(booking_stats)

        # Latest five booking requests
        cursor.execute(
            """
            SELECT
                b.booking_id,
                b.start_datetime,
                b.end_datetime,
                b.total_price,
                b.booking_status,
                b.created_at,
                e.name AS equipment_name,
                u.name AS renter_name
            FROM bookings b
            JOIN equipment e
                ON b.equipment_id = e.equipment_id
            JOIN users u
                ON b.renter_id = u.user_id
            WHERE e.owner_id = %s
            ORDER BY b.created_at DESC
            LIMIT 5
            """,
            (current_user.id,)
        )

        recent_bookings = cursor.fetchall()

    except Exception:

        flash(
            "Unable to load dashboard information. Please try again.",
            "danger"
        )

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return render_template(
        "owner/dashboard.html",
        stats=stats,
        recent_bookings=recent_bookings
    )

# ---------------------------------------------
# EQUIPMENT IMAGE CONFIGURATION
# ---------------------------------------------

ALLOWED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024


def validate_equipment_image(file):

    if not file or not file.filename:
        return False, "Equipment photograph is required."

    filename = secure_filename(file.filename)

    if "." not in filename:
        return False, "Invalid image filename."

    extension = filename.rsplit(".", 1)[1].lower()

    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        return False, "Only JPG, JPEG, PNG and WEBP images are allowed."

    file.stream.seek(0, os.SEEK_END)
    file_size = file.stream.tell()
    file.stream.seek(0)

    if file_size == 0:
        return False, "Selected image is empty."

    if file_size > MAX_IMAGE_SIZE:
        return False, "Image size must not exceed 5 MB."

    # Verify actual image file signature
    header = file.stream.read(12)
    file.stream.seek(0)

    is_jpeg = header.startswith(b"\xff\xd8\xff")
    is_png = header.startswith(b"\x89PNG\r\n\x1a\n")
    is_webp = (
        header[:4] == b"RIFF"
        and header[8:12] == b"WEBP"
    )

    if not (is_jpeg or is_png or is_webp):
        return False, "The uploaded file is not a valid supported image."

    if (
        (extension in {"jpg", "jpeg"} and not is_jpeg)
        or (extension == "png" and not is_png)
        or (extension == "webp" and not is_webp)
    ):
        return False, "Image extension does not match its file format."

    return True, extension


def get_equipment_upload_folder():

    upload_folder = os.path.join(
        current_app.static_folder,
        "uploads",
        "equipment"
    )

    os.makedirs(upload_folder, exist_ok=True)

    return upload_folder
# =====================================================
# ADD EQUIPMENT
# =====================================================


@owner_bp.route("/equipment/add", methods=["GET", "POST"])
@login_required
def add_equipment():

    if current_user.role != "owner":
        abort(403)

    # GET REQUEST
    if request.method == "GET":
        return render_template(
            "owner/add_equipment.html",
            form_data={}
        )

    # ---------------------------------------------
    # COLLECT FORM DATA
    # ---------------------------------------------

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    description = request.form.get("description", "").strip()
    location = request.form.get("location", "").strip()

    driver_available = (
        request.form.get("driver_available") == "on"
    )

    hourly_rate_input = request.form.get(
        "hourly_rate", ""
    ).strip()

    daily_rate_input = request.form.get(
        "daily_rate", ""
    ).strip()

    hourly_combined_input = request.form.get(
        "hourly_combined_rate", ""
    ).strip()

    daily_combined_input = request.form.get(
        "daily_combined_rate", ""
    ).strip()

    form_data = request.form

    # ---------------------------------------------
    # IMAGE VALIDATION
    # ---------------------------------------------

    equipment_image = request.files.get("equipment_image")

    image_valid, image_result = validate_equipment_image(
        equipment_image
    )

    if not image_valid:
        flash(image_result, "danger")
        return render_template(
            "owner/add_equipment.html",
            form_data=form_data
        )

    image_extension = image_result

    # ---------------------------------------------
    # BASIC VALIDATION
    # ---------------------------------------------

    if not name or len(name) > 120:
        flash(
            "Equipment name is required (maximum 120 characters).",
            "danger"
        )
        return render_template(
            "owner/add_equipment.html",
            form_data=form_data
        )

    if category not in ALLOWED_CATEGORIES:
        flash("Please select a valid equipment category.", "danger")
        return render_template(
            "owner/add_equipment.html",
            form_data=form_data
        )

    if len(description) > 5000:
        flash("Description cannot exceed 5000 characters.", "danger")
        return render_template(
            "owner/add_equipment.html",
            form_data=form_data
        )

    if not location or len(location) > 200:
        flash(
            "Location is required (maximum 200 characters).",
            "danger"
        )
        return render_template(
            "owner/add_equipment.html",
            form_data=form_data
        )

    # ---------------------------------------------
    # EQUIPMENT PRICE VALIDATION
    # ---------------------------------------------

    try:
        hourly_rate = validate_price(hourly_rate_input)
        daily_rate = validate_price(daily_rate_input)

    except (InvalidOperation, ValueError):
        flash(
            "Enter valid hourly and daily rates greater than zero (maximum 2 decimal places).",
            "danger"
        )
        return render_template(
            "owner/add_equipment.html",
            form_data=form_data
        )

    # ---------------------------------------------
    # DRIVER PRICE VALIDATION
    # ---------------------------------------------

    hourly_combined_rate = None
    daily_combined_rate = None

    if driver_available:

        try:
            hourly_combined_rate = validate_price(
                hourly_combined_input
            )

            daily_combined_rate = validate_price(
                daily_combined_input
            )

            if (
                hourly_combined_rate < hourly_rate
                or daily_combined_rate < daily_rate
            ):
                raise ValueError

        except (InvalidOperation, ValueError):
            flash(
                "Driver-inclusive rates must be valid and cannot be lower than equipment-only rates.",
                "danger"
            )
            return render_template(
                "owner/add_equipment.html",
                form_data=form_data
            )

    # ---------------------------------------------
    # DATABASE INSERT + IMAGE SAVE
    # ---------------------------------------------

    connection = None
    cursor = None
    saved_image_path = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO equipment (
                owner_id,
                name,
                category,
                description,
                location,
                hourly_rate,
                daily_rate,
                driver_available,
                hourly_combined_rate,
                daily_combined_rate,
                availability
            )
            VALUES (
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, 'available'
            )
            """,
            (
                current_user.id,
                name,
                category,
                description or None,
                location,
                hourly_rate,
                daily_rate,
                driver_available,
                hourly_combined_rate,
                daily_combined_rate
            )
        )

        equipment_id = cursor.lastrowid

        upload_folder = get_equipment_upload_folder()

        image_filename = (
            f"equipment_{equipment_id}.{image_extension}"
        )

        saved_image_path = os.path.join(
            upload_folder,
            image_filename
        )

        equipment_image.save(saved_image_path)

        connection.commit()

        flash("Equipment listed successfully!", "success")

        return redirect(url_for("owner.dashboard"))

    except Exception as error:

        if connection:
            connection.rollback()

        if saved_image_path and os.path.exists(saved_image_path):
            os.remove(saved_image_path)

        print("EQUIPMENT INSERT ERROR:", repr(error))

        flash(
            "Unable to save equipment. Please try again.",
            "danger"
        )

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return render_template(
        "owner/add_equipment.html",
        form_data=form_data
    )

# =====================================================
# MY EQUIPMENT
# =====================================================

@owner_bp.route("/equipment")
@login_required
def my_equipment():

    if current_user.role != "owner":
        abort(403)

    connection = None
    cursor = None
    equipment_list = []

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                equipment_id,
                name,
                category,
                description,
                location,
                hourly_rate,
                daily_rate,
                driver_available,
                hourly_combined_rate,
                daily_combined_rate,
                availability,
                created_at
            FROM equipment
            WHERE owner_id = %s
            ORDER BY created_at DESC
            """,
            (current_user.id,)
        )

        equipment_list = cursor.fetchall()
        for equipment in equipment_list:
                   equipment["image_url"] = get_equipment_image_url(
                      equipment["equipment_id"]
                    )

    except Exception:
        flash(
            "Unable to load your equipment. Please try again.",
            "danger"
        )

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return render_template(
        "owner/my_equipment.html",
        equipment_list=equipment_list
    )
    
    

# =====================================================
# EDIT EQUIPMENT
# =====================================================

@owner_bp.route("/equipment/edit/<int:equipment_id>", methods=["GET", "POST"])
@login_required
def edit_equipment(equipment_id):

    if current_user.role != "owner":
        abort(403)

    connection = None
    cursor = None

    equipment = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Fetch equipment belonging to logged-in owner
        cursor.execute(
            """
            SELECT *
            FROM equipment
            WHERE equipment_id = %s
              AND owner_id = %s
            """,
            (equipment_id, current_user.id)
        )

        equipment = cursor.fetchone()
        form_data = equipment

        if not equipment:
            abort(404)

        if request.method == "POST":

            name = request.form.get("name", "").strip()
            category = request.form.get("category", "").strip()
            description = request.form.get("description", "").strip()
            location = request.form.get("location", "").strip()

            driver_available = (
                request.form.get("driver_available") == "on"
            )

            # Keep existing availability unless separately changed
            hourly_rate_input = request.form.get(
                "hourly_rate", ""
            ).strip()

            daily_rate_input = request.form.get(
                "daily_rate", ""
            ).strip()

            hourly_combined_input = request.form.get(
                "hourly_combined_rate", ""
            ).strip()

            daily_combined_input = request.form.get(
                "daily_combined_rate", ""
            ).strip()

            form_data = request.form
            
            

            # Basic validation
            if not name or len(name) > 120:
                flash("Equipment name is required (maximum 120 characters).", "danger")

            elif category not in ALLOWED_CATEGORIES:
                flash("Please select a valid equipment category.", "danger")

            elif len(description) > 5000:
                flash("Description cannot exceed 5000 characters.", "danger")

            elif not location or len(location) > 200:
                flash("Location is required (maximum 200 characters).", "danger")

            else:

                try:
                    hourly_rate = validate_price(hourly_rate_input)
                    daily_rate = validate_price(daily_rate_input)

                    hourly_combined_rate = None
                    daily_combined_rate = None

                    if driver_available:
                        hourly_combined_rate = validate_price(
                            hourly_combined_input
                        )

                        daily_combined_rate = validate_price(
                            daily_combined_input
                        )

                        if (
                            hourly_combined_rate < hourly_rate
                            or daily_combined_rate < daily_rate
                        ):
                            raise ValueError

                except (InvalidOperation, ValueError):
                    flash(
                        "Please enter valid equipment and driver-inclusive prices.",
                        "danger"
                    )

                else:

                    cursor.execute(
                        """
                        UPDATE equipment
                        SET
                            name = %s,
                            category = %s,
                            description = %s,
                            location = %s,
                            hourly_rate = %s,
                            daily_rate = %s,
                            driver_available = %s,
                            hourly_combined_rate = %s,
                            daily_combined_rate = %s
                        WHERE equipment_id = %s
                          AND owner_id = %s
                        """,
                        (
                            name,
                            category,
                            description or None,
                            location,
                            hourly_rate,
                            daily_rate,
                            driver_available,
                            hourly_combined_rate,
                            daily_combined_rate,
                            equipment_id,
                            current_user.id
                        )
                    )

                    connection.commit()

                    flash(
                        "Equipment details updated successfully!",
                        "success"
                    )

                    return redirect(
                        url_for("owner.my_equipment")
                    )

                return render_template(
                    "owner/edit_equipment.html",
                    equipment=equipment,
                    form_data=form_data
                )

        return render_template(
            "owner/edit_equipment.html",
            equipment=equipment,
            form_data=form_data
        )

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


@owner_bp.route("/equipment/delete/<int:equipment_id>", methods=["POST"])
@login_required
def delete_equipment(equipment_id):

    if current_user.role != "owner":
        abort(403)

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        connection.start_transaction()

        cursor = connection.cursor(dictionary=True)

        # Verify equipment ownership and lock the equipment row
        cursor.execute(
            """
            SELECT equipment_id
            FROM equipment
            WHERE equipment_id = %s
              AND owner_id = %s
            FOR UPDATE
            """,
            (equipment_id, current_user.id)
        )

        equipment = cursor.fetchone()

        if not equipment:
            connection.rollback()
            flash("Equipment not found or you are not authorized to delete it.", "danger")
            return redirect(url_for("owner.my_equipment"))

        # Preserve equipment that has booking history
        cursor.execute(
            """
            SELECT booking_id
            FROM bookings
            WHERE equipment_id = %s
            LIMIT 1
            """,
            (equipment_id,)
        )

        existing_booking = cursor.fetchone()

        if existing_booking:
            connection.rollback()
            flash(
                "This equipment cannot be deleted because it has booking history.",
                "warning"
            )
            return redirect(url_for("owner.my_equipment"))

        # Delete only the owner's equipment
        cursor.execute(
            """
            DELETE FROM equipment
            WHERE equipment_id = %s
              AND owner_id = %s
            """,
            (equipment_id, current_user.id)
        )

        connection.commit()

        flash("Equipment deleted successfully.", "success")
        return redirect(url_for("owner.my_equipment"))

    except Exception:
        if connection:
            connection.rollback()

        flash("Unable to delete equipment. Please try again.", "danger")
        return redirect(url_for("owner.my_equipment"))

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


@owner_bp.route("/equipment/availability/<int:equipment_id>", methods=["POST"])
@login_required
def update_equipment_availability(equipment_id):

    if current_user.role != "owner":
        abort(403)

    connection = None
    cursor = None

    try:
        new_availability = request.form.get(
            "availability", ""
        ).strip()

        # Validate submitted availability
        if new_availability not in {"available", "unavailable"}:
            flash("Invalid availability selection.", "danger")
            return redirect(url_for("owner.my_equipment"))

        connection = get_db_connection()
        cursor = connection.cursor()

        # Update only equipment belonging to the logged-in owner
        cursor.execute(
            """
            UPDATE equipment
            SET availability = %s
            WHERE equipment_id = %s
              AND owner_id = %s
            """,
            (
                new_availability,
                equipment_id,
                current_user.id
            )
        )

        if cursor.rowcount == 0:
            connection.rollback()
            flash(
                "Equipment not found or availability is already unchanged.",
                "warning"
            )
            return redirect(url_for("owner.my_equipment"))

        connection.commit()

        flash(
            f"Equipment marked as {new_availability}.",
            "success"
        )

    except Exception:
        if connection:
            connection.rollback()

        flash(
            "Unable to update equipment availability. Please try again.",
            "danger"
        )

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return redirect(url_for("owner.my_equipment"))

# =====================================================
# OWNER BOOKING REQUESTS
# =====================================================

@owner_bp.route("/bookings")
@login_required
def booking_requests():

    if current_user.role != "owner":
        abort(403)

    connection = None
    cursor = None
    bookings = []

    stats = {
        "total": 0,
        "pending": 0,
        "approved": 0,
        "completed": 0
    }

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Booking statistics for this owner's equipment
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(
                    CASE WHEN b.booking_status = 'pending'
                    THEN 1 ELSE 0 END
                ), 0) AS pending,
                COALESCE(SUM(
                    CASE WHEN b.booking_status = 'approved'
                    THEN 1 ELSE 0 END
                ), 0) AS approved,
                COALESCE(SUM(
                    CASE WHEN b.booking_status = 'completed'
                    THEN 1 ELSE 0 END
                ), 0) AS completed
            FROM bookings b
            JOIN equipment e
                ON b.equipment_id = e.equipment_id
            WHERE e.owner_id = %s
            """,
            (current_user.id,)
        )

        stats_result = cursor.fetchone()

        if stats_result:
            stats.update(stats_result)

        # Fetch all booking requests for this owner
        cursor.execute(
            """
            SELECT
                b.booking_id,
                b.start_datetime,
                b.end_datetime,
                b.duration_type,
                b.duration_units,
                b.driver_required,
                b.total_price,
                b.booking_status,
                b.created_at,

                e.equipment_id,
                e.name AS equipment_name,
                e.category AS equipment_category,
                e.location AS equipment_location,

                u.name AS renter_name,
                u.email AS renter_email,
                u.phone AS renter_phone

            FROM bookings b

            JOIN equipment e
                ON b.equipment_id = e.equipment_id

            JOIN users u
                ON b.renter_id = u.user_id

            WHERE e.owner_id = %s

            ORDER BY
                CASE
                    WHEN b.booking_status = 'pending' THEN 1
                    WHEN b.booking_status = 'approved' THEN 2
                    ELSE 3
                END,
                b.created_at DESC
            """,
            (current_user.id,)
        )

        bookings = cursor.fetchall()

    except Exception:
        flash(
            "Unable to load booking requests. Please try again.",
            "danger"
        )

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return render_template(
        "owner/booking_requests.html",
        bookings=bookings,
        stats=stats
    )
    
   
# =====================================================
# APPROVE / REJECT BOOKING REQUEST
# =====================================================

@owner_bp.route(
    "/bookings/<int:booking_id>/update",
    methods=["POST"]
)
@login_required
def update_booking_status(booking_id):

    if current_user.role != "owner":
        abort(403)

    new_status = request.form.get("status", "").strip()

    if new_status not in {"approved", "rejected"}:
        flash("Invalid booking action.", "danger")
        return redirect(url_for("owner.booking_requests"))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Lock and verify booking ownership
        cursor.execute(
            """
            SELECT
                b.booking_id,
                b.booking_status,
                b.equipment_id,
                b.start_datetime,
                b.end_datetime,
                e.availability
            FROM bookings b
            JOIN equipment e
                ON b.equipment_id = e.equipment_id
            WHERE b.booking_id = %s
              AND e.owner_id = %s
            FOR UPDATE
            """,
            (booking_id, current_user.id)
        )

        booking = cursor.fetchone()

        if not booking:
            connection.rollback()
            flash("Booking not found or unauthorized.", "danger")
            return redirect(url_for("owner.booking_requests"))

        if booking["booking_status"] != "pending":
            connection.rollback()
            flash("This booking has already been processed.", "warning")
            return redirect(url_for("owner.booking_requests"))
        
                # Check equipment availability before approval
        if (
            new_status == "approved"
            and booking["availability"] != "available"
        ):
            connection.rollback()

            flash(
                "This equipment is currently unavailable and cannot be approved.",
                "danger"
            )

            return redirect(url_for("owner.booking_requests"))

        # Prevent overlapping approved bookings
        if new_status == "approved":
            
                        # Lock equipment row to prevent concurrent approvals
            cursor.execute(
                """
                SELECT equipment_id, availability
                FROM equipment
                WHERE equipment_id = %s
                  AND owner_id = %s
                FOR UPDATE
                """,
                (
                    booking["equipment_id"],
                    current_user.id
                )
            )

            locked_equipment = cursor.fetchone()

            if (
                not locked_equipment
                or locked_equipment["availability"] != "available"
            ):
                connection.rollback()

                flash(
                    "Equipment is unavailable or no longer accessible.",
                    "danger"
                )

                return redirect(url_for("owner.booking_requests"))

            cursor.execute(
                """
                SELECT booking_id
                FROM bookings
                WHERE equipment_id = %s
                  AND booking_id != %s
                  AND booking_status = 'approved'
                  AND start_datetime < %s
                  AND end_datetime > %s
                LIMIT 1
                """,
                (
                    booking["equipment_id"],
                    booking_id,
                    booking["end_datetime"],
                    booking["start_datetime"]
                )
            )

            conflict = cursor.fetchone()

            if conflict:
                connection.rollback()
                flash(
                    "This equipment already has an overlapping approved booking.",
                    "danger"
                )
                return redirect(url_for("owner.booking_requests"))

        cursor.execute(
            """
            UPDATE bookings
            SET booking_status = %s
            WHERE booking_id = %s
              AND booking_status = 'pending'
            """,
            (new_status, booking_id)
        )

        connection.commit()

        if new_status == "approved":
            flash("Booking approved successfully!", "success")
        else:
            flash("Booking rejected successfully.", "success")

    except Exception:
        if connection:
            connection.rollback()

        flash(
            "Unable to update booking status. Please try again.",
            "danger"
        )

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return redirect(url_for("owner.booking_requests"))



@owner_bp.route(
    "/bookings/<int:booking_id>/complete",
    methods=["POST"]
)
@login_required
def complete_booking(booking_id):

    if current_user.role != "owner":
        abort(403)

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        connection.start_transaction()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                b.booking_id,
                b.booking_status,
                b.end_datetime
            FROM bookings b
            JOIN equipment e
                ON b.equipment_id = e.equipment_id
            WHERE b.booking_id = %s
              AND e.owner_id = %s
            FOR UPDATE
            """,
            (booking_id, current_user.id)
        )

        booking = cursor.fetchone()

        if not booking:
            connection.rollback()
            flash(
                "Booking not found or unauthorized.",
                "danger"
            )
            return redirect(url_for("owner.booking_requests"))

        if booking["booking_status"] != "approved":
            connection.rollback()
            flash(
                "Only approved bookings can be marked as completed.",
                "warning"
            )
            return redirect(url_for("owner.booking_requests"))

        # Check scheduled rental end time
        if booking["end_datetime"] > datetime.now():
            connection.rollback()
            flash(
                "This rental cannot be completed before its scheduled end time.",
                "warning"
            )
            return redirect(url_for("owner.booking_requests"))

        cursor.execute(
            """
            UPDATE bookings
            SET booking_status = 'completed'
            WHERE booking_id = %s
              AND booking_status = 'approved'
            """,
            (booking_id,)
        )

        if cursor.rowcount != 1:
            connection.rollback()
            flash(
                "Unable to complete this booking.",
                "warning"
            )
            return redirect(url_for("owner.booking_requests"))

        connection.commit()

        flash(
            "Booking marked as completed successfully!",
            "success"
        )

    except Exception as error:
        if connection:
            connection.rollback()

        print("BOOKING COMPLETION ERROR:", repr(error))

        flash(
            "Unable to complete booking. Please try again.",
            "danger"
        )

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return redirect(url_for("owner.booking_requests"))

 