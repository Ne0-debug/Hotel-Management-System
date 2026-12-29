"""
app.py  -  Hotel Room Booking System (Flask web application)
Run with:   python app.py      then open  http://127.0.0.1:5000
"""
from functools import wraps
import json
import re
from datetime import date
from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, Response)
from werkzeug.security import check_password_hash, generate_password_hash
import db
import ticket

app = Flask(__name__)
app.secret_key = "change-this-secret-for-real-use"

REF_PATTERN = re.compile(r"^GR-[A-Z0-9]{8}$")     # a Booking ID looks like GR-K7M2P9XQ
GENDERS = ("Female", "Male", "Non-binary", "Prefer not to say")


def clean_ref(text):
    """Return the Booking ID in capital letters, or None if it does not look like one."""
    ref = (text or "").strip().upper()
    return ref if REF_PATTERN.match(ref) else None


# ---------- login helpers ----------------------------------------------
def login_required(view):
    @wraps(view)
    def wrapper(*a, **kw):
        if "user" not in session:
            flash("Please log in first.", "danger")
            return redirect(url_for("login"))
        return view(*a, **kw)
    return wrapper


def manager_only(view):
    @wraps(view)
    def wrapper(*a, **kw):
        if session.get("role") != "Manager":
            flash("This page is for the manager only.", "danger")
            return redirect(url_for("dashboard"))
        return view(*a, **kw)
    return wrapper


def cfg():
    return db.cfg_for(session.get("role"))


def get_booking_guests(form, count):
    """Read and validate the guest snapshots entered for one room booking."""
    if count < 1 or count > 10:
        return None, "Choose a valid number of guests."
    guests = []
    for n in range(1, count + 1):
        def field(key, legacy=None):
            return (form.get(f"guest_{n}_{key}") or (form.get(legacy) if n == 1 and legacy else "")).strip()
        guest = {
            "name": field("name", "name"), "email": field("email", "email"),
            "phone": field("phone", "phone"), "gender": field("gender"),
            "age": field("age"),
        }
        if n == 1:
            guest["city"] = field("city", "city")
        if (not guest["name"] or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", guest["email"])
                or not re.fullmatch(r"\d{10}", guest["phone"])
                or guest["gender"] not in GENDERS):
            return None, "Enter a name, valid e-mail, 10-digit phone and gender for every guest."
        try:
            guest["age"] = int(guest["age"])
        except (ValueError, TypeError):
            return None, "Enter a valid age for every guest."
        if not 0 <= guest["age"] <= 120:
            return None, "Guest age must be between 0 and 120."
        if n == 1 and not guest["city"]:
            return None, "Enter the booking contact's city."
        guests.append(guest)
    return guests, None


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user" in session:                      # already signed in -> go straight to the dashboard
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        rows = db.fetch_all("SELECT name, role, password_hash FROM staff WHERE email = %s",
                            (request.form["email"].strip(),))
        if rows and check_password_hash(rows[0]["password_hash"], request.form["password"]):
            session["user"], session["role"] = rows[0]["name"], rows[0]["role"]
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# =====================================================================
# PUBLIC WEBSITE  (no login) - any visitor can search and book a room.
# It uses the limited 'guest_portal' database account.
# =====================================================================
@app.route("/")
def home():
    ci, co = request.args.get("check_in"), request.args.get("check_out")
    types = db.fetch_all(
        "SELECT t.type_name, t.rate_per_night, t.capacity, COUNT(r.room_no) AS rooms "
        "FROM room_type t LEFT JOIN room r ON t.type_id = r.type_id "
        "GROUP BY t.type_id, t.type_name, t.rate_per_night, t.capacity ORDER BY t.rate_per_night",
        cfg=db.PORTAL)
    rows = None
    if ci and co:
        if co <= ci:
            flash("Check-out must be after check-in.", "danger")
        elif ci < date.today().isoformat():
            flash("Check-in cannot be in the past.", "danger")
        else:
            rows = db.fetch_all(
                "SELECT r.room_no, t.type_name, t.rate_per_night, t.capacity, "
                "       fn_quote(r.room_no, %s, %s) AS total "
                "FROM room r JOIN room_type t ON r.type_id = t.type_id "
                "WHERE r.status = 'Available' AND NOT EXISTS ("
                "  SELECT 1 FROM v_booked_ranges b WHERE b.room_no = r.room_no "
                "  AND %s < b.check_out AND %s > b.check_in) ORDER BY r.room_no",
                (ci, co, ci, co), cfg=db.PORTAL)
    return render_template("public_home.html", types=types, rows=rows, ci=ci, co=co,
                           today=date.today().isoformat())


