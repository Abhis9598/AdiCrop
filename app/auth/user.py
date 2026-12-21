
from flask_login import UserMixin

from app.extensions import login_manager
from app.database.connection import get_db_connection


ADMIN_EMAIL = "abhishekgupta90058@gmail.com"


class User(UserMixin):

    def __init__(self, user_id, name, email, role):
        self.id = user_id
        self.user_id = user_id
        self.name = name
        self.email = email
        self.role = role


@login_manager.user_loader
def load_user(user_id):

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
                role,
                is_blocked
            FROM users
            WHERE user_id = %s
            """,
            (user_id,)
        )

        user_data = cursor.fetchone()

        if not user_data:
            return None

        # Reject blocked users, but allow admin.
        if (
            user_data["is_blocked"]
            and user_data["email"] != ADMIN_EMAIL
        ):
            return None

        return User(
            user_data["user_id"],
            user_data["name"],
            user_data["email"],
            user_data["role"]
        )

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()
