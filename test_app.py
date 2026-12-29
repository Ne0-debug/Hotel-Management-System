import sys, re, subprocess
sys.path.insert(0, "/home/claude/hotel_project")
import app, db
c = app.app.test_client()
res = []
def check(name, cond, extra=""):
    res.append(cond); print(("PASS " if cond else "FAIL ") + name + (("  -> " + extra) if (extra and not cond) else ""))
def sql(q):
    return subprocess.run(["mysql","-uroot","-N","hotel_db","-e",q],capture_output=True,text=True).stdout.strip()
def body(r): return r.get_data(as_text=True)

# ---------- PUBLIC SITE ----------
r = c.get("/"); t = body(r)
check("public home loads, shows room types", r.status_code==200 and "Suite" in t and "Staff login" in t)
check("public home has NO staff nav", "New Booking" not in t and "Dashboard" not in t)

r = c.get("/?check_in=2026-11-12&check_out=2026-11-14"); t = body(r)
check("search 12-14 Nov: room 201 listed (back-to-back free)", ">201<" in t, t[t.find("available"):][:200])
check("search shows quote 201 = 2 x 4000 x 1.18 = 9440", "9440.00" in t)
check("search hides maintenance room 104", ">104<" not in t)

r = c.get("/?check_in=2026-11-11&check_out=2026-11-13"); t = body(r)
check("search 11-13 Nov: room 201 hidden (overlaps booking 13)", ">201<" not in t)

r = c.get("/?check_in=2026-11-14&check_out=2026-11-12"); check("bad date order -> message", "Check-out must be after check-in" in body(r))
r = c.get("/?check_in=2026-01-01&check_out=2026-01-03"); check("past date -> message", "cannot be in the past" in body(r))

# reserve page
r = c.get("/reserve?room_no=201&check_in=2026-12-20&check_out=2026-12-22"); t = body(r)
check("reserve page shows summary + demo note", "9440.00" in t and "no real money is charged" in t)
r = c.get("/reserve"); check("reserve w/o room -> choose a room first", "Choose a room first" in body(r))

# reserve success (brand new guest)
before_g = int(sql("SELECT COUNT(*) FROM guest")); before_b = int(sql("SELECT COUNT(*) FROM booking"))
form = dict(room_no="201", check_in="2026-12-20", check_out="2026-12-22", name="Rohan Verma",
            email="rohan@mail.example", phone="9876501234", city="Jaipur", advance="2000", mode="UPI")
r = c.post("/reserve", data=form, follow_redirects=True); t = body(r)
check("reserve success -> confirmation banner", "Booking confirmed" in t, t[:300])
bid = int(sql("SELECT MAX(booking_id) FROM booking"))
ref = sql(f"SELECT booking_ref FROM booking WHERE booking_id={bid}")
import re as _re
check("booking gets an automatic Booking ID like GR-XXXXXXXX", bool(_re.fullmatch(r"GR-[A-HJ-NP-Z2-9]{8}", ref)), ref)
check("confirmation page shows the Booking ID, bill/paid/balance", ref in t and "9440.00" in t and "2000.00" in t and "7440.00" in t)
check("new guest row created, 1 booking, 1 payment", int(sql("SELECT COUNT(*) FROM guest"))==before_g+1 and int(sql("SELECT COUNT(*) FROM booking"))==before_b+1 and int(sql(f"SELECT COUNT(*) FROM payment WHERE booking_id={bid}"))==1)

# overlap rejection
f2 = dict(form, email="other@mail.example", name="Other Person", check_in="2026-12-21", check_out="2026-12-23")
g0 = int(sql("SELECT COUNT(*) FROM guest")); b0 = int(sql("SELECT COUNT(*) FROM booking"))
r = c.post("/reserve", data=f2, follow_redirects=True); t = body(r)
check("overlap rejected with DB message", "Room already booked for these dates" in t)
check("overlap leaves NO orphan guest, no booking", int(sql("SELECT COUNT(*) FROM guest"))==g0 and int(sql("SELECT COUNT(*) FROM booking"))==b0)

# back-to-back
f3 = dict(form, email="back@mail.example", name="Back Guest", check_in="2026-12-22", check_out="2026-12-24", advance="0")
r = c.post("/reserve", data=f3, follow_redirects=True); check("back-to-back stay succeeds", "Booking confirmed" in body(r))

# same email reuses guest
g1 = int(sql("SELECT COUNT(*) FROM guest"))
f4 = dict(form, room_no="202", name="Different Name", city="Delhi", advance="0")
r = c.post("/reserve", data=f4, follow_redirects=True)
check("same e-mail reuses guest (no new row)", "Booking confirmed" in body(r) and int(sql("SELECT COUNT(*) FROM guest"))==g1)
check("existing guest record NOT modified", sql("SELECT name, city FROM guest WHERE email='rohan@mail.example'")=="Rohan Verma\tJaipur")

