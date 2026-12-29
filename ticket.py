"""
ticket.py  -  makes the downloadable PDF booking ticket (needs the 'reportlab' package).
It only DRAWS data that the database already calculated (bill, paid, balance);
no price or tax rule lives here.
"""
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing

BRAND = colors.HexColor("#7c2d12")
ACCENT = colors.HexColor("#c2410c")
SOFT = colors.HexColor("#fff7ed")
GREY = colors.HexColor("#6b7280")
LINE = colors.HexColor("#e5e7eb")


def _money(x):
    return "Rs {:,.2f}".format(float(x))


def _date(d):
    return d.strftime("%a, %d %b %Y") if hasattr(d, "strftime") else str(d)


def _qr(c, text, x, y, size):
    widget = qr.QrCodeWidget(text)
    x0, y0, x1, y1 = widget.getBounds()
    d = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0])
    d.add(widget)
    renderPDF.draw(d, c, x, y)


def make_ticket(b, guests=()):
    """b = one row from sp_lookup_booking; guests = rows from sp_lookup_booking_guests."""
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle("Booking ticket " + b["booking_ref"])
    W, H = A4
    left, width = 20 * mm, W - 40 * mm
    top = H - 22 * mm

    # --- header band -----------------------------------------------------
    c.setFillColor(BRAND)
    c.roundRect(left, top - 26 * mm, width, 26 * mm, 4 * mm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(left + 8 * mm, top - 12 * mm, "Grand Residency")
    c.setFont("Helvetica", 11)
    c.drawString(left + 8 * mm, top - 19 * mm, "Booking ticket / e-confirmation")

    # --- booking ID + QR -------------------------------------------------
    y = top - 36 * mm
    c.setFillColor(SOFT)
    c.setStrokeColor(LINE)
    c.roundRect(left, y - 34 * mm, width, 34 * mm, 3 * mm, stroke=1, fill=1)
    c.setFillColor(GREY)
    c.setFont("Helvetica", 10)
    c.drawString(left + 8 * mm, y - 9 * mm, "BOOKING ID")
    c.setFillColor(BRAND)
    c.setFont("Helvetica-Bold", 30)
    c.drawString(left + 8 * mm, y - 21 * mm, b["booking_ref"])
    c.setFillColor(GREY)
    c.setFont("Helvetica", 9)
    c.drawString(left + 8 * mm, y - 29 * mm, "Keep this ID. Show it at the reception, or use it on our website to see or cancel your booking.")
    _qr(c, b["booking_ref"], left + width - 30 * mm, y - 31 * mm, 26 * mm)

    # --- stay details ----------------------------------------------------
    y -= 44 * mm
    rows = [
        ("Guest", b["guest"]),
        ("Room", "{} ({})".format(b["room_no"], b["type_name"])),
        ("Check-in", _date(b["check_in"])),
        ("Check-out", _date(b["check_out"])),
        ("Nights", str(b["nights"])),
        ("Status", b["status"]),
    ]
    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(BRAND)
    c.drawString(left, y, "Your stay")
    y -= 4 * mm
    for label, value in rows:
        y -= 8 * mm
        c.setStrokeColor(LINE)
        c.line(left, y - 2.5 * mm, left + width, y - 2.5 * mm)
        c.setFillColor(GREY)
        c.setFont("Helvetica", 10)
        c.drawString(left, y, label)
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(left + 45 * mm, y, str(value))

    if guests:
        y -= 14 * mm
        c.setFont("Helvetica-Bold", 12)
        c.setFillColor(BRAND)
        c.drawString(left, y, "Registered guests")
        for guest in guests:
            y -= 7 * mm
            c.setFont("Helvetica", 9)
            c.setFillColor(colors.black)
            c.drawString(left, y, "{}  |  {}  |  {}  |  {}, age {}".format(
                guest["name"], guest["email"], guest["phone"], guest["gender"], guest["age"]))

    # --- payment summary ---------------------------------------------------
    y -= 14 * mm
    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(BRAND)
    c.drawString(left, y, "Payment summary")
    pay_rows = [
        ("Rate per night", _money(b["rate_per_night"])),
        ("Total bill (incl. 18% tax)", _money(b["bill"])),
        ("Paid so far", _money(b["paid"])),
        ("Balance to pay at the hotel", _money(b["balance"])),
    ]
    for label, value in pay_rows:
        y -= 8 * mm
        c.setStrokeColor(LINE)
        c.line(left, y - 2.5 * mm, left + width, y - 2.5 * mm)
        c.setFillColor(GREY)
        c.setFont("Helvetica", 10)
        c.drawString(left, y, label)
        c.setFillColor(colors.black)
        c.setFont("Helvetica-Bold", 11)
        c.drawRightString(left + width, y, value)

    # --- cancellation policy ----------------------------------------------
    y -= 16 * mm
    c.setFillColor(colors.HexColor("#ecfdf5"))
    c.setStrokeColor(colors.HexColor("#a7f3d0"))
    c.roundRect(left, y - 17 * mm, width, 20 * mm, 3 * mm, stroke=1, fill=1)
    c.setFillColor(colors.HexColor("#065f46"))
    c.setFont("Helvetica-Bold", 11)
    c.drawString(left + 6 * mm, y - 3 * mm, "Free cancellation - 0% cancellation fee")
    c.setFont("Helvetica", 9.5)
    c.drawString(left + 6 * mm, y - 9 * mm, "Cancel before check-in and every rupee you paid is refunded to the same")
    c.drawString(left + 6 * mm, y - 14 * mm, "payment method. You can cancel online with this Booking ID.")

    # --- footer -------------------------------------------------------------
    c.setFillColor(GREY)
    c.setFont("Helvetica", 8.5)
    c.drawCentredString(W / 2, 18 * mm, "Grand Residency - demo project: no real money is charged or refunded by this website.")
    c.showPage()
    c.save()
    return buf.getvalue()