@app.route("/reserve", methods=["GET", "POST"])
def reserve():
    f = request.values
    room, ci, co = f.get("room_no", ""), f.get("check_in", ""), f.get("check_out", "")
    if request.method == "POST":
        try:
            count = int(f.get("guest_count", "1"))
            guests, err = get_booking_guests(f, count)
            if err:
                raise ValueError(err)
            info = db.fetch_all("SELECT t.capacity FROM room r JOIN room_type t ON r.type_id=t.type_id WHERE r.room_no=%s",
                                (int(room),), cfg=db.PORTAL)
            if not info or count > info[0]["capacity"]:
                raise ValueError("Choose a guest count that fits the room capacity.")
            lead = guests[0]
            args = (lead["name"], lead["email"], lead["phone"], lead["city"],
                    int(room), ci, co, float(f.get("advance") or 0), f["mode"], 0, "")
        except (ValueError, KeyError):
            flash(str(err) if 'err' in locals() and err else "Please fill all fields correctly.", "danger")
            return redirect(url_for("reserve", room_no=room, check_in=ci, check_out=co))
        ok, msg, res = db.call_procedure("sp_book_new_guest", args, cfg=db.PORTAL)
        if ok:
            saved, save_msg, _ = db.call_procedure("sp_save_booking_guests", (res[10], json.dumps(guests)), cfg=db.PORTAL)
            if not saved:
                flash("The booking was created, but guest details could not be saved: " + save_msg, "danger")
                return redirect(url_for("my_booking", ref=res[10]))
            return redirect(url_for("my_booking", ref=res[10], new=1))
        flash(msg, "danger")
    info = None
    if room and ci and co:
        r = db.fetch_all(
            "SELECT r.room_no, t.type_name, t.rate_per_night, t.capacity, "
            "fn_quote(r.room_no, %s, %s) AS total FROM room r "
            "JOIN room_type t ON r.type_id = t.type_id WHERE r.room_no = %s",
            (ci, co, room), cfg=db.PORTAL)
        info = r[0] if r else None
    return render_template("reserve.html", info=info, room=room, ci=ci, co=co,
                           genders=GENDERS, max_guests=info["capacity"] if info else 1)


@app.route("/review", methods=["GET", "POST"])
def review():
    ref = clean_ref(request.values.get("ref"))
    if request.method == "POST":
        if not ref:
            flash("Enter a valid Booking ID.", "danger")
            return redirect(url_for("review"))
        try:
            rating = int(request.form.get("rating", ""))
        except ValueError:
            rating = 0
        ok, msg, _ = db.call_procedure("sp_submit_review",
                                       (ref or "", rating, request.form.get("comment", "").strip()),
                                       cfg=db.PORTAL)
        flash("Thank you for reviewing your stay." if ok else msg, "success" if ok else "danger")
        return redirect(url_for("review", ref=ref or request.form.get("ref", "")))
    return render_template("review.html", ref=ref or request.args.get("ref", ""))


@app.route("/my-booking")
def my_booking():
    """The guest finds his booking with the Booking ID only (e.g. GR-K7M2P9XQ)."""
    raw = request.args.get("ref", "").strip()
    ref = clean_ref(raw)
    b, refunds, guests = None, [], []
    if raw:
        rows = db.call_procedure_rows("sp_lookup_booking", (ref,), cfg=db.PORTAL) if ref else []
        b = rows[0] if rows else None
        if b:
            refunds = db.call_procedure_rows("sp_lookup_refunds", (ref,), cfg=db.PORTAL)
            guests = db.call_procedure_rows("sp_lookup_booking_guests", (ref,), cfg=db.PORTAL)
        else:
            flash("No booking found for that Booking ID.", "danger")
    return render_template("my_booking.html", b=b, refunds=refunds, guests=guests, ref=raw,
                           is_new=request.args.get("new"))


