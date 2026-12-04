# AI Study Assistant
 
A Flask web app that helps students organize their studies: track courses, keep notes for each course, and (soon) get AI-generated summaries and practice questions.
 
> The user interface is in Turkish.
 
## Features
 
**Working now**
 
- **Accounts:** register, log in and log out. Passwords are stored as hashes, never as plain text.
- **Courses:** add, list and delete courses. Each course has an instructor, a progress value (0–100%) and a note count.
- **Notes:** create, list, edit and delete notes inside each course.
- **Private data:** every database query is scoped to the logged-in user, so nobody can see or change another user's courses or notes. Trying to open someone else's note returns 404.
 
**In progress**
 
- **Dashboard:** the active course count comes from the database. The other statistics and the recent activity list are still sample data.
- **AI chat:** the page exists, but it currently shows a sample conversation. The AI is not connected yet.
 
## Tech stack
 
- Python 3, Flask
- SQLite (built into Python, no separate database server needed)
- Jinja2 templates, HTML/CSS, Bootstrap 5
 
## Getting started
 
You need **Python 3.10 or newer**.
 
```bash
# 1. Clone the repository
git clone https://github.com/melekcoder/AI-Study-Assistant.git
cd AI-Study-Assistant
 
# 2. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux
 
# 3. Install the dependencies
pip install -r requirements.txt
 
# 4. Run the app
python app.py
```
 
Then open **http://127.0.0.1:5000** in your browser.
 
The database file (`database.db`) is created automatically on the first run, using `schema.sql`.
 
**Optional:** for anything beyond local development, set your own secret key before starting the app:
 
```bash
$env:SECRET_KEY = "a-long-random-string"     # Windows PowerShell
# export SECRET_KEY="a-long-random-string"   # macOS / Linux
```
 
## Project structure
 
```
AI-Study-Assistant/
├── app.py             # Flask app: routes, login, database access
├── schema.sql         # Tables: users, courses, notes
├── requirements.txt
├── static/
│   └── style.css
└── templates/         # Home, login, register, dashboard, courses,
                       # course detail, note edit, AI chat pages
```
 
## Roadmap
 
- [x] User registration and login
- [x] Course management
- [x] Note management
- [ ] Dashboard statistics from real data
- [ ] AI topic summary
- [ ] AI question generator
- [ ] AI chat connected to a real model
- [ ] Task planner
- [ ] Tests and a live demo
 
