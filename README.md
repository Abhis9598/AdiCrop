# AdiCrop – Agricultural Equipment Rental Marketplace

## 1. Project Overview

AdiCrop is a web-based agricultural equipment rental marketplace designed to connect agricultural equipment owners with farmers who need machinery for farming activities.

The platform allows equipment owners to list their agricultural machinery and enables renters to search, view, and book equipment according to their requirements. It also provides optional driver/operator services where available.

## 2. Key Features

- User Registration and Login
- Role-Based Access for Admin, Owner, and Renter
- Agricultural Equipment Listing and Management
- Equipment Search and Filtering
- Hourly and Daily Rental Pricing
- Optional Driver/Operator Service
- Online Booking Request Management
- Booking Approval and Rejection
- Booking Status Management
- Admin Dashboard
- User and Equipment Management

## 3. Technology Stack

| Component | Technology |
|---|---|
| Backend | Python Flask |
| Frontend | HTML, CSS, JavaScript |
| UI Framework | Bootstrap 5 |
| Database | MySQL |
| Authentication | Flask-Login |
| Password Hashing | Bcrypt |
| Version Control | Git and GitHub |

## 4. Project Structure

```text
AdiCrop/
├── app/
│   ├── admin/
│   ├── auth/
│   ├── bookings/
│   ├── database/
│   ├── owner/
│   ├── renter/
│   ├── services/
│   ├── static/
│   └── templates/
├── database/
│   └── schema.sql
├── config.py
├── requirements.txt
├── run.py
├── README.md
└── .gitignore
```

## 5. System Requirements

- Python 3.x
- MySQL Server
- Git
- Web Browser
- pip package manager

## 6. Installation and Setup

### Step 1: Clone the Repository

```bash
git clone https://github.com/Abhis9598/AdiCrop.git
cd AdiCrop
```

### Step 2: Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Create a `.env` file in the project root directory.

Configure the following variables:

```env
SECRET_KEY=your_secret_key
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=adicrop_db
DB_PORT=3306
```

Replace the example values with your local configuration.

### Step 5: Database Setup

1. Start the MySQL server.
2. Create the database named `adicrop_db` if it does not already exist.
3. Import the database structure from `database/schema.sql`.
4. Verify the database connection settings in `.env`.

Example:

```sql
CREATE DATABASE adicrop_db;
```

Import the schema using MySQL:

```bash
mysql -u root -p adicrop_db < database/schema.sql
```

### Step 6: Run the Application

```bash
python run.py
```

Open the following URL in your browser:

http://127.0.0.1:5000

## 7. User Roles

### Admin
- View dashboard statistics.
- Manage registered users.
- Block and unblock users.
- Monitor equipment and bookings.

### Equipment Owner
- Add and manage agricultural equipment.
- Set hourly and daily rental prices.
- Specify driver availability.
- Approve or reject booking requests.

### Renter
- Browse available equipment.
- Search and filter equipment.
- Submit rental booking requests.
- Track and manage bookings.

## 8. Database

The application uses MySQL with the following core tables:

- `users`
- `equipment`
- `bookings`

Refer to `database/schema.sql` for the database structure.

## 9. Project Repository

GitHub: https://github.com/Abhis9598/AdiCrop

## 10. Project Purpose

AdiCrop aims to make agricultural machinery more accessible by providing a digital platform for equipment rental, helping equipment owners utilize their machinery and enabling farmers to access equipment when required.