@app.route("/my-booking/cancel", methods=["POST"])
def cancel_my_booking():
    """The guest cancels online. The database cancels the booking AND starts the full refund."""
    ref = clean_ref(request.form.get("ref"))
    if not ref:
        flash("No booking found for that Booking ID.", "danger")
        return redirect(url_for("my_booking"))
    ok, msg, _ = db.call_procedure("sp_cancel_online", (ref,), cfg=db.PORTAL)
    if ok:
        flash("Your booking is cancelled. There is no cancellation fee: your full payment "
              "is being refunded to the way you paid.", "success")
    else:
        flash(msg, "danger")
    return redirect(url_for("my_booking", ref=ref))


@app.route("/ticket/<ref>.pdf")
def download_ticket(ref):
    """Downloadable PDF ticket for one booking."""
    ref = clean_ref(ref)
    rows = db.call_procedure_rows("sp_lookup_booking", (ref,), cfg=db.PORTAL) if ref else []
    if not rows:
        flash("No booking found for that Booking ID.", "danger")
        return redirect(url_for("my_booking"))
    b = rows[0]
    if b["status"] == "Cancelled":
        flash("This booking is cancelled, so there is no ticket to download.", "danger")
        return redirect(url_for("my_booking", ref=ref))
    guests = db.call_procedure_rows("sp_lookup_booking_guests", (ref,), cfg=db.PORTAL)
    pdf = ticket.make_ticket(b, guests)
    return Response(pdf, mimetype="application/pdf", headers={
        "Content-Disposition": 'attachment; filename="Grand-Residency-%s.pdf"' % ref})


# ---------- dashboard ---------------------------------------------------
@app.route("/dashboard")
@login_required
def dashboard():
    c = cfg()
    stats = db.fetch_all(
        "SELECT (SELECT COUNT(*) FROM room) AS rooms,"
        " (SELECT COUNT(*) FROM v_room_availability WHERE today_state='Free') AS free_rooms,"
        " (SELECT COUNT(*) FROM guest) AS guests,"
        " (SELECT COUNT(*) FROM v_booking_bill WHERE status IN ('Booked','Checked-in') AND balance > 0) AS dues,"
        " (SELECT COUNT(*) FROM refund WHERE status = 'Initiated') AS refunds_due",
        cfg=c)[0]
    stays = db.fetch_all("SELECT * FROM v_current_stays ORDER BY check_out", cfg=c)
    arrivals = db.fetch_all(
        "SELECT booking_id, guest, room_no, check_in FROM v_booking_bill "
        "WHERE status = 'Booked' AND check_in BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL 7 DAY "
        "ORDER BY check_in", cfg=c)
    return render_template("dashboard.html", stats=stats, stays=stays, arrivals=arrivals)


# ---------- rooms and availability --------------------------------------
@app.route("/rooms")
@login_required
def rooms():
    rows = db.fetch_all("SELECT * FROM v_room_availability ORDER BY room_no", cfg=cfg())
    return render_template("rooms.html", rooms=rows)


@app.route("/availability")
@login_required
def availability():
    ci, co = request.args.get("check_in"), request.args.get("check_out")
    rows = None
    if ci and co:
        if co <= ci:
            flash("Check-out must be after check-in.", "danger")
        else:
            # a room is free if it has no active booking that overlaps the dates
            rows = db.fetch_all(
                "SELECT r.room_no, r.floor, t.type_name, t.rate_per_night, t.capacity "
                "FROM room r JOIN room_type t ON r.type_id = t.type_id "
                "WHERE r.status = 'Available' AND NOT EXISTS ("
                "  SELECT 1 FROM booking b WHERE b.room_no = r.room_no "
                "  AND b.status <> 'Cancelled' AND %s < b.check_out AND %s > b.check_in) "
                "ORDER BY r.room_no", (ci, co), cfg=cfg())
    return render_template("availability.html", rows=rows, ci=ci, co=co)


