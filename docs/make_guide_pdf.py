"""Generate the plain-English guide PDF: docs/How-The-System-Works.pdf

Run:  python docs/make_guide_pdf.py

Written for a non-technical reader. Styling follows DESIGN.md (white canvas,
Rausch #ff385c accent, generous whitespace, soft rounded shapes).
"""

from __future__ import annotations

import os
from datetime import date

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOGO = os.path.join(ROOT, "mobile", "assets", "logo.png")
OUT = os.path.join(HERE, "How-The-System-Works.pdf")

# --- palette (DESIGN.md) ---
RAUSCH = colors.HexColor("#FF385C")
INK = colors.HexColor("#222222")
BODY = colors.HexColor("#3F3F3F")
MUTED = colors.HexColor("#6A6A6A")
HAIRLINE = colors.HexColor("#DDDDDD")
SOFT = colors.HexColor("#F7F7F7")
STRONG = colors.HexColor("#F2F2F2")
GREEN = colors.HexColor("#1A7F37")
AMBER = colors.HexColor("#B35900")
RED = colors.HexColor("#C13515")

PAGE_W, PAGE_H = A4
MARGIN = 20 * mm

# --------------------------------------------------------------------------
# Styles
# --------------------------------------------------------------------------
_ss = getSampleStyleSheet()

S_TITLE = ParagraphStyle(
    "T", parent=_ss["Title"], fontName="Helvetica-Bold", fontSize=30,
    leading=36, textColor=INK, alignment=TA_CENTER, spaceAfter=6,
)
S_SUBTITLE = ParagraphStyle(
    "ST", parent=_ss["Normal"], fontName="Helvetica", fontSize=13, leading=19,
    textColor=MUTED, alignment=TA_CENTER,
)
S_H1 = ParagraphStyle(
    "H1", fontName="Helvetica-Bold", fontSize=19, leading=24, textColor=INK,
    spaceBefore=18, spaceAfter=8, keepWithNext=1,   # never orphan a heading
)
S_H2 = ParagraphStyle(
    "H2", fontName="Helvetica-Bold", fontSize=13.5, leading=18, textColor=INK,
    spaceBefore=12, spaceAfter=4, keepWithNext=1,
)
S_BODY = ParagraphStyle(
    "B", fontName="Helvetica", fontSize=11, leading=17, textColor=BODY,
    alignment=TA_LEFT, spaceAfter=8,
)
S_BULLET = ParagraphStyle(
    "BU", parent=S_BODY, leftIndent=14, bulletIndent=2, spaceAfter=5,
)
S_CAPTION = ParagraphStyle(
    "C", fontName="Helvetica-Oblique", fontSize=9.5, leading=13, textColor=MUTED,
    alignment=TA_CENTER, spaceBefore=4,
)
S_CALLOUT = ParagraphStyle(
    "CO", fontName="Helvetica", fontSize=10.5, leading=16, textColor=INK,
)
S_CELL = ParagraphStyle("CE", fontName="Helvetica", fontSize=10, leading=14, textColor=BODY)
S_CELL_B = ParagraphStyle("CEB", fontName="Helvetica-Bold", fontSize=10, leading=14, textColor=INK)
S_KICKER = ParagraphStyle(
    "K", fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=RAUSCH,
)


def P(text, style=S_BODY):
    return Paragraph(text, style)


def bullets(items):
    return [Paragraph(f"&bull;&nbsp;&nbsp;{t}", S_BULLET) for t in items]


def callout(title, text, tint=SOFT, bar=RAUSCH):
    """A soft tinted box with a coloured left bar."""
    inner = [[Paragraph(f"<b>{title}</b><br/><br/>{text}", S_CALLOUT)]]
    t = Table(inner, colWidths=[PAGE_W - 2 * MARGIN - 8])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), tint),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("LINEBEFORE", (0, 0), (0, -1), 3, bar),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return t


def steps_table(items):
    """A numbered how-to list: big Rausch number on the left, instruction right."""
    num_style = ParagraphStyle("N", fontName="Helvetica-Bold", fontSize=15,
                               leading=18, textColor=RAUSCH)
    rows = [[Paragraph(str(i), num_style), Paragraph(text, S_CELL)]
            for i, text in enumerate(items, start=1)]
    t = Table(rows, colWidths=[12 * mm, PAGE_W - 2 * MARGIN - 12 * mm])
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (0, -1), 2),
        ("RIGHTPADDING", (0, 0), (0, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, colors.HexColor("#EBEBEB")),
    ]))
    return t


