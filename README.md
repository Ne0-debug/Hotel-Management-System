# Grand Residency Hotel Room Booking System

This project is a hotel room booking system built with Python Flask and MySQL. It has a public website for guests and a staff website for receptionists and the manager.

## Project progress

### Original system

- Guests can search room availability, see a price estimate, reserve a room, and look up a booking with its Booking ID.
- Room date overlaps are rejected by the database. Back-to-back stays are allowed.
- Guests can cancel eligible bookings before check-in. The system records full refunds, but no real money is transferred.
- Guests can download a PDF booking ticket. Staff can manage bookings, check-ins, check-outs, payments, refunds, rooms, and guest profiles.
- Managers can see reports and run the no-show cancellation procedure.
- Database procedures and triggers enforce booking, payment, and refund rules.

### Changes made in this project update

- A booking can include multiple guests, up to the room's capacity. The booking form collects each guest's name, e-mail, phone, gender, and age.
- The guest list appears on the Booking ID page and PDF ticket. Staff can see it from **Bookings → Guests**.
- The **Guests** page lets receptionists and managers add a guest with age and gender, and fill or edit those fields for existing profiles. Saving profile details does not remove booking history.
- Receptionists and managers can delete an unused guest profile. A profile linked to a booking is protected so the booking and payment history remain intact.
- Managers can add and remove receptionist accounts from the **Receptionists** page.
- Guests can open **Leave a review**, enter a Booking ID, rate a completed stay from 1 to 5 stars, and leave a comment. Each completed booking can be reviewed once.
- The staff login page now has a **Back to guest page** button.
- A data-preserving upgrade script is provided for existing v3 databases.

### Existing guest and booking data

Age and gender are blank for profiles created before those fields were added. Open the staff **Guests** page, fill the Age and Gender cells, and click **Save**. Historical bookings do not have the full guest list that the new booking form collects; new bookings store those details per booking.

## Main files

- `app.py` — Flask routes for public and staff pages.
- `db.py` — database connections and queries.
- `ticket.py` — PDF booking ticket generation.
- `templates/` — website pages.
- `static/style.css` — website styling.
- `sql/01_schema.sql` — creates the database and tables.
- `sql/02_programs.sql` — functions, triggers, procedures, and views.
- `sql/03_data.sql` — sample hotel data and sample accounts.
- `sql/04_users.sql` — database user accounts and permissions.
- `sql/05_queries.sql` — example report queries.
- `sql/06_tests.sql` — SQL demonstration cases.
- `sql/07_upgrade_v4.sql` — one-time schema upgrade for an existing v3 database; it preserves existing records.
- `README_SETUP.md` — Windows setup and run instructions.

The current schema has 9 tables, 5 functions, 3 triggers, 15 procedures, and 4 views.

## Installation

Install Python, MySQL 8, and the Python dependencies:

```text
pip install -r requirements.txt
```

### Fresh database

Run these SQL files in MySQL Workbench as the root database user, in this order:

1. `sql/01_schema.sql`
2. `sql/02_programs.sql`
3. `sql/03_data.sql`
4. `sql/04_users.sql`

Running `01_schema.sql` drops and recreates `hotel_db`, so it deletes the current database contents.

### Upgrade an existing v3 database and keep its data

Run `sql/07_upgrade_v4.sql` once, then run `sql/02_programs.sql` and `sql/04_users.sql`. Do not run `01_schema.sql` if you need to keep existing records.

### Start the website

From this project folder, run:

```text
python app.py
```

Then open `http://127.0.0.1:5000` in a browser.

## Sample staff logins

- Receptionist: `reception@hotel.example` / `recep123`
- Manager: `manager@hotel.example` / `manager123`

The manager can manage receptionist login accounts from the **Receptionists** page after signing in.

## Database and demo notes

- The public site uses a limited `guest_portal` database account. The receptionist and manager accounts have separate database permissions.
- The sample tax rate is 18% and is an assumption for this project.
- The payment and refund pages only record demo transactions. They do not charge or transfer real money.
- The app is intended to run locally for a project demonstration. Public internet hosting and a real payment gateway are not configured.
- Existing historical bookings may not have guest-list snapshots; the new booking form captures those details going forward.

## Verification status

Python syntax was checked for `app.py`, `db.py`, and `ticket.py`. The supplied automated test suite and SQL scripts were not run against a live MySQL database for this update.