# ---------- guests ------------------------------------------------------
@app.route("/guests", methods=["GET", "POST"])
@login_required
def guests():
    if request.method == "POST":
        try:
            age = int(request.form.get("age", ""))
        except ValueError:
            flash("Enter a valid age between 0 and 120.", "danger")
            return redirect(url_for("guests"))
        gender = request.form.get("gender", "")
        if not 0 <= age <= 120 or gender not in GENDERS:
            flash("Choose a gender and enter an age between 0 and 120.", "danger")
            return redirect(url_for("guests"))
        ok, msg = db.execute(
            "INSERT INTO guest (name, email, phone, city, gender, age) VALUES (%s,%s,%s,%s,%s,%s)",
            (request.form["name"].strip(), request.form["email"].strip(),
             request.form["phone"].strip(), request.form["city"].strip(), gender, age), cfg=cfg())
        flash("Guest added." if ok else msg, "success" if ok else "danger")
        return redirect(url_for("guests"))
    rows = db.fetch_all("SELECT * FROM guest ORDER BY name", cfg=cfg())
    return render_template("guests.html", guests=rows, genders=GENDERS)


@app.route("/guest/<int:guest_id>/details", methods=["POST"])
@login_required
def update_guest_details(guest_id):
    try:
        age = int(request.form.get("age", ""))
    except ValueError:
        flash("Enter a valid age between 0 and 120.", "danger")
        return redirect(url_for("guests"))
    gender = request.form.get("gender", "")
    if not 0 <= age <= 120 or gender not in GENDERS:
        flash("Choose a gender and enter an age between 0 and 120.", "danger")
        return redirect(url_for("guests"))
    ok, msg = db.execute("UPDATE guest SET age=%s, gender=%s WHERE guest_id=%s",
                         (age, gender, guest_id), cfg=cfg())
    flash("Guest age and gender updated." if ok else (msg or "Guest not found."),
          "success" if ok else "danger")
    return redirect(url_for("guests"))


@app.route("/guest/<int:guest_id>/delete", methods=["POST"])
@login_required
def delete_guest(guest_id):
    ok, msg = db.execute("DELETE FROM guest WHERE guest_id = %s", (guest_id,), cfg=cfg())
    if ok:
        flash("Guest record deleted.", "success")
    elif "foreign key" in (msg or "").lower() or "1451" in (msg or ""):
        flash("This guest has booking history and cannot be deleted. Keep the linked booking records intact.", "danger")
    else:
        flash(msg or "Guest record could not be deleted.", "danger")
    return redirect(url_for("guests"))


# ---------- booking -----------------------------------------------------
@app.route("/book", methods=["GET", "POST"])
@login_required
def book():
    if request.method == "POST":
        f = request.form
        try:
            room, advance = int(f["room_no"]), float(f.get("advance") or 0)
            count = int(f.get("guest_count", "1"))
            guests, err = get_booking_guests(f, count)
            if err:
                raise ValueError(err)
            capacity = db.fetch_all("SELECT t.capacity FROM room r JOIN room_type t ON r.type_id=t.type_id WHERE r.room_no=%s",
                                    (room,), cfg=cfg())
            if not capacity or count > capacity[0]["capacity"]:
                raise ValueError("Choose a guest count that fits the room capacity.")
            if f["guest_id"] == "new":       # receptionist typed a new guest
                ok, msg, res = db.call_procedure(
                    "sp_book_new_guest",
                    (guests[0]["name"], guests[0]["email"], guests[0]["phone"], guests[0]["city"],
                     room, f["check_in"], f["check_out"], advance, f["mode"], 0, ""), cfg=cfg())
                bid = res[9] if ok else None
                ref = res[10] if ok else None
            else:                            # existing guest chosen from the list
                ok, msg, res = db.call_procedure(
                    "sp_book_room",
                    (int(f["guest_id"]), room, f["check_in"], f["check_out"],
                     advance, f["mode"], 0, ""), cfg=cfg())
                bid = res[6] if ok else None
                ref = res[7] if ok else None
        except (ValueError, KeyError):
            flash(str(err) if 'err' in locals() and err else "Please fill all fields correctly.", "danger")
            return redirect(url_for("book"))
        if ok:
            saved, save_msg, _ = db.call_procedure("sp_save_booking_guests", (ref, json.dumps(guests)), cfg=cfg())
            if not saved:
                flash("Booking confirmed, but guest details could not be saved: " + save_msg, "danger")
                return redirect(url_for("bookings"))
            flash(f"Booking #{bid} confirmed. Booking ID for the guest: {ref}", "success")
            return redirect(url_for("bookings"))
        flash(msg, "danger")           # e.g. "Room already booked for these dates"
        return redirect(url_for("book", room_no=request.form["room_no"]))
    c = cfg()
    return render_template(
        "book.html",
        guests=db.fetch_all("SELECT guest_id, name, email, phone, city FROM guest ORDER BY name", cfg=c),
        rooms=db.fetch_all("SELECT r.room_no, t.type_name, t.rate_per_night, t.capacity FROM room r "
                           "JOIN room_type t ON r.type_id=t.type_id ORDER BY r.room_no", cfg=c),
        genders=GENDERS, max_guests=10,
        today=date.today().isoformat(),
        pre_room=request.args.get("room_no", ""),
        pre_in=request.args.get("check_in", ""), pre_out=request.args.get("check_out", ""))


