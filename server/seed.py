"""
Начальные данные: первый учитель и стартовые уроки

Вызывается при каждом запуске сервера, но ничего не дублирует:
учитель создаётся, только если его ещё нет, уроки - только если база пустая
"""

LESSONS = [
    {
        "title": "SQL Injection",
        "topic": "sqli",
        "content": (
            "SQL Injection happens when user input becomes part of an SQL command.\n\n"
            "Vulnerable code builds the query from strings:\n"
            "    query = \"SELECT * FROM users WHERE name = '\" + name + \"'\"\n\n"
            "If the user types  ' OR '1'='1  the condition is always true "
            "and the attacker gets all rows.\n\n"
            "Protection: parameterized queries. The command and the data "
            "are sent to the database separately:\n"
            "    cursor.execute(\"SELECT * FROM users WHERE name = ?\", (name,))\n\n"
            "Now the input is always treated as data, never as part of the command."
        ),
        "questions": [
            {
                "kind": "choice",
                "text": "What is the main cause of SQL Injection?",
                "options": [
                    "A slow database server",
                    "User input becomes part of the SQL command",
                    "Using too many tables",
                    "Weak passwords",
                ],
                "correct": "User input becomes part of the SQL command",
            },
            {
                "kind": "choice",
                "text": "Which technique prevents SQL Injection best?",
                "options": [
                    "Hiding error messages",
                    "Parameterized queries",
                    "Using a longer database password",
                    "Removing spaces from input",
                ],
                "correct": "Parameterized queries",
            },
            {
                "kind": "open",
                "text": "Explain in your own words why parameterized queries stop SQL Injection.",
                "options": None,
                "correct": (
                    "The query structure is sent separately from the values, "
                    "so the database never executes user input as SQL code."
                ),
            },
        ],
    },
    {
        "title": "Cross-Site Scripting (XSS)",
        "topic": "xss",
        "content": (
            "XSS happens when a website shows user input as HTML without escaping it.\n\n"
            "If a comment contains  <script>...</script>  the browser of every "
            "visitor runs that script. It can steal cookies or change the page.\n\n"
            "Types: Stored XSS (saved in the database), Reflected XSS "
            "(comes back from the URL), DOM-based XSS (in browser JavaScript).\n\n"
            "Protection: output encoding (escaping). The character < becomes &lt; "
            "so the browser shows it as text instead of running it. "
            "Content Security Policy (CSP) adds a second layer."
        ),
        "questions": [
            {
                "kind": "choice",
                "text": "Where does an XSS script run?",
                "options": [
                    "On the database server",
                    "In the victim's browser",
                    "In the operating system kernel",
                    "On the router",
                ],
                "correct": "In the victim's browser",
            },
            {
                "kind": "choice",
                "text": "Which type of XSS is saved in the database?",
                "options": ["Reflected XSS", "DOM-based XSS", "Stored XSS", "Blind SQLi"],
                "correct": "Stored XSS",
            },
            {
                "kind": "open",
                "text": "What does output encoding do and how does it protect against XSS?",
                "options": None,
                "correct": (
                    "It replaces special HTML characters like < and > with safe codes, "
                    "so the browser shows the input as text and does not execute it."
                ),
            },
        ],
    },
    {
        "title": "Secure Password Storage",
        "topic": "passwords",
        "content": (
            "Passwords must never be stored as plain text.\n\n"
            "A hash function turns a password into a fixed string and cannot be reversed. "
            "But attackers can still guess passwords and compare hashes.\n\n"
            "Salt: a random value per user. The same password gives different hashes, "
            "and precomputed rainbow tables stop working.\n\n"
            "Pepper: a secret value stored outside the database.\n\n"
            "Slow hashing (PBKDF2, bcrypt, Argon2) repeats the hash many times "
            "so every guess costs the attacker a lot of time."
        ),
        "questions": [
            {
                "kind": "choice",
                "text": "What is the main purpose of a salt?",
                "options": [
                    "To encrypt the database",
                    "To make the same passwords produce different hashes",
                    "To make passwords shorter",
                    "To hide the username",
                ],
                "correct": "To make the same passwords produce different hashes",
            },
            {
                "kind": "choice",
                "text": "Where should the pepper be stored?",
                "options": [
                    "In the users table",
                    "Outside the database, for example in a config secret",
                    "In the HTML page",
                    "In the password itself",
                ],
                "correct": "Outside the database, for example in a config secret",
            },
            {
                "kind": "open",
                "text": "Why is a slow hash function better for passwords than a fast one?",
                "options": None,
                "correct": (
                    "A slow hash makes each guess expensive, so brute force "
                    "takes too long, while one login is still fast enough."
                ),
            },
        ],
    },
]


def seed(db, auth, config):
    # 1. первый учитель
    if db.get_user_by_username(config.admin_username) is None:
        if not config.admin_password:
            raise ValueError("ADMIN_PASSWORD is not set in .env")
        auth.create_teacher(config.admin_username, config.admin_password)

    # 2. стартовые уроки, только если уроков ещё нет
    if db.list_lessons():
        return

    teacher = db.get_user_by_username(config.admin_username)
    for order_num, lesson in enumerate(LESSONS, start=1):
        lesson_id = db.create_lesson(
            lesson["title"], lesson["topic"], lesson["content"], order_num, teacher["id"]
        )
        for q in lesson["questions"]:
            db.create_question(lesson_id, q["kind"], q["text"], q["options"], q["correct"])
