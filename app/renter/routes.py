import os
from flask import current_app
from flask import Blueprint, render_template, abort, flash, request, redirect, url_for
from flask_login import login_required, current_user
from app.database.connection import get_db_connection

renter_bp = Blueprint(
    "renter",
    __name__,
    url_prefix="/renter"
)


@renter_bp.route("/dashboard")
@login_required
def dashboard():

    if current_user.role != "renter":
        abort(403)

    connection = None
    cursor = None

    stats = {
        "total_bookings": 0,
        "pending_bookings": 0,
        "approved_bookings": 0,
        "completed_bookings": 0
    }

    recent_bookings = []

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                COUNT(*) AS total_bookings,
                COALESCE(SUM(
                    CASE WHEN booking_status = 'pending'
                    THEN 1 ELSE 0 END
                ), 0) AS pending_bookings,
                COALESCE(SUM(
                    CASE WHEN booking_status = 'approved'
                    THEN 1 ELSE 0 END
                ), 0) AS approved_bookings,
                COALESCE(SUM(
                    CASE WHEN booking_status = 'completed'
                    THEN 1 ELSE 0 END
                ), 0) AS completed_bookings
            FROM bookings
            WHERE renter_id = %s
            """,
            (current_user.id,)
        )

        stats = cursor.fetchone()

        cursor.execute(
            """
            SELECT
                b.booking_id,
                b.start_datetime,
                b.end_datetime,
                b.total_price,
                b.booking_status,
                e.name AS equipment_name,
                e.location AS equipment_location
            FROM bookings b
            JOIN equipment e
                ON b.equipment_id = e.equipment_id
            WHERE b.renter_id = %s
            ORDER BY b.created_at DESC
            LIMIT 5
            """,
            (current_user.id,)
        )

        recent_bookings = cursor.fetchall()

    except Exception:
        flash(
            "Unable to load renter dashboard. Please try again.",
            "danger"
        )

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return render_template(
        "renter/dashboard.html",
        stats=stats,
        recent_bookings=recent_bookings
    )

# ---------------------------------------------
# EQUIPMENT IMAGE HELPER
# ---------------------------------------------

def get_equipment_image_url(equipment_id):

    upload_folder = os.path.join(
        current_app.static_folder,
        "uploads",
        "equipment"
    )

    allowed_extensions = ["jpg", "jpeg", "png", "webp"]

    for extension in allowed_extensions:

        filename = f"equipment_{equipment_id}.{extension}"

        image_path = os.path.join(
            upload_folder,
            filename
        )

        if os.path.isfile(image_path):

            return url_for(
                "static",
                filename=f"uploads/equipment/{filename}"
            )

    return None
@renter_bp.route("/marketplace")
@login_required
def marketplace():

    if current_user.role != "renter":
        abort(403)

    connection = None
    cursor = None

    equipment_list = []
    categories = []

    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    location = request.args.get("location", "").strip()

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Base query: Show only available equipment
        query = """
            SELECT
                e.*,
                u.name AS owner_name
            FROM equipment e
            JOIN users u
                ON e.owner_id = u.user_id
            WHERE e.availability = 'available'
        """

        params = []

        # Equipment name search
        if search:
            query += " AND e.name LIKE %s"
            params.append(f"%{search}%")

        # Category filter
        if category:
            query += " AND e.category = %s"
            params.append(category)

        # Location filter
        if location:
            query += " AND e.location LIKE %s"
            params.append(f"%{location}%")

        query += " ORDER BY e.created_at DESC"

        cursor.execute(query, tuple(params))
        equipment_list = cursor.fetchall()
                # Attach uploaded equipment image URLs
        for equipment in equipment_list:

            equipment["image_url"] = get_equipment_image_url(
                equipment["equipment_id"]
            )

        # Fetch available equipment categories
        cursor.execute(
            """
            SELECT DISTINCT category
            FROM equipment
            WHERE availability = 'available'
            ORDER BY category
            """
        )

        categories = [
            row["category"] for row in cursor.fetchall()
        ]

    except Exception:
        flash(
            "Unable to load marketplace. Please try again.",
            "danger"
        )

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return render_template(
        "renter/marketplace.html",
        equipment_list=equipment_list,
        categories=categories,
        search=search,
        selected_category=category,
        location=location
    )

@renter_bp.route("/equipment/<int:equipment_id>")
@login_required
def equipment_details(equipment_id):

    if current_user.role != "renter":
        abort(403)

    connection = None
    cursor = None
    equipment = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                e.*,
                u.name AS owner_name
            FROM equipment e
            JOIN users u
                ON e.owner_id = u.user_id
            WHERE e.equipment_id = %s
            AND e.availability = 'available'
            """,
            (equipment_id,)
        )

        equipment = cursor.fetchone()
        if equipment:
            equipment["image_url"] = get_equipment_image_url(
                equipment["equipment_id"]
            )

    except Exception:
        flash(
            "Unable to load equipment details. Please try again.",
            "danger"
        )

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    if equipment is None:
        abort(404)

    return render_template(
        "renter/equipment_details.html",
        equipment=equipment
    )


