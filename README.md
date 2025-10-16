# 🎓 Canvas → Google Calendar Assistant (GPT-5 Edition)

An AI-powered productivity assistant that automatically syncs your **Canvas LMS assignments**, **class schedules**, and **study plans** directly into **Google Calendar** — powered by GPT-5.

---

## 🚀 Features

- 📅 **Canvas Integration**
  - Pulls assignments, due dates, and course info from Canvas API
  - Generates work sessions and study blocks using GPT-5

- 🧠 **Smart Weekly Planner**
  - Automatically fills free time with study plans
  - Suggests optimal times for each assignment

- 🏫 **Schedule Sync**
  - Pushes recurring class events from `schedule.json` to Google Calendar
  - Includes times, locations, and course names

- ✍️ **Manual Adders**
  - `addclass` → Add a new class interactively  
  - `addevent` → Add a custom event (e.g., hackathon)
  - `addtest` → Add a manual test/quiz and study reminder

- 🔁 **Reset Commands**
  - `resetall` → Delete all Canvas Assistant events
  - `resetschedule` → Remove semester classes only

---

## ⚙️ Setup

### 1️⃣ Clone & Install
```bash
git clone https://github.com/yourusername/canvas-assistant.git
cd canvas-assistant
pip install -r requirements.txt
2️⃣ Setup Environment
Create a .env file based on .env.example and include:

bash
Copy code
CANVAS_API_KEY=your_canvas_token
GOOGLE_CLIENT_ID=your_google_client_id
GOOGLE_CLIENT_SECRET=your_google_secret
3️⃣ Authenticate Google
bash
Copy code
python bootstrap.py
4️⃣ Run CLI
bash
Copy code
python main.py help
💡 Example Commands
bash
Copy code
python main.py pushcanvas
python main.py pushschedule
python main.py myplan --push
python main.py addclass
python main.py addevent
python main.py resetall
🛠️ Tech Stack
Python 3.11+

Google Calendar API

Canvas LMS API

SQLite

GPT-5 Integration for Smart Scheduling

📅 Roadmap
✅ Phase 1 — Backend Automation (Complete)
🟡 Phase 2 — Web Dashboard + Google Login (In Progress)
⚪ Phase 3 — Public Demo & Documentation

📸 Demo
Coming soon — interactive video + free web version for testing.

👨‍💻 Author
Varun Umapathy
Built with ❤️ for productivity and students everywhere.

yaml
Copy code

---

Would you like me to generate the `.txt` and `.md` files for download (so you can drop them straight into your project folder)?