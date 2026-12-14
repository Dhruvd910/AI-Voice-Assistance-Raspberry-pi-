"""Writes docs/Liza_Architecture.docx: the Raspberry Pi bot and the website, side by side."""
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.table import WD_TABLE_ALIGNMENT

OUT = "/home/pi1/liza/docs/Liza_Architecture.docx"
doc = Document()
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(10.5)


def table(header, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Light Grid Accent 1"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        cell = t.rows[0].cells[i]
        cell.text = h
        cell.paragraphs[0].runs[0].bold = True
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = v
    for row in t.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(9)
    doc.add_paragraph()


def para(text):
    doc.add_paragraph(text)


doc.add_heading("LIZA Bot", 0)
para("Liza is one tutor with two front ends: the Raspberry Pi device (a touch "
     "screen in a classroom) and the website. They share the teaching content "
     "and prompts, but run on different hardware and reach different services. "
     "This document describes both, from the code as it stands on 5 November 2026.")

doc.add_heading("Overview", 1)
table(["Part", "Where it runs", "What it does"], [
    ["Pi device (Liza)", "Raspberry Pi 5, 8 GB, touch screen", "The full app: Tk screens, voice in and out, camera, 3D, music, files, wake word."],
    ["Pi 3D engine", "Separate Python venv (3d_education_engine)", "Draws the physics and biology models with VTK, in its own process."],
    ["Website pages", "Static files on the AWS server, served by Caddy", "The browser app: the same screens, redrawn at the device's coordinates."],
    ["Website API", "AWS Lightsail server, Mumbai (ap-south-1)", "FastAPI: profiles, turns, voice, KG content, 3D scenes, progress."],
    ["Database", "Postgres in Docker on the same server (website); Postgres on the Pi (device)", "Students, conversation turns, progress, usage limits."],
    ["Language model", "OpenRouter (Gemini 2.5 Flash)", "Writes Liza's replies. Called from both."],
    ["Speech to text", "Groq (Whisper)", "Turns the child's voice into text. Called from both."],
    ["Text to speech", "Cartesia", "Liza's voice. Called from both; the website rotates four keys."],
    ["Sign-in", "Firebase Authentication (project liza-tutor-web)", "Email and password for the website. Being turned on; not yet live."],
], widths=None)

doc.add_heading("Architecture", 1)
doc.add_heading("Components", 2)
table(["Functionality", "Technology we use"], [
    ["Touch screen and every screen of the app", "Tk (Python's built-in windowing library), drawn at 800 x 480"],
    ["Listening to the child (speech to text)", "Groq Whisper, with a local energy check for when someone is speaking"],
    ["Wake word (\"Hey Liza\")", "Local speech recognition on the Pi, plus the same Groq service"],
    ["Liza's replies (thinking and answering)", "OpenRouter, using the Gemini 2.5 Flash model"],
    ["Liza's voice (text to speech)", "Cartesia voice service; the browser's voice is not used on the device"],
    ["Playing sound and stopping her mid-sentence", "Audio playback library with barge-in (the child can interrupt)"],
    ["Camera and what it sees", "rpicam (the Raspberry Pi camera tools)"],
    ["Pictures, graphs and diagrams on the board", "Matplotlib and Pillow drawn to images"],
    ["Chemistry molecules", "RDKit, with names looked up on PubChem"],
    ["3D models of body, cells and physics", "VTK / PyVista in a separate Python environment"],
    ["3D Explorer (anatomy trial)", "Chromium in kiosk mode, with Three.js"],
    ["Geometry lab (tap and measure solids)", "Our own geometry code, drawn on Tk"],
    ["Reading the whiteboard", "Our own stroke reader, with Liza's suggestion buttons"],
    ["Kindergarten lessons and story animations", "Our own content, with pre-drawn animation frames"],
    ["Workbook pages", "Our own page layouts on Tk"],
    ["Progress dashboard", "Charts drawn directly on the canvas (no chart library)"],
    ["Students, progress and chat history", "PostgreSQL on the Pi"],
    ["Music and files", "The Pi's own media player and file access"],
    ["Textbooks", "Local text store, searched on the Pi"],
])
doc.add_heading("One question, end to end", 2)
for step in [
    "The child taps SPEAK or says \"Hey Liza\". The microphone records until a pause.",
    "The audio goes to Groq Whisper. Invented phrases (\"Thank you.\" from silence) are dropped.",
    "The text, the recent turns, and the screen state (what is on the board, which buttons are up) go to the model through the device's prompt rules.",
    "The reply streams back. Each sentence is spoken as soon as it arrives (Cartesia), and her action tag runs: a picture, a 3D model, a graph, or a page change.",
    "Progress is written to Postgres; the turn is saved to the chat log.",
]:
    doc.add_paragraph(step, style="List Number")
doc.add_heading("Rules that matter", 2)
for rule in [
    "Everything the device draws must have an equal in the website, or the reason is written down. The website uses the same lesson content, workbook word lists and story plans as the device.",
    "The device stays on its own microphone and camera. The website asks the browser for them.",
    "Music, files and the wake word are device-only.",
    "Edits to the device only take effect after `liza restart`.",
]:
    doc.add_paragraph(rule, style="List Bullet")

doc.add_heading("Liza Website", 0)
doc.add_heading("Architecture", 1)
doc.add_heading("Components", 2)
table(["Functionality", "Technology we use"], [
    ["Pages the child and teacher see", "Plain JavaScript in the browser (no framework)"],
    ["Screens that look like the device", "Same layout as the device, scaled to fit any screen"],
    ["Microphone and camera", "Browser media access (requires HTTPS)"],
    ["Liza's voice", "Cartesia, through our server, with four keys that rotate"],
    ["Speech to text", "Groq Whisper, through our server"],
    ["Liza's replies", "OpenRouter (Gemini 2.5 Flash), through our server"],
    ["Story animations", "LottieFiles animated characters, played with the Lottie player"],
    ["Story cartoons", "YouTube's own player, embedded (nothing is downloaded)"],
    ["3D models", "Three.js for shapes and molecules; recorded videos for physics models"],
    ["Geometry lab and graphs", "Three.js and plain drawing in the browser"],
    ["Progress dashboard", "Charts drawn in the browser (no chart library)"],
    ["Server (all of the above)", "FastAPI, on Python"],
    ["Storing students, chats and progress", "PostgreSQL 16 in a container"],
    ["HTTPS, pages and forwarding", "Caddy web server (certificates renew by themselves)"],
    ["Hosting", "AWS Lightsail server in Mumbai, with Docker Compose"],
    ["Sign-in (planned)", "Firebase Authentication, email and password"],
])
doc.add_heading("Addresses and hosting", 2)
table(["Address", "Status"], [
    ["https://3-108-162-179.sslip.io", "Live. Free HTTPS name for the Mumbai server; works now."],
    ["https://mynobi.in (and www)", "Waiting. The DNS record at GoDaddy needs the domain verified first."],
    ["https://liza-tutor-web.web.app", "Older Firebase copy, cloud backend on Vercel (liza-api). Pages are not updated."],
    ["Vercel + Tailscale copy", "Older. Pages on Vercel, backend on the Pi through Tailscale Funnel. Kept as it was."],
])
doc.add_heading("API routes", 2)
table(["Method", "Path", "Purpose"], [
    ["GET", "/api/health", "Is the server up, and which services are set."],
    ["GET / POST", "/api/profiles", "List students; add one."],
    ["PATCH / DELETE", "/api/profiles/{id}", "Change or remove a student (not the demo students)."],
    ["GET / DELETE", "/api/profiles/{id}/history", "Read or clear the chat history."],
    ["GET", "/api/profiles/{id}/progress", "Progress, totals, daily activity, letters and goals for the dashboard."],
    ["POST", "/api/progress", "Record an activity."],
    ["POST", "/api/turn", "One conversation turn (streamed, one JSON line per event)."],
    ["POST", "/api/transcribe", "Speech to text for a recording."],
    ["GET / POST", "/api/tts", "Liza's voice for a line (GET is cached at the edge)."],
    ["POST", "/api/visual", "Draw a board picture, a 3D model or a graph from a button press."],
    ["POST", "/api/graph", "The live graph's curves for new slider values."],
    ["POST", "/api/board/read", "What the whiteboard writing says, and its suggestion buttons."],
    ["POST", "/api/geometry, /api/geometry/measure", "The geometry lab's figure and its measurements."],
    ["GET", "/api/weather", "Local weather for the home screen."],
    ["GET", "/api/kg, /api/kg/test", "Kindergarten content and test questions."],
    ["POST", "/api/kg/check, /api/kg/ask", "Check a KG answer; ask Liza a question during a lesson."],
    ["POST", "/api/holo/ask", "Ask about a part in the 3D Explorer."],
])
doc.add_heading("Limits, cost and safety", 2)
for rule in [
    "Per visitor: turns per minute (TURNS_PER_MINUTE), voice sentences per minute, progress and graph calls per minute.",
    "All visitors together: a daily cap on replies (DAILY_TURN_CAP) and on voice characters.",
    "Cartesia allows two requests at once on the plan. The website keeps a list of four keys: a key that runs out is set aside for an hour; a busy key is skipped for that line.",
    "Sign-in (planned): each student belongs to one account. Every route that reads a student checks the account first; a student from another account looks like it does not exist.",
]:
    doc.add_paragraph(rule, style="List Bullet")

doc.add_heading("Deploying", 2)
para("Publishing the website is one command (bash deploy script in the web folder). It builds the pages and the backend, "
     "copies them to the server, reads the keys from Liza's settings plus the website's own key file, and restarts the containers. "
     "The 3D recordings and animation sheets are rebuilt separately with their own tools.")

doc.add_heading("Shared rules", 1)
table(["Topic", "Device", "Website"], [
    ["Speech in", "Microphone with wake word or SPEAK", "Browser microphone, SPEAK only"],
    ["Camera", "rpicam on the Pi", "Browser camera (needs https)"],
    ["3D models", "VTK engine in its own process", "Recorded videos plus Three.js shapes"],
    ["Story animation", "Pre-drawn animation frames", "LottieFiles animated characters"],
    ["Story videos", "Not yet", "YouTube player for each story"],
    ["Accounts", "None: the device is the account", "Email and password (planned, Firebase)"],
    ["Music and files", "Yes", "No"],
])

doc.add_heading("Open items", 1)
for item in [
    "Turn on sign-in: Email/Password is switched on in Firebase; the website needs a re-check and a test before it goes live.",
    "Connect mynobi.in: verify the domain at GoDaddy, then set the A record to 3.108.162.179.",
    "Story stage on the Pi shows frames rendered from the same animations; a second pass may be needed for timing.",
    "Retire or update the older Firebase and Vercel copies once the AWS address is the one people use.",
]:
    doc.add_paragraph(item, style="List Bullet")

doc.save(OUT)
print("wrote", OUT)