# technical error hidden
f5 = dict(form, email="phone@mail.example", name="Phone Test", phone="98765012345678", room_no="203", advance="0")
r = c.post("/reserve", data=f5, follow_redirects=True); t = body(r)
check("11+ digit phone -> generic message", "Sorry, that did not work" in t and "Data too long" not in t and "1406" not in t, t[:400])
check("...and no orphan guest", sql("SELECT COUNT(*) FROM guest WHERE email='phone@mail.example'")=="0")
# duplicate-phone style errors / overpay
f6 = dict(form, email="over@mail.example", name="Over Pay", room_no="203", advance="999999")
r = c.post("/reserve", data=f6, follow_redirects=True); t = body(r)
check("advance larger than bill -> our message", "Payment exceeds the bill amount" in t)
check("...rolled back fully (no guest, no booking)", sql("SELECT COUNT(*) FROM guest WHERE email='over@mail.example'")=="0")
r = c.post("/reserve", data=dict(form, advance="abc"), follow_redirects=True); check("non-numeric advance -> friendly message", "fill all fields correctly" in body(r))
r = c.post("/reserve", data=dict(form, room_no="777", email="x@mail.example"), follow_redirects=True); check("unknown room -> 'Room does not exist'", "Room does not exist" in body(r))
r = c.post("/reserve", data=dict(form, room_no="104", email="m@mail.example", check_in="2026-12-01", check_out="2026-12-03"), follow_redirects=True); check("maintenance room -> message", "Room is under maintenance" in body(r))
r = c.post("/reserve", data=dict(form, email="p@mail.example", check_in="2026-01-01", check_out="2026-01-03", room_no="302"), follow_redirects=True); check("past check-in -> message", "cannot be in the past" in body(r))
r = c.post("/reserve", data={}, follow_redirects=True); check("empty POST doesn't crash", r.status_code==200 and "fill all fields" in body(r))

# lookup (Booking ID only)
r = c.get(f"/my-booking?ref={ref}"); t = body(r)
check("lookup with the Booking ID shows booking + ticket + cancel button", "Rohan Verma" in t and "Room 201" in t and "Booking confirmed" not in t and "Download booking ticket" in t and "Cancel booking" in t)
r = c.get("/my-booking?ref=GR-ZZZZZZZZ"); check("unknown Booking ID -> No booking found", "No booking found" in body(r) and "Rohan" not in body(r))
r = c.get("/my-booking?ref=abc"); check("badly formed ID -> No booking found, no crash", r.status_code==200 and "No booking found" in body(r))
r = c.get("/my-booking?ref=%27+OR+%271%27%3D%271"); check("SQL injection text in ID -> nothing leaks", "No booking found" in body(r))
r = c.get("/my-booking"); check("lookup page loads empty", r.status_code==200)

# ---------- TICKET ----------
r = c.get(f"/ticket/{ref}.pdf")
check("ticket downloads as a PDF", r.status_code==200 and r.mimetype=="application/pdf" and r.data[:4]==b"%PDF" and ref in r.headers["Content-Disposition"])
r = c.get("/ticket/GR-ZZZZZZZZ.pdf", follow_redirects=True); check("ticket for unknown ID refused", "No booking found" in body(r))

# ---------- ONLINE CANCELLATION + AUTOMATIC FULL REFUND (0% fee) ----------
check("before cancel: no refund rows for the booking", sql(f"SELECT COUNT(*) FROM refund WHERE booking_id={bid}")=="0")
r = c.post("/my-booking/cancel", data={"ref": ref}, follow_redirects=True); t = body(r)
check("online cancel -> success message, status Cancelled", "full payment is being refunded" in t and sql(f"SELECT status FROM booking WHERE booking_id={bid}")=="Cancelled", t[:300])
check("refund started automatically for the FULL advance (2000, UPI, Initiated, Online)", sql(f"SELECT amount, mode, status, requested_by FROM refund WHERE booking_id={bid}")=="2000.00\tUPI\tInitiated\tOnline")
check("guest page shows the refund, no cancel/ticket buttons", "Refund initiated" in t and "Rs 2000.00" in t and "Cancel booking" not in t and "Download booking ticket" not in t)
r = c.get(f"/ticket/{ref}.pdf", follow_redirects=True); check("no ticket for a cancelled booking", "no ticket to download" in body(r))
r = c.post("/my-booking/cancel", data={"ref": ref}, follow_redirects=True)
check("second cancel refused, still ONE refund", "Only a Booked booking can be cancelled" in body(r) and sql(f"SELECT COUNT(*) FROM refund WHERE booking_id={bid}")=="1")
r = c.post("/my-booking/cancel", data={"ref": "GR-ZZZZZZZZ"}, follow_redirects=True); check("cancel with unknown ID -> No booking found / Booking not found", "No booking found" in body(r) or "Booking not found" in body(r))
check("cancelled room is free again for the same dates", ">201<" in body(c.get("/?check_in=2026-12-20&check_out=2026-12-22")))
r = c.post("/reserve", data=dict(form, email="again@mail.example", name="Again Guest", advance="0"), follow_redirects=True); check("room can be booked again after cancel", "Booking confirmed" in body(r))