@app.route("/bookings")
@login_required
def bookings():
    status = request.args.get("status", "")
    q = request.args.get("q", "").strip()
    sql, where, params = "SELECT * FROM v_booking_bill", [], []
    if status:
        where.append("status = %s")
        params.append(status)
    if q:                                   # reception searches by Booking ID or guest name
        where.append("(booking_ref LIKE %s OR guest LIKE %s)")
        params += [f"%{q}%", f"%{q}%"]
    if where:
        sql += " WHERE " + " AND ".join(where)
    rows = db.fetch_all(sql + " ORDER BY booking_id DESC", tuple(params), cfg=cfg())
    return render_template("bookings.html", rows=rows, status=status, q=q)


@app.route("/booking/<int:bid>/guests")
@login_required
def booking_guest_list(bid):
    rows = db.fetch_all("SELECT booking_ref FROM booking WHERE booking_id=%s", (bid,), cfg=cfg())
    if not rows:
        flash("Booking not found.", "danger")
        return redirect(url_for("bookings"))
    guests = db.fetch_all("SELECT guest_no,name,email,phone,gender,age FROM booking_guest "
                          "WHERE booking_id=%s ORDER BY guest_no", (bid,), cfg=cfg())
    return render_template("booking_guests.html", ref=rows[0]["booking_ref"], guests=guests)


@app.route("/booking/<int:bid>/<action>", methods=["POST"])
@login_required
def booking_action(bid, action):
    proc = {"checkin": "sp_check_in", "checkout": "sp_check_out",
            "cancel": "sp_cancel_booking"}.get(action)
    if proc:
        ok, msg, _ = db.call_procedure(proc, (bid,), cfg=cfg())
        if ok and action == "cancel":
            r = db.fetch_all("SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS n "
                             "FROM refund WHERE booking_id = %s", (bid,), cfg=cfg())[0]
            if r["n"]:
                flash(f"Booking #{bid} cancelled. No cancellation fee: full refund of Rs {r['total']} "
                      f"started. Return the money, then click 'Mark as refunded' on the Refunds page.", "success")
            else:
                flash(f"Booking #{bid} cancelled. Nothing had been paid, so there is nothing to refund.", "success")
        else:
            flash(f"Booking #{bid}: {action} done." if ok else msg, "success" if ok else "danger")
    return redirect(request.referrer or url_for("bookings"))


@app.route("/pay/<int:bid>", methods=["GET", "POST"])
@login_required
def pay(bid):
    rows = db.fetch_all("SELECT * FROM v_booking_bill WHERE booking_id = %s", (bid,), cfg=cfg())
    if not rows:
        flash("Booking not found.", "danger")
        return redirect(url_for("bookings"))
    if request.method == "POST":
        try:
            amount = float(request.form["amount"])
        except ValueError:
            flash("Enter a valid amount.", "danger")
            return redirect(url_for("pay", bid=bid))
        ok, msg, _ = db.call_procedure("sp_add_payment", (bid, amount, request.form["mode"]), cfg=cfg())
        flash("Payment recorded." if ok else msg, "success" if ok else "danger")
        return redirect(url_for("pay", bid=bid))
    pays = db.fetch_all("SELECT * FROM payment WHERE booking_id = %s ORDER BY pay_date", (bid,), cfg=cfg())
    refunds = db.fetch_all("SELECT * FROM refund WHERE booking_id = %s ORDER BY refund_id", (bid,), cfg=cfg())
    return render_template("pay.html", b=rows[0], pays=pays, refunds=refunds)


