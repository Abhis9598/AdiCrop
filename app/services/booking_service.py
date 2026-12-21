
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


class BookingError(Exception):
    """Raised when a booking request fails validation."""
    pass


def calculate_booking_details(
    equipment,
    start_datetime,
    duration_type,
    duration_units,
    driver_required
):
    """
    Validate booking inputs and calculate rental details.
    """

    if duration_type not in {"hourly", "daily"}:
        raise BookingError("Please select a valid rental duration.")

    try:
        duration_units = int(duration_units)
    except (TypeError, ValueError):
        raise BookingError("Please enter a valid rental duration.")

    if duration_units <= 0:
        raise BookingError("Rental duration must be greater than zero.")

    if duration_type == "hourly" and duration_units > 720:
        raise BookingError("Hourly rental cannot exceed 720 hours.")

    if duration_type == "daily" and duration_units > 365:
        raise BookingError("Daily rental cannot exceed 365 days.")


    if not isinstance(start_datetime, datetime):
        raise BookingError("Invalid booking start date and time.")

    if start_datetime <= datetime.now():
       raise BookingError(
        "Booking must start in the future. Please select a later date and time."
         )

    if duration_type == "hourly":
        end_datetime = start_datetime + timedelta(
            hours=duration_units
        )
    else:
        end_datetime = start_datetime + timedelta(
            days=duration_units
        )

    if isinstance(driver_required, bool):
       pass
    elif str(driver_required).lower() in {"1", "true", "yes", "on"}:
         driver_required = True
    elif str(driver_required).lower() in {"0", "false", "no", "off"}:
         driver_required = False
    else:
         raise BookingError("Please select a valid driver option.")

    if driver_required and not equipment["driver_available"]:
        raise BookingError(
            "Driver service is not available for this equipment."
        )


    try:

        if driver_required:

            rate = (
                equipment["hourly_combined_rate"]
                if duration_type == "hourly"
                else equipment["daily_combined_rate"]
            )

        else:

            rate = (
                equipment["hourly_rate"]
                if duration_type == "hourly"
                else equipment["daily_rate"]
            )

        if rate is None:
            raise BookingError("Rental pricing is not configured.")

        rate = Decimal(str(rate))

        if not rate.is_finite() or rate <= 0:
            raise BookingError("Invalid rental pricing.")

        total_price = (
            rate * Decimal(duration_units)
        ).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

        if total_price > Decimal("99999999.99"):
            raise BookingError("Total rental price exceeds the allowed limit.")

    except (InvalidOperation, TypeError, ValueError):
        raise BookingError("Unable to calculate rental price.")

    return {
        "start_datetime": start_datetime,
        "end_datetime": end_datetime,
        "duration_type": duration_type,
        "duration_units": duration_units,
        "driver_required": driver_required,
        "total_price": total_price
    }
