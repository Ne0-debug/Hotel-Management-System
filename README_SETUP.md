# Hotel Room Booking System - Setup Guide (Windows, MySQL 8, Python)

## Folder contents
- sql/        -> database, rules, sample data, users, queries, tests and v4 upgrade script
- app.py, db.py, ticket.py, templates/, static/  -> the web application (public website + staff website).
  ticket.py draws the PDF booking ticket.

## One-time installs (skip if already done)
1. MySQL 8 + MySQL Workbench: https://dev.mysql.com/downloads/installer/  (choose "Full" or "Server + Workbench"; remember the ROOT password you set)
2. Python 3.12: https://www.python.org/downloads/  (TICK "Add python.exe to PATH")
3. Open Command Prompt inside this folder and run:   pip install -r requirements.txt
   (v3 added one new package, `reportlab`, for the PDF ticket. Run this command again after updating.)

## Create the database (fresh installation)
1. Open MySQL Workbench -> connect as root.
2. File > Open SQL Script > sql/01_schema.sql  -> click the lightning bolt. Then the same for
   02_programs.sql, 03_data.sql, 04_users.sql  (IN THIS ORDER, all four).
   NOTE: running 01 wipes the old data and loads the sample data again.
   For an existing v3 database, use the data-preserving v4 steps below instead.

## Run the application
    python app.py

Two websites live in the same program:

| Who | Address | Login |
|---|---|---|
| Public guests (book a room) | http://127.0.0.1:5000/ | none needed |
| Find / cancel / download ticket | http://127.0.0.1:5000/my-booking | the Booking ID only (like GR-K7M2P9XQ) |
| Hotel staff | http://127.0.0.1:5000/login | reception@hotel.example / recep123 |
| Manager (also sees Reports) | http://127.0.0.1:5000/login | manager@hotel.example / manager123 |

The public site has a small "Staff login" link at the top right.

## Open the website on a phone (same Wi-Fi only)
1. Find your PC's IP address: open Command Prompt, type  ipconfig  and read "IPv4 Address" (for example 192.168.1.8).
2. On the phone (same Wi-Fi) open  http://192.168.1.8:5000  (use your own number).
3. If it does not open, Windows Firewall may be blocking it. When Windows asks "Allow Python to communicate on networks?",
   tick **Private networks** and click Allow.
4. Use only a Wi-Fi you trust: anyone on that Wi-Fi could also see the staff login page.

## New in v3: Booking ID, free cancellation with full refund, PDF ticket
- **Booking ID.** Every booking gets a random ID like `GR-K7M2P9XQ` (made by the database, trigger `trg_booking_ref`).
  The guest uses only this ID to find the booking. The old number + e-mail lookup is gone.
  Sample bookings have fixed IDs so you can demo: Booking 13 = `GR-T9MX5PDF`, Booking 16 = `GR-X5FT9MGH`, Booking 14 = `GR-Y8EQ4NJB`.
- **Ticket.** On the booking page the guest clicks **Download booking ticket (PDF)**. Staff see a **Ticket** button on the Bookings page.
- **Guest cancels online.** On the booking page: **Cancel booking (free, full refund)**. Allowed only while the status is *Booked*
  and the check-in day has not passed. The database cancels the booking and creates a refund for EVERY payment (0% fee).
- **Reception cancels.** Bookings page -> **Cancel & refund**. The same refund is created automatically.
- **Giving the money back (reception).** Open **Refunds** in the top menu. Each line says how to return the money:
  Cash -> hand over the cash; UPI / Card -> send it back to the same UPI id / card. Then click **Mark as refunded**.
  (This is a demo: no real money moves. A real hotel would connect a payment gateway that does the refund call.)
- No-shows (guest never came, cancelled by the manager's cursor button) are NOT refunded: that is not a cancellation by the guest.

## New in v4: all guest details, staff accounts, guest removal and reviews
- **Guest details for every traveler.** During a booking, choose how many people are staying (up to the room capacity) and enter each person's name, e-mail, 10-digit phone, gender and age. The Booking ID page and PDF ticket show the guest list. Staff can open **Bookings -> Guests** to see it.
- **Existing guest profiles.** On the staff **Guests** page, fill or change the Age and Gender cells and press **Save**. This works for guests who already have bookings and keeps their booking history.
- **Receptionist accounts.** Sign in as the manager and open **Receptionists** in the staff menu. Add a receptionist with a password or remove an account. Only the manager can open this page.
- **Delete guest records.** Receptionists and managers can use **Guests -> Delete** for an unused guest record. A guest record with booking history is protected so its past bookings and payment records remain intact.
- **Guest reviews.** Guests open **Leave a review**, enter their Booking ID, choose 1 to 5 stars and write a comment. The stay must be completed, and each booking can be reviewed once.

## Update an existing v3 database without losing its data
Do **not** run `01_schema.sql` on a database you want to keep: it drops and recreates the database.
1. Open `sql/07_upgrade_v4.sql` in MySQL Workbench and run it once. It adds the new columns and tables without deleting bookings or payments.
2. Run `sql/02_programs.sql`, then `sql/04_users.sql` to install the new database procedures and permissions.
3. Restart the Flask app.

For a fresh installation, use the original full setup order: `01_schema.sql`, `02_programs.sql`, `03_data.sql`, `04_users.sql`.

## What this is NOT (be honest in the viva)
This runs on your own computer. Putting it on the real internet needs a hosting server, HTTPS (secure connection)
and a real payment gateway. That is outside this project. The "advance payment" on the public site is a **demo**:
it is only written into the payment table, no real money moves.

## Database accounts (created by 04_users.sql)
| Account | Password | Used by | Can do |
|---|---|---|---|
| receptionist | Recep@2026 | staff website | read all, make bookings/payments, can remove unused guest records, cannot delete payments or bookings |
| manager | Manager@2026 | manager login | everything inside hotel_db |
| guest_portal | Portal@2026 | public website | see room prices and booked dates only; run booking, guest-list, review, lookup and refund procedures |

## If something fails
- "Access denied for user receptionist" or "guest_portal": 04_users.sql was not run.
- "Unknown database hotel_db": 01_schema.sql was not run.
- Public home page shows an error about fn_quote / v_booked_ranges: you did not re-run 02_programs.sql after the update.
- Error about `booking_ref` or `refund`: you did not re-run all 4 SQL files after updating to v3.
- For v4, use `07_upgrade_v4.sql`, then `02_programs.sql` and `04_users.sql` if you need to keep existing records. Running `01_schema.sql` deletes the current database.
- `ModuleNotFoundError: reportlab`: run `pip install -r requirements.txt` again.
- To start over, just run the 4 SQL files again in order.