# ---------- refunds -----------------------------------------------------
@app.route("/refunds")
@login_required
def refunds():
    rows = db.fetch_all(
        "SELECT f.refund_id, f.booking_id, b.booking_ref, g.name AS guest, f.amount, f.mode, "
        "       f.requested_by, f.refund_date, f.status, f.completed_date "
        "FROM refund f JOIN booking b ON f.booking_id = b.booking_id "
        "JOIN guest g ON b.guest_id = g.guest_id "
        "ORDER BY (f.status = 'Initiated') DESC, f.refund_id DESC", cfg=cfg())
    return render_template("refunds.html", rows=rows)


@app.route("/refund/<int:rid>/complete", methods=["POST"])
@login_required
def refund_complete(rid):
    ok, msg, _ = db.call_procedure("sp_complete_refund", (rid,), cfg=cfg())
    flash(f"Refund #{rid} marked as refunded." if ok else msg, "success" if ok else "danger")
    return redirect(url_for("refunds"))


# ---------- manager reports --------------------------------------------
@app.route("/reports")
@login_required
@manager_only
def reports():
    c = db.MANAGER
    data = {
        "revenue": db.fetch_all(
            "SELECT t.type_name, COUNT(DISTINCT b.booking_id) AS bookings, "
            "       SUM(p.amount - COALESCE(f.amount, 0)) AS revenue "          # money kept = paid - refunded
            "FROM payment p LEFT JOIN refund f ON f.payment_id = p.payment_id "
            "JOIN booking b ON p.booking_id=b.booking_id "
            "JOIN room r ON b.room_no=r.room_no JOIN room_type t ON r.type_id=t.type_id "
            "GROUP BY t.type_id, t.type_name ORDER BY revenue DESC", cfg=c),
        "dues": db.fetch_all(
            "SELECT booking_id, guest, status, bill, paid, balance FROM v_booking_bill "
            "WHERE balance > 0 AND status <> 'Cancelled' ORDER BY balance DESC", cfg=c),
        "top": db.fetch_all(
            "SELECT g.name, SUM(p.amount - COALESCE(f.amount, 0)) AS total_paid FROM guest g "
            "JOIN booking b ON g.guest_id=b.guest_id JOIN payment p ON b.booking_id=p.booking_id "
            "LEFT JOIN refund f ON f.payment_id = p.payment_id "
            "GROUP BY g.guest_id, g.name ORDER BY total_paid DESC LIMIT 5", cfg=c),
        "never": db.fetch_all(
            "SELECT room_no FROM room WHERE room_no NOT IN (SELECT room_no FROM booking)", cfg=c),
    }
    return render_template("reports.html", d=data)


@app.route("/noshows", methods=["POST"])
@login_required
@manager_only
def noshows():
    ok, msg, res = db.call_procedure("sp_cancel_no_shows", (0,), cfg=db.MANAGER)
    flash(f"{res[0]} no-show booking(s) cancelled." if ok else msg, "success" if ok else "danger")
    return redirect(url_for("reports"))


@app.route("/staff", methods=["GET", "POST"])
@login_required
@manager_only
def staff():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        if not name or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(password) < 8:
            flash("Enter a name, valid e-mail, and password with at least 8 characters.", "danger")
        else:
            ok, msg = db.execute("INSERT INTO staff (name,email,role,password_hash) VALUES (%s,%s,'Receptionist',%s)",
                                 (name, email, generate_password_hash(password)), cfg=db.MANAGER)
            flash("Receptionist account added." if ok else msg, "success" if ok else "danger")
        return redirect(url_for("staff"))
    rows = db.fetch_all("SELECT staff_id,name,email FROM staff WHERE role='Receptionist' ORDER BY name", cfg=db.MANAGER)
    return render_template("staff.html", staff=rows)


@app.route("/staff/<int:staff_id>/remove", methods=["POST"])
@login_required
@manager_only
def remove_receptionist(staff_id):
    ok, msg = db.execute("DELETE FROM staff WHERE staff_id=%s AND role='Receptionist'", (staff_id,), cfg=db.MANAGER)
    flash("Receptionist account removed." if ok else (msg or "Receptionist account not found."),
          "success" if ok else "danger")
    return redirect(url_for("staff"))


if __name__ == "__main__":
    # host 0.0.0.0 lets other devices on the same Wi-Fi open the site at
    # http://<this-computer's-IP>:5000   (debug is OFF because debug mode is unsafe when shared)
    app.run(host="0.0.0.0", port=5000, debug=False)