def mono(text):
    """Inline 'type this exactly' styling."""
    return (f'<font face="Courier-Bold" size="10" color="#222222">{text}</font>')


def data_table(rows, col_widths, header=True):
    t = Table(rows, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("LINEBELOW", (0, 0), (-1, -2), 0.5, HAIRLINE),
        ("BOX", (0, 0), (-1, -1), 0.5, HAIRLINE),
    ]
    if header:
        style += [
            ("BACKGROUND", (0, 0), (-1, 0), SOFT),
            ("LINEBELOW", (0, 0), (-1, 0), 0.8, HAIRLINE),
        ]
    t.setStyle(TableStyle(style))
    return t


# --------------------------------------------------------------------------
# Diagram: the four steps
# --------------------------------------------------------------------------
def flow_diagram():
    w = PAGE_W - 2 * MARGIN
    h = 96
    d = Drawing(w, h)
    labels = [
        ("1. WATCH", "The camera", "sees the driver"),
        ("2. MEASURE", "The computer", "reads the face"),
        ("3. DECIDE", "Is this normal", "or a problem?"),
        ("4. ACT", "Warn, record,", "call for help"),
    ]
    n = len(labels)
    gap = 26
    bw = (w - gap * (n - 1)) / n
    bh = 74
    y = 8
    for i, (kicker, l1, l2) in enumerate(labels):
        x = i * (bw + gap)
        d.add(Rect(x, y, bw, bh, rx=10, ry=10,
                   fillColor=colors.white, strokeColor=HAIRLINE, strokeWidth=1))
        d.add(Rect(x, y + bh - 4, bw, 4, rx=2, ry=2,
                   fillColor=RAUSCH, strokeColor=None))
        d.add(String(x + bw / 2, y + bh - 22, kicker, fontName="Helvetica-Bold",
                     fontSize=9, fillColor=RAUSCH, textAnchor="middle"))
        d.add(String(x + bw / 2, y + bh - 40, l1, fontName="Helvetica",
                     fontSize=9.5, fillColor=INK, textAnchor="middle"))
        d.add(String(x + bw / 2, y + bh - 53, l2, fontName="Helvetica",
                     fontSize=9.5, fillColor=INK, textAnchor="middle"))
        if i < n - 1:
            ax = x + bw + 5
            ay = y + bh / 2
            d.add(Line(ax, ay, ax + gap - 14, ay, strokeColor=RAUSCH, strokeWidth=1.6))
            d.add(Polygon([ax + gap - 14, ay, ax + gap - 20, ay + 4,
                           ax + gap - 20, ay - 4], fillColor=RAUSCH, strokeColor=None))
    return d


def parts_diagram():
    """Simple 'what is in the box' picture: vehicle side vs office side."""
    w = PAGE_W - 2 * MARGIN
    h = 150
    d = Drawing(w, h)
    half = (w - 24) / 2

    # In the vehicle
    d.add(Rect(0, 6, half, 132, rx=10, ry=10, fillColor=SOFT,
               strokeColor=HAIRLINE, strokeWidth=1))
    d.add(String(14, 118, "IN THE VEHICLE", fontName="Helvetica-Bold",
                 fontSize=9, fillColor=RAUSCH))
    for i, txt in enumerate([
        "Camera  —  the eyes",
        "Small computer  —  the brain",
        "Speaker  —  the voice",
        "Alert box (SIM card)  —  the messenger",
    ]):
        d.add(String(14, 96 - i * 20, txt, fontName="Helvetica", fontSize=10,
                     fillColor=INK))

    # Away from the vehicle
    x0 = half + 24
    d.add(Rect(x0, 6, half, 132, rx=10, ry=10, fillColor=colors.white,
               strokeColor=HAIRLINE, strokeWidth=1))
    d.add(String(x0 + 14, 118, "AWAY FROM THE VEHICLE", fontName="Helvetica-Bold",
                 fontSize=9, fillColor=RAUSCH))
    for i, txt in enumerate([
        "Dashboard  —  the logbook",
        "Phone app  —  logbook in your pocket",
        "Phone call / SMS  —  the emergency",
        "         nudge to a manager",
    ]):
        d.add(String(x0 + 14, 96 - i * 20, txt, fontName="Helvetica", fontSize=10,
                     fillColor=INK))
    return d


