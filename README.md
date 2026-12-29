# Grand Residency: Hotel Room Booking System

A hotel room booking system built with **Python (Flask)** and **MySQL 8**, with a public website for guests and a staff website for receptionists and the manager.

## Abstract

Hotels that manage rooms by hand risk double bookings, billing mistakes and poor records of payments and refunds. This project is a web-based Hotel Room Booking System that addresses these problems by enforcing booking, payment and refund rules inside the database. Guests can search for available rooms, see a price estimate, reserve a room for one or more people, download a PDF ticket, cancel an eligible booking and review a completed stay. Receptionists manage bookings, check-ins, check-outs, payments, refunds and guest profiles, while the manager also views reports, handles no-shows and manages receptionist accounts. The application uses Flask for the web layer and MySQL for data storage, with 9 tables, 5 functions, 3 triggers, 15 stored procedures and 4 views. Separate database accounts restrict what each type of user can do. Payments and refunds are recorded for demonstration only; no real money is transferred.

## Features

**Guests (no login needed)**
- Search room availability by date and see the price estimate
- Book a room with details for every traveler, up to the room's capacity
- Find a booking using only its Booking ID (for example `GR-K7M2P9XQ`)
- Download the booking ticket as a PDF
- Cancel before check-in for a full refund (recorded only)
- Rate a completed stay from 1 to 5 stars, once per booking

**Receptionist**
- Dashboard, rooms and availability
- New bookings, check-in, check-out and cancellation
- Payments and refunds
- Guest profiles (profiles with booking history cannot be deleted)

**Manager (everything above, plus)**
- Revenue, dues, top guests and never-booked rooms reports
- No-show cancellation
- Add or remove receptionist accounts

## Database highlights

- Overlapping bookings for the same room are rejected; back-to-back stays are allowed
- Transactions with row locking (`SELECT ... FOR UPDATE`) protect concurrent updates
- Three database accounts (`guest_portal`, `receptionist`, `manager`) with different permissions
- Staff login passwords are stored as hashes

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python, Flask |
| Database | MySQL 8 |
| Frontend | HTML (Jinja templates), CSS |
| PDF tickets | ReportLab |

## Project structure

```text
├── app.py            # Flask routes (public and staff)
├── db.py             # Database connections and queries
├── ticket.py         # PDF ticket generation
├── test_app.py       # Automated test script
├── requirements.txt
├── templates/        # HTML pages
├── static/           # Stylesheet
└── sql/
    ├── 01_schema.sql      # Database and tables
    ├── 02_programs.sql    # Functions, triggers, procedures, views
    ├── 03_data.sql        # Sample data
    ├── 04_users.sql       # Database accounts and permissions
    ├── 05_queries.sql     # Example report queries
    ├── 06_tests.sql       # SQL demonstration cases
    └── 07_upgrade_v4.sql  # Upgrade for an existing v3 database
```

## Getting started

### Requirements
- Python 3.12
- MySQL 8 and MySQL Workbench

### 1. Clone and install

```bash
git clone https://github.com/Ne0-debug/Hotel-Management-System.git
cd Hotel-Management-System
pip install -r requirements.txt
```

### 2. Create the database

In MySQL Workbench, connect as `root` and run these files in order:

1. `sql/01_schema.sql`
2. `sql/02_programs.sql`
3. `sql/03_data.sql`
4. `sql/04_users.sql`

> **Warning:** `01_schema.sql` drops and recreates `hotel_db`. To keep data from a v3 database, run `07_upgrade_v4.sql` once, then `02_programs.sql` and `04_users.sql`.

### 3. Run

```bash
python app.py
```

Open http://127.0.0.1:5000. Staff login is at http://127.0.0.1:5000/login.

### Demo logins

| Role | Email | Password |
|---|---|---|
| Receptionist | `reception@hotel.example` | `recep123` |
| Manager | `manager@hotel.example` | `manager123` |

See [README_SETUP.md](README_SETUP.md) for detailed Windows setup, phone access on the same Wi-Fi and troubleshooting.

## Limitations

- Built to run locally as a demonstration, not for public hosting
- The app listens on `0.0.0.0`, so other devices on your network can reach it; use a trusted Wi-Fi
- Demo passwords and the Flask secret key are written in the source; change them for any real use
- No HTTPS or payment gateway
- The 18% tax rate is an assumption for this project
