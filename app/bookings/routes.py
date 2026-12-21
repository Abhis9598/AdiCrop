
from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort
)

from flask_login import login_required, current_user

from app.database.connection import get_db_connection

from app.services.booking_service import (
    calculate_booking_details,
    BookingError
)


bookings_bp = Blueprint(
    "bookings",
    __name__,
    url_prefix="/bookings"
)


@bookings_bp.route("/request/<int:equipment_id>", methods=["GET", "POST"])
@login_required
def create_booking(equipment_id):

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
        if equipment is None:
          abort(404)


        if request.method == "POST":

            start_input = request.form.get(
                "start_datetime", ""
            ).strip()

            duration_type = request.form.get(
                "duration_type", ""
            ).strip()

            duration_units = request.form.get(
                "duration_units", ""
            ).strip()

            driver_input = request.form.get(
                "driver_required", ""
            ).strip().lower()

            if driver_input not in {"yes", "no"}:
                raise BookingError("Please select a valid driver option.")
            
            if driver_input == "yes" and not equipment["driver_available"]:
                 raise BookingError(
                "Driver service is not available for this equipment."
                )

            try:
                start_datetime = datetime.strptime(
                    start_input,
                    "%Y-%m-%dT%H:%M"
                )
            except ValueError:
                raise BookingError(
                    "Please select a valid booking start date and time."
                )

            booking = calculate_booking_details(
                equipment=equipment,
                start_datetime=start_datetime,
                duration_type=duration_type,
                duration_units=duration_units,
                driver_required=(driver_input == "yes")
            )
            connection.start_transaction()

            # Lock equipment row to serialize requests
            cursor.execute(
                """
                SELECT equipment_id, availability
                FROM equipment
                WHERE equipment_id = %s
                FOR UPDATE
                """,
                (equipment_id,)
            )

            locked_equipment = cursor.fetchone()

            if (
                locked_equipment is None
                or locked_equipment["availability"] != "available"
            ):
                raise BookingError(
                    "This equipment is currently unavailable."
                )

            cursor.execute(
                """
                SELECT booking_id
                FROM bookings
                WHERE equipment_id = %s
                AND booking_status IN ('pending', 'approved')
                AND start_datetime < %s
                AND end_datetime > %s
                LIMIT 1
                """,
                (
                    equipment_id,
                    booking["end_datetime"],
                    booking["start_datetime"]
                )
            )

            conflict = cursor.fetchone()

            if conflict:
                raise BookingError(
                    "This equipment is already booked during your selected time."
                )

            cursor.execute(
                """
                INSERT INTO bookings (
                    renter_id,
                    equipment_id,
                    start_datetime,
                    end_datetime,
                    duration_type,
                    duration_units,
                    driver_required,
                    total_price,
                    booking_status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'pending')
                """,
                (
                    current_user.id,
                    equipment_id,
                    booking["start_datetime"],
                    booking["end_datetime"],
                    booking["duration_type"],
                    booking["duration_units"],
                    booking["driver_required"],
                    booking["total_price"]
                )
            )

            connection.commit()

            flash(
                "Booking request submitted successfully!",
                "success"
            )

            return redirect(
                url_for("renter.my_bookings")
            )

    except BookingError as error:

        if connection and connection.in_transaction:
            connection.rollback()

        flash(str(error), "danger")

    except Exception:

        if connection and connection.in_transaction:
            connection.rollback()

        flash(
            "Unable to submit booking request. Please try again.",
            "danger"
        )
        

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()
        
        
    return render_template(
        "bookings/booking_form.html",
        equipment=equipment
    )