# --------------------------------------------------------------------------
# Page furniture
# --------------------------------------------------------------------------
def on_page(canvas, doc):
    canvas.saveState()
    if doc.page > 1:
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, 12 * mm, "Driver Monitoring System — a plain-English guide")
        canvas.drawRightString(PAGE_W - MARGIN, 12 * mm, f"Page {doc.page}")
        canvas.setStrokeColor(HAIRLINE)
        canvas.setLineWidth(0.5)
        canvas.line(MARGIN, 15 * mm, PAGE_W - MARGIN, 15 * mm)
    canvas.restoreState()


def build():
    doc = BaseDocTemplate(
        OUT, pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN, bottomMargin=22 * mm,
        title="Driver Monitoring System — A Plain-English Guide",
        author="AstraMinds",
        subject="How the driver monitoring system works, explained for everyone",
    )
    frame = Frame(MARGIN, 22 * mm, PAGE_W - 2 * MARGIN,
                  PAGE_H - MARGIN - 22 * mm, id="body")
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=on_page)])

    story = []

    # ---------------- Cover ----------------
    story.append(Spacer(1, 30 * mm))
    if os.path.exists(LOGO):
        img = Image(LOGO, width=34 * mm, height=34 * mm)
        img.hAlign = "CENTER"
        story.append(img)
        story.append(Spacer(1, 10 * mm))
    story.append(P("Driver Monitoring System", S_TITLE))
    story.append(Spacer(1, 3 * mm))
    story.append(P("A plain-English guide to how it works", S_SUBTITLE))
    story.append(Spacer(1, 14 * mm))
    story.append(callout(
        "Who is this for?",
        "Anyone — no technical background needed. If you can describe what a "
        "camera does, you already know enough to read this. Every idea here is "
        "explained in everyday words, and the few technical terms that do appear "
        "are spelled out in the glossary at the end.",
    ))
    story.append(Spacer(1, 8 * mm))
    story.append(P(f"Version 1.0  ·  {date.today().strftime('%B %Y')}", S_CAPTION))
    story.append(PageBreak())

    # ---------------- 1. The idea ----------------
    story.append(P("1. The big idea, in one minute", S_H1))
    story.append(P(
        "Imagine a passenger whose only job is to watch the driver's face. Not the "
        "road — the <i>driver</i>. This passenger never gets bored, never looks at "
        "their phone, and never blinks. The moment the driver's eyes start closing, "
        "or their head begins to nod, or they start behaving unsteadily, the "
        "passenger speaks up: <i>\"Hey — you're falling asleep. Pull over.\"</i>"
    ))
    story.append(P(
        "That passenger is what this system is. A small camera watches the driver's "
        "face, a small computer works out whether the driver looks tired or "
        "unsteady, and if something is wrong the system reacts — instantly, and "
        "without needing anyone else to be watching."
    ))
    story.append(callout(
        "The problem it solves",
        "Tired and impaired driving causes crashes. A sleepy driver often does not "
        "realise how close they are to nodding off — the last person to notice is "
        "usually the driver themselves. This system notices for them, in the "
        "seconds that matter, and it can call for help if the driver does not "
        "respond.",
        tint=colors.HexColor("#FFF0F3"), bar=RAUSCH,
    ))

    # ---------------- 2. The parts ----------------
    story.append(P("2. What the system is made of", S_H1))
    story.append(P(
        "Think of it as a small team, where each member has one job:"
    ))
    story.append(parts_diagram())
    story.append(Spacer(1, 6))
    story.append(data_table(
        [
            [P("Part", S_CELL_B), P("Think of it as…", S_CELL_B), P("What it actually does", S_CELL_B)],
            [P("Camera", S_CELL), P("The eyes", S_CELL),
             P("Points at the driver's face and takes about 20 pictures every second.", S_CELL)],
            [P("Small computer", S_CELL), P("The brain", S_CELL),
             P("Looks at each picture and decides: does this face look alert, tired, or unsteady?", S_CELL)],
            [P("Speaker", S_CELL), P("The voice", S_CELL),
             P("Beeps, sounds an alarm, and speaks warnings out loud inside the vehicle.", S_CELL)],
            [P("Alert box", S_CELL), P("The messenger", S_CELL),
             P("A small board with a phone SIM card in it. It can buzz, place a real phone call, and send a text message.", S_CELL)],
            [P("Dashboard", S_CELL), P("The logbook", S_CELL),
             P("A web page showing every incident, with photos, sorted by day.", S_CELL)],
            [P("Phone app", S_CELL), P("Logbook in your pocket", S_CELL),
             P("The same information as the dashboard, on a phone.", S_CELL)],
        ],
        col_widths=[32 * mm, 38 * mm, PAGE_W - 2 * MARGIN - 70 * mm],
    ))

    # ---------------- 3. How it works ----------------
    story.append(P("3. How it works, step by step", S_H1))
    story.append(P(
        "Everything the system does follows the same four steps, over and over, "
        "about twenty times every second:"
    ))
    story.append(flow_diagram())
    story.append(Spacer(1, 4))

    story.append(P("Step 1 — Watch", S_H2))
    story.append(P(
        "The camera simply films the driver's face, the same way a video call does. "
        "The camera can be a webcam clipped to the dashboard, or a network camera "
        "elsewhere in the cab."
    ))

    story.append(P("Step 2 — Measure", S_H2))
    story.append(P(
        "This is the clever bit, and it is simpler than it sounds. For each picture, "
        "the computer finds the face and marks 68 tiny invisible dots on it — around "
        "each eye, around the mouth, down the nose, along the jaw. It's like tracing "
        "a face with a pencil."
    ))
    story.append(P(
        "Once the dots are placed, measuring becomes easy. How far apart are the "
        "upper and lower eyelid dots? If they're close together, the eye is shut. "
        "How far apart are the top and bottom lip dots? If they're far apart for a "
        "while, that's a yawn. Which way is the nose pointing? That tells you if the "
        "head is nodding forward."
    ))
    story.append(callout(
        "Why dots instead of \"looking at\" the face?",
        "A computer cannot \"see\" tiredness the way you can. But it is excellent at "
        "measuring distances between points. So we turn a hard question (\"does this "
        "person look sleepy?\") into an easy one (\"are these two dots closer "
        "together than usual, and for how long?\").",
        tint=SOFT, bar=RAUSCH,
    ))

    story.append(P("Step 3 — Decide", S_H2))
    story.append(P(
        "The measurements are compared against normal ranges. One blink means "
        "nothing — everybody blinks. The system cares about <b>patterns over time</b>: "
        "eyes shut for too much of the last minute, several yawns close together, "
        "the head repeatedly drooping. That's the difference between a blink and "
        "falling asleep."
    ))

    story.append(P("Step 4 — Act", S_H2))
    story.append(P(
        "If something is wrong, the system responds immediately — see section 5 for "
        "exactly what happens."
    ))

    # ---------------- 4. What it looks for ----------------
    story.append(P("4. What the system looks for", S_H1))
    story.append(P(
        "There are only a handful of signals, and each one is something you would "
        "notice yourself if you were sitting next to the driver:"
    ))
    story.append(data_table(
        [
            [P("The signal", S_CELL_B), P("In plain words", S_CELL_B), P("What it may mean", S_CELL_B)],
            [P("Eyes closing", S_CELL),
             P("How open the eyes are right now.", S_CELL),
             P("Eyes shut for more than a moment = drifting off.", S_CELL)],
            [P("Eyes shut over time", S_CELL),
             P("Out of the last minute, how much of it were the eyes actually closed?", S_CELL),
             P("If it's more than about 15% of the time, that's a well-known sign of real fatigue.", S_CELL)],
            [P("Yawning", S_CELL),
             P("How wide the mouth opens, and for how long.", S_CELL),
             P("A few yawns close together = tiredness building.", S_CELL)],
            [P("Head nodding", S_CELL),
             P("Whether the head is drooping forward.", S_CELL),
             P("The classic 'head bob' of someone losing the fight to stay awake.", S_CELL)],
            [P("Blink rate", S_CELL),
             P("How often the driver blinks in a minute.", S_CELL),
             P("Unusually little blinking can mean a tired, fixed stare.", S_CELL)],
            [P("Unsteady head movement", S_CELL),
             P("Whether the head is swaying or moving erratically rather than steadily.", S_CELL),
             P("Can suggest the driver is impaired — for example by alcohol.", S_CELL)],
        ],
        col_widths=[34 * mm, 55 * mm, PAGE_W - 2 * MARGIN - 89 * mm],
    ))
    story.append(Spacer(1, 4))
    story.append(callout(
        "An honest word about the alcohol part",
        "The system does <b>not</b> measure alcohol. It has no breathalyser. What it "
        "notices is <i>behaviour</i> that often comes with impairment — unsteady, "
        "erratic head movement and slow eye response. That is why the system says "
        "\"intoxication <i>suspected</i>\" and never \"intoxication proven\". It is a "
        "prompt for a human to check, not a verdict, and not a legal test.",
        tint=colors.HexColor("#FDECEA"), bar=RED,
    ))

    # ---------------- 5. What happens ----------------
    story.append(P("5. What happens when it notices something", S_H1))
    story.append(P(
        "The response is proportional — a small problem gets a small nudge, a "
        "serious one gets a serious reaction. Nothing is skipped, and nothing "
        "over-reacts."
    ))
    story.append(data_table(
        [
            [P("Situation", S_CELL_B), P("What the system does", S_CELL_B)],
            [P("<b>Everything is fine</b>", S_CELL),
             P("Nothing. It just keeps watching quietly.", S_CELL)],
            [P("<b>Early drowsiness</b><br/><font size=8 color='#6A6A6A'>a yawn, eyes starting to droop</font>", S_CELL),
             P("A short beep — a gentle 'wake up' nudge.", S_CELL)],
            [P("<b>Fatigue confirmed</b><br/><font size=8 color='#6A6A6A'>eyes shut too long, repeated yawns, head dropping</font>", S_CELL),
             P("An alarm sounds and a voice says: <i>\"Fatigue detected. Please pull over and rest.\"</i> "
               "A photo is saved, and the alert box buzzes, calls, and texts for help.", S_CELL)],
            [P("<b>Possible intoxication</b><br/><font size=8 color='#6A6A6A'>unsteady movement that keeps up for several seconds</font>", S_CELL),
             P("The loudest response: alarm and voice warning, a photo saved, the alert box buzzes / calls / "
               "texts, and the fleet manager is notified with the time and location.", S_CELL)],
            [P("<b>No face visible</b><br/><font size=8 color='#6A6A6A'>driver looked away, or the camera is blocked</font>", S_CELL),
             P("<b>No alarm.</b> This is deliberate — the system will not shout at someone just because it cannot "
               "see them. It simply notes it on the screen.", S_CELL)],
        ],
        col_widths=[62 * mm, PAGE_W - 2 * MARGIN - 62 * mm],
    ))
    story.append(Spacer(1, 6))
    story.append(P(
        "Two details worth knowing. First, the serious alerts are <b>held back for a "
        "few seconds</b> before calling for help — a single odd movement shouldn't "
        "trigger a phone call, but a pattern that persists should. Second, the "
        "system <b>won't spam</b>: once it has raised an alarm it waits before "
        "raising the same one again, so one drowsy episode results in one alert, "
        "not fifty."
    ))

    story.append(P("The alert box: buzz, call, text", S_H2))
    story.append(P(
        "The alert box is a small circuit board with a phone SIM card in it, wired "
        "to the computer. When the computer detects fatigue or possible "
        "intoxication, it sends the box a single short message: the word "
        "<b>ALERT</b>. That one word is the trigger. The box then does three things "
        "in order: it sounds its buzzer, it dials a phone number, and — if the call "
        "doesn't get through — it sends a text message instead. It works over the "
        "mobile network, so it does not need Wi-Fi or internet."
    ))

    # ---------------- 6. The photo record ----------------
    story.append(P("6. The photo record", S_H1))
    story.append(P(
        "Whenever fatigue or possible intoxication is detected, the system saves a "
        "single photo of that exact moment. The date and time are printed directly "
        "onto the picture, so the evidence and its timestamp can never drift apart."
    ))
    story.append(P(
        "Photos are filed by day, like a paper diary — one folder per date, each "
        "photo named by the time it was taken. Months later, you can answer "
        "\"what happened on the 3rd?\" in seconds."
    ))

    # ---------------- 7. Privacy ----------------
    story.append(P("7. Privacy — what is and isn't kept", S_H1))
    story.append(callout(
        "The driver is not being filmed and watched",
        "This is the most common worry, so it is worth being very clear. The live "
        "video <b>never leaves the vehicle</b>. Nobody, anywhere, can dial in and "
        "watch the driver. The camera's pictures are looked at by the computer for "
        "a split second, used to take the measurements, and then thrown away.",
        tint=colors.HexColor("#E8F5EC"), bar=GREEN,
    ))
    story.append(Spacer(1, 6))
    story.append(P("Only two kinds of information are ever kept or sent:", S_BODY))
    story.extend(bullets([
        "<b>The measurements</b> — numbers like \"eyes were 20% closed\". Not pictures. Numbers.",
        "<b>One photo per incident</b> — and only when something actually went wrong.",
    ]))
    story.append(P(
        "In other words: on a normal, uneventful trip, the system records nothing at "
        "all. It only ever creates a record at the moment it has something "
        "meaningful to report."
    ))
    story.append(P(
        "It also works <b>offline</b>. The important part — watching the driver and "
        "warning them — needs no internet whatsoever. The internet is only used to "
        "tell the office about an incident afterwards."
    ))

    # ---------------- 8. Dashboard & app ----------------
    story.append(P("8. The dashboard and the phone app", S_H1))
    story.append(P(
        "Both show the same thing, one on a screen and one in your pocket:"
    ))
    story.extend(bullets([
        "A quick count at the top: incidents in total, incidents today, how many were fatigue, how many were possible intoxication.",
        "The most recent incidents, each with its photo.",
        "A list grouped by day — tap a day to see everything that happened on it.",
        "Tap any incident to see the full photo, the exact time, and where it happened.",
        "A small indicator showing whether the camera and the alert box are currently connected.",
    ]))

    # ---------------- 9. Starting it up ----------------
    story.append(P("9. Starting it up", S_H1))
    story.append(P(
        "The order matters, and it is deliberate: <b>the messenger is hired before "
        "the watching begins.</b> There is no point spotting a problem if the thing "
        "that raises the alarm isn't ready yet."
    ))
    story.append(data_table(
        [
            [P("Order", S_CELL_B), P("What happens", S_CELL_B)],
            [P("<b>First</b>", S_CELL),
             P("The system lists the sockets the alert box could be plugged into and asks you to pick the right one. It then checks the connection and reports Connected or Disconnected.", S_CELL)],
            [P("<b>Second</b>", S_CELL),
             P("It asks which camera to use — the built-in one, a USB webcam, or a network camera (you type in its address). It checks the camera actually produces a picture.", S_CELL)],
            [P("<b>Third</b>", S_CELL),
             P("Only once both are working does it start watching the driver.", S_CELL)],
        ],
        col_widths=[22 * mm, PAGE_W - 2 * MARGIN - 22 * mm],
    ))
    story.append(Spacer(1, 6))
    story.append(P(
        "If something isn't plugged in, it says so in plain language — for example "
        "<i>\"No hardware detected. Please connect the device and try again.\"</i> — "
        "rather than failing silently. And if the camera drops out mid-journey, the "
        "system keeps trying to reconnect on its own."
    ))

    # ---------------- 10. Limits ----------------
    # ---------------- 10. Quick start ----------------
    story.append(P("10. Quick start: the exact routine", S_H1))
    story.append(P(
        "This is the day-to-day recipe for the common setup: a wireless camera "
        "(an ESP32-CAM) talking over your phone's hotspot, plus the alert box "
        "plugged into the computer. It takes about a minute. Do it in this order."
    ))
    story.append(steps_table([
        "<b>Plug in both cables</b> — one for the alert box, one for the camera.",
        "<b>Turn on your phone's mobile hotspot.</b> The camera and the computer "
        "must both be on this <i>same</i> hotspot, or they cannot find each other.",
        "<b>Wait for the camera to join the hotspot.</b> If you're not sure, check "
        "the hotspot's list of connected devices on your phone.",
        "<b>Open the camera's picture in a browser.</b> Take the camera's address "
        "and add " + mono(":81/stream") + " on the end, for example:<br/>"
        + mono("http://192.168.43.100:81/stream"),
        "<b>Check you can see the live picture, then copy the full address from "
        "the browser bar and close that tab.</b> Closing it matters — the camera "
        "can normally only send its picture to one place at a time, so if the "
        "browser keeps watching, the system can't.",
        "<b>Open the project folder.</b> Click the path bar at the top of the "
        "window, type " + mono("cmd") + " and press Enter. A black command window "
        "opens, already pointed at the project.",
        "<b>Start the system.</b> Type this and press Enter:<br/>"
        + mono("python main.py --serial-port COM4") + "<br/>"
        "<font size=9 color='#6A6A6A'>Use whichever port your alert box is on — "
        "if you're not sure, leave off the " + mono("--serial-port COM4")
        + " part and it will list the ports and let you pick.</font>",
        "<b>Choose the camera.</b> When it asks, press " + mono("i")
        + " (for IP camera) and paste the stream address you copied. Press Enter."
        "<br/><font size=9 color='#6A6A6A'>Pasting it without the "
        + mono("http://") + " is fine — the system fills that in for you.</font>",
        "<b>Open the dashboard.</b> When it prints a line starting with "
        + mono("Running on http://…") + ", copy that address into your browser. "
        "That's your dashboard — you're done.",
    ]))
    story.append(Spacer(1, 6))
    story.append(callout(
        "If something doesn't work",
        "<b>\"No hardware detected\"</b> — the alert box isn't plugged in, or you "
        "picked the wrong COM port. Run it again without the port and pick from "
        "the list.<br/>"
        "<b>\"Camera not reachable\"</b> — the camera hasn't joined the hotspot "
        "yet, the stream tab is still open in your browser, or the address is "
        "wrong. Re-check step 4.<br/>"
        "<b>The browser shows nothing at the camera address</b> — the hotspot may "
        "have dropped. Turn it off and on, and give the camera a few seconds to "
        "re-join.",
        tint=SOFT, bar=RAUSCH,
    ))

    story.append(P("11. What it can't do", S_H1))
    story.append(P(
        "Being honest about the limits is what makes the rest trustworthy:"
    ))
    story.extend(bullets([
        "<b>It is not a breathalyser.</b> It cannot measure alcohol, and it should never be treated as proof of anything. It flags behaviour for a human to check.",
        "<b>It needs to see the face.</b> Very poor light, a face turned away, or something covering the face all make its job harder.",
        "<b>It doesn't watch the road.</b> It has no opinion on speed, lanes, or other vehicles. Its only subject is the driver.",
        "<b>It assists — it does not take over.</b> It cannot steer, brake, or stop the vehicle. The driver remains fully responsible at all times.",
        "<b>It can be wrong.</b> Like any watchful passenger, it can occasionally cry wolf, or miss something. It improves the odds; it does not replace judgement.",
    ]))

    # ---------------- 11. Glossary ----------------
    story.append(P("12. Glossary", S_H1))
    story.append(P("The few terms you may hear people use about this system:", S_BODY))
    story.append(data_table(
        [
            [P("Term", S_CELL_B), P("What it really means", S_CELL_B)],
            [P("Fatigue alert", S_CELL), P("The system is confident the driver is tired enough to be dangerous.", S_CELL)],
            [P("Drowsy warning", S_CELL), P("Early signs of sleepiness — a gentle nudge, not an emergency.", S_CELL)],
            [P("Intoxication suspected", S_CELL), P("The driver is moving unsteadily in a way often associated with impairment. A suspicion for a human to check — never a proof.", S_CELL)],
            [P("Driver absent", S_CELL), P("The camera can't see a face right now. Noted on screen; no alarm.", S_CELL)],
            [P("Incident", S_CELL), P("One recorded event: a time, a photo, and what was detected.", S_CELL)],
            [P("PERCLOS", S_CELL), P("A long word for a simple idea: out of the last minute, what portion of it were the eyes closed? A widely trusted measure of real fatigue.", S_CELL)],
            [P("Dashboard", S_CELL), P("The web page listing incidents and their photos.", S_CELL)],
            [P("COM port", S_CELL), P("Just the name of the socket the alert box is plugged into.", S_CELL)],
        ],
        col_widths=[42 * mm, PAGE_W - 2 * MARGIN - 42 * mm],
    ))

    story.append(Spacer(1, 8))
    story.append(callout(
        "In one sentence",
        "A camera watches the driver's face, a computer measures whether their eyes, "
        "mouth and head say \"alert\" or \"in trouble\", and if it's trouble the system "
        "warns the driver instantly, saves a time-stamped photo, and calls for help "
        "— all without ever sending the video anywhere.",
        tint=colors.HexColor("#FFF0F3"), bar=RAUSCH,
    ))

    doc.build(story)
    return OUT


if __name__ == "__main__":
    path = build()
    print("Wrote", path, f"({os.path.getsize(path):,} bytes)")