# =====================================================
# RENTER BOOKING HISTORY
# =====================================================

@renter_bp.route("/bookings")
@login_required
def my_bookings():

    if current_user.role != "renter":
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

        # Booking statistics
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total,

                COALESCE(SUM(
                    CASE WHEN booking_status = 'pending'
                    THEN 1 ELSE 0 END
                ), 0) AS pending,

                COALESCE(SUM(
                    CASE WHEN booking_status = 'approved'
                    THEN 1 ELSE 0 END
                ), 0) AS approved,

                COALESCE(SUM(
                    CASE WHEN booking_status = 'completed'
                    THEN 1 ELSE 0 END
                ), 0) AS completed

            FROM bookings
            WHERE renter_id = %s
            """,
            (current_user.id,)
        )

        stats_result = cursor.fetchone()

        if stats_result:
            stats.update(stats_result)

        # Fetch renter's booking history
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

                e.name AS equipment_name,
                e.category AS equipment_category,
                e.location AS equipment_location,

                u.name AS owner_name,
                u.phone AS owner_phone

            FROM bookings b

            JOIN equipment e
                ON b.equipment_id = e.equipment_id

            JOIN users u
                ON e.owner_id = u.user_id

            WHERE b.renter_id = %s

            ORDER BY b.created_at DESC
            """,
            (current_user.id,)
        )

        bookings = cursor.fetchall()

    except Exception:
        flash(
            "Unable to load booking history. Please try again.",
            "danger"
        )

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return render_template(
        "renter/my_bookings.html",
        bookings=bookings,
        stats=stats
    )

# =====================================================
# RENTER BOOKING CANCELLATION
# =====================================================

@renter_bp.route(
    "/bookings/<int:booking_id>/cancel",
    methods=["POST"]
)
@login_required
def cancel_booking(booking_id):

    if current_user.role != "renter":
        abort(403)

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Verify booking ownership and current status
        cursor.execute(
            """
            SELECT booking_id, booking_status
            FROM bookings
            WHERE booking_id = %s
              AND renter_id = %s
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

            return redirect(url_for("renter.my_bookings"))

        # Only pending bookings can be cancelled
        if booking["booking_status"] != "pending":
            connection.rollback()

            flash(
                "Only pending bookings can be cancelled.",
                "warning"
            )

            return redirect(url_for("renter.my_bookings"))

        # Update booking status
        cursor.execute(
            """
            UPDATE bookings
            SET booking_status = 'cancelled'
            WHERE booking_id = %s
              AND renter_id = %s
              AND booking_status = 'pending'
            """,
            (booking_id, current_user.id)
        )

        if cursor.rowcount != 1:
            connection.rollback()

            flash(
                "Unable to cancel this booking. Please try again.",
                "warning"
            )

            return redirect(url_for("renter.my_bookings"))

        connection.commit()

        flash(
            "Booking cancelled successfully.",
            "success"
        )

    except Exception:
        if connection:
            connection.rollback()

        flash(
            "Unable to cancel booking. Please try again.",
            "danger"
        )

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return redirect(url_for("renter.my_bookings"))