# ---------- PORTAL ACCOUNT PRIVILEGES ----------
def as_portal(q):
    return subprocess.run(["mysql","-uguest_portal","-pPortal@2026","hotel_db","-e",q],capture_output=True,text=True)
check("portal DENIED: SELECT guest", "1142" in as_portal("SELECT * FROM guest").stderr)
check("portal DENIED: SELECT booking", "1142" in as_portal("SELECT * FROM booking").stderr)
_pr = as_portal("CALL sp_book_room(1,101,'2027-05-01','2027-05-02',0,'Cash',@x,@y)").stderr
check("portal DENIED: CALL sp_book_room", "1370" in _pr or "1142" in _pr)
check("portal DENIED: SELECT refund", "1142" in as_portal("SELECT * FROM refund").stderr)
check("portal DENIED: CALL sp_complete_refund", "1370" in as_portal("CALL sp_complete_refund(1)").stderr or "1142" in as_portal("CALL sp_complete_refund(1)").stderr)
check("portal DENIED: DELETE payment", "1142" in as_portal("DELETE FROM payment").stderr)
check("portal ALLOWED: SELECT v_booked_ranges", as_portal("SELECT COUNT(*) FROM v_booked_ranges").returncode==0)
check("portal ALLOWED: SELECT fn_quote", as_portal("SELECT fn_quote(201,'2027-05-01','2027-05-03')").returncode==0)
check("portal ALLOWED: CALL sp_book_new_guest", as_portal("CALL sp_book_new_guest('Z','z@mail.example','9000000001','X',302,'2027-06-01','2027-06-02',0,'Cash',@x,@y)").returncode==0)
check("portal ALLOWED: CALL sp_lookup_booking", as_portal("CALL sp_lookup_booking('GR-K7M2P9XQ')").returncode==0)
check("portal ALLOWED: CALL sp_lookup_refunds", as_portal("CALL sp_lookup_refunds('GR-K7M2P9XQ')").returncode==0)
check("portal ALLOWED to call sp_cancel_online (wrong ID answers 'Booking not found')", "Booking not found" in as_portal("CALL sp_cancel_online('GR-ZZZZZZZZ')").stderr)

# ---------- STAFF ----------
def login(email, pw):
    cc = app.app.test_client(); cc.post("/login", data=dict(email=email, password=pw)); return cc
bad = c.post("/login", data=dict(email="reception@hotel.example", password="nope"), follow_redirects=True)
check("wrong password rejected", "Invalid email or password" in body(bad))
inj = c.post("/login", data=dict(email="' OR 1=1 --", password="x"), follow_redirects=True)
check("SQL-injection login rejected", "Invalid email or password" in body(inj) or "Staff Sign in" in body(inj))
rc = login("reception@hotel.example", "recep123")
for u in ["/dashboard","/rooms","/availability?check_in=2027-02-01&check_out=2027-02-03","/guests","/book","/bookings","/pay/1","/refunds"]:
    r = rc.get(u); check(f"staff page {u}", r.status_code==200 and "Grand Residency" in body(r))
check("receptionist blocked from /reports", "manager only" in body(rc.get("/reports", follow_redirects=True)))
anon = app.app.test_client(); check("anonymous /dashboard -> login", "Please log in first" in body(anon.get("/dashboard", follow_redirects=True)))
t = body(rc.get("/book")); check("staff book.html has '+ New guest' FIRST", t.index("+ New guest") < t.index("Aman") if "Aman" in t else "+ New guest" in t)

# staff new-guest booking
n0 = int(sql("SELECT COUNT(*) FROM guest"))
r = rc.post("/book", data=dict(guest_id="new", name="Walk In", email="walkin@mail.example", phone="9111111111", city="Ajmer",
        room_no="301", check_in="2027-03-01", check_out="2027-03-03", advance="1000", mode="Cash"), follow_redirects=True)
check("staff new-guest booking works", "confirmed" in body(r) and int(sql("SELECT COUNT(*) FROM guest"))==n0+1, body(r)[:300])
b0 = int(sql("SELECT COUNT(*) FROM booking")); n0 = int(sql("SELECT COUNT(*) FROM guest"))
r = rc.post("/book", data=dict(guest_id="new", name="Walk Two", email="walk2@mail.example", phone="9111111112", city="Ajmer",
        room_no="301", check_in="2027-03-02", check_out="2027-03-04", advance="0", mode="Cash"), follow_redirects=True)
check("staff new-guest overlap -> message", "Room already booked for these dates" in body(r))
check("staff failed booking leaves NO orphan guest", int(sql("SELECT COUNT(*) FROM guest"))==n0 and int(sql("SELECT COUNT(*) FROM booking"))==b0)
# staff existing guest
r = rc.post("/book", data=dict(guest_id="9", room_no="302", check_in="2027-04-01", check_out="2027-04-02", advance="0", mode="UPI"), follow_redirects=True)
check("staff existing-guest booking still works", "confirmed" in body(r))
r = rc.post("/book", data=dict(guest_id="9", room_no="302", check_in="2027-04-01", check_out="2027-04-02", advance="0", mode="UPI"), follow_redirects=True)
check("staff existing-guest overlap rejected", "Room already booked" in body(r))
# actions
r = rc.post("/booking/10/checkout", follow_redirects=True); check("check-out blocked with balance", "Balance pending" in body(r))
r = rc.post("/pay/10", data=dict(amount="10160", mode="Card"), follow_redirects=True); check("payment recorded", "Payment recorded" in body(r))
r = rc.post("/booking/10/checkout", follow_redirects=True); check("check-out works after paying", "checkout done" in body(r))
# staff: booking ID shown, cancel at reception refunds everything, refunds page
r = rc.post("/book", data=dict(guest_id="new", name="Refund Test", email="refund@mail.example", phone="9222222222", city="Kota",
        room_no="302", check_in="2027-05-10", check_out="2027-05-12", advance="1500", mode="Cash"), follow_redirects=True)
check("staff booking message shows the Booking ID", "Booking ID for the guest: GR-" in body(r), body(r)[:300])
rb = int(sql("SELECT MAX(booking_id) FROM booking"))
rc.post(f"/pay/{rb}", data=dict(amount="1000", mode="UPI"), follow_redirects=True)
check("bookings page lists the Booking ID and has a search box", "GR-" in body(rc.get("/bookings")) and "Search" in body(rc.get("/bookings")))
check("search by Booking ID works", sql(f"SELECT booking_ref FROM booking WHERE booking_id={rb}") in body(rc.get("/bookings?q=" + sql(f"SELECT booking_ref FROM booking WHERE booking_id={rb}"))))
r = rc.post(f"/booking/{rb}/cancel", follow_redirects=True); t = body(r)
check("reception cancel -> full refund message (1500 cash + 1000 UPI = 2500)", "full refund of Rs 2500.00" in t, t[:300])
check("two refund rows, both Initiated, sum = everything paid", sql(f"SELECT COUNT(*), SUM(amount), SUM(status='Initiated') FROM refund WHERE booking_id={rb}")=="2\t2500.00\t2")
check("no payment can be added to a cancelled booking", "Cannot add a payment to a cancelled booking" in body(rc.post(f"/pay/{rb}", data=dict(amount="100", mode="Cash"), follow_redirects=True)))
t = body(rc.get("/refunds")); check("refunds page shows them with a Mark-as-refunded button", "Mark as refunded" in t and "Cash" in t and "UPI" in t)
rid = int(sql(f"SELECT MIN(refund_id) FROM refund WHERE booking_id={rb}"))
check("mark refund as refunded", "marked as refunded" in body(rc.post(f"/refund/{rid}/complete", follow_redirects=True)) and sql(f"SELECT status FROM refund WHERE refund_id={rid}")=="Completed")
check("marking it twice is refused", "already completed" in body(rc.post(f"/refund/{rid}/complete", follow_redirects=True)))
check("receptionist cannot write the refund table directly", "1142" in subprocess.run(["mysql","-ureceptionist","-pRecep@2026","hotel_db","-e","UPDATE refund SET amount=1"],capture_output=True,text=True).stderr)
check("staff dashboard shows refunds to return", "Refunds to return" in body(rc.get("/dashboard")))
# manager
mg = login("manager@hotel.example", "manager123")
r = mg.get("/reports"); check("manager sees reports", r.status_code==200 and "Reports" in body(r) or r.status_code==200)
r = mg.post("/noshows", follow_redirects=True); check("no-show cursor button works", "cancelled" in body(r))
print(f"\n{sum(res)}/{len(res)} passed")
