"""
Начальные данные: первый учитель и стартовый курс Python

Вызывается при каждом запуске сервера, но ничего не дублирует:
учитель создаётся, только если его ещё нет, уроки - только если база пустая

Формат задачи:
    title, statement - название и условие
    starter          - заготовка, которую ученик видит в редакторе
    solution         - эталонное решение: в базу НЕ пишется, нужно только для
                       теста tests/test_seed.py, который проверяет сами тесты задачи
    tests            - список (вход, ожидаемый вывод, скрытый ли тест)

video_url пустой: настоящие ссылки на видео учитель вставляет сам
"""


def multiplication_row(n):
    """Ожидаемый вывод задачи "Multiplication row" для числа n"""
    return "\n".join(f"{n} x {i} = {n * i}" for i in range(1, 11))


LESSONS = [
    {
        "title": "Output and variables",
        "topic": "basics",
        "content": (
            "print() shows text on the screen:\n\n"
            "    print(\"Hello!\")\n\n"
            "A variable is a name for a value. Use = to store a value:\n\n"
            "    name = \"Dana\"\n"
            "    print(name)\n\n"
            "input() reads one line that the user types. It always returns text:\n\n"
            "    name = input()\n"
            "    print(\"Hi, \" + name)\n\n"
            "The + sign joins two pieces of text together.\n"
            "In the tasks, the input is already prepared for you: every call of input() "
            "reads the next line."
        ),
        "tasks": [
            {
                "title": "Hello, name",
                "statement": (
                    "Read a name and print a greeting.\n\n"
                    "Input: Sasha\nOutput: Hello, Sasha!"
                ),
                "starter": "name = input()\n",
                "solution": "name = input()\nprint(\"Hello, \" + name + \"!\")\n",
                "tests": [
                    ("Sasha", "Hello, Sasha!", False),
                    ("Dana", "Hello, Dana!", True),
                    ("Yossi Cohen", "Hello, Yossi Cohen!", True),
                ],
            },
            {
                "title": "Swap two lines",
                "statement": (
                    "Read two lines and print them in the opposite order.\n\n"
                    "Input:\nfirst\nsecond\n\nOutput:\nsecond\nfirst"
                ),
                "starter": "a = input()\nb = input()\n",
                "solution": "a = input()\nb = input()\nprint(b)\nprint(a)\n",
                "tests": [
                    ("first\nsecond", "second\nfirst", False),
                    ("1\n2", "2\n1", True),
                    ("hello\nworld", "world\nhello", True),
                ],
            },
        ],
    },
    {
        "title": "Numbers and types",
        "topic": "types",
        "content": (
            "Python has different types of values:\n\n"
            "    5        int   - a whole number\n"
            "    2.5      float - a number with a point\n"
            "    \"5\"      str   - text\n\n"
            "input() returns text, so turn it into a number with int():\n\n"
            "    age = int(input())\n"
            "    print(age + 1)\n\n"
            "Math operators:\n\n"
            "    7 + 2   ->  9\n"
            "    7 - 2   ->  5\n"
            "    7 * 2   ->  14\n"
            "    7 / 2   ->  3.5   (always a float)\n"
            "    7 // 2  ->  3     (whole part)\n"
            "    7 % 2   ->  1     (remainder)\n\n"
            "Without int(), \"2\" + \"3\" is \"23\": text is joined, not added."
        ),
        "tasks": [
            {
                "title": "Sum of two numbers",
                "statement": "Read two whole numbers, each on its own line, and print their sum.",
                "starter": "a = input()\nb = input()\n",
                "solution": "a = int(input())\nb = int(input())\nprint(a + b)\n",
                "tests": [
                    ("2\n3", "5", False),
                    ("-4\n10", "6", True),
                    ("0\n0", "0", True),
                    ("123\n877", "1000", True),
                ],
            },
            {
                "title": "Rectangle",
                "statement": (
                    "Read the width and the height of a rectangle.\n"
                    "Print its area on the first line and its perimeter on the second line.\n\n"
                    "Input:\n3\n4\n\nOutput:\n12\n14"
                ),
                "starter": "width = int(input())\nheight = int(input())\n",
                "solution": (
                    "width = int(input())\nheight = int(input())\n"
                    "print(width * height)\nprint(2 * (width + height))\n"
                ),
                "tests": [
                    ("3\n4", "12\n14", False),
                    ("5\n5", "25\n20", True),
                    ("1\n10", "10\n22", True),
                ],
            },
            {
                "title": "Minutes to hours",
                "statement": (
                    "Read a number of minutes and print it as hours and minutes.\n\n"
                    "Input: 135\nOutput: 2 hours 15 minutes\n\n"
                    "Hint: use // and %."
                ),
                "starter": "minutes = int(input())\n",
                "solution": (
                    "minutes = int(input())\n"
                    "print(minutes // 60, \"hours\", minutes % 60, \"minutes\")\n"
                ),
                "tests": [
                    ("135", "2 hours 15 minutes", False),
                    ("59", "0 hours 59 minutes", True),
                    ("120", "2 hours 0 minutes", True),
                ],
            },
        ],
    },
    {
        "title": "Conditions",
        "topic": "if",
        "content": (
            "if runs code only when a condition is true:\n\n"
            "    age = int(input())\n"
            "    if age >= 18:\n"
            "        print(\"adult\")\n"
            "    else:\n"
            "        print(\"child\")\n\n"
            "The code inside if is moved right by 4 spaces. This is how Python "
            "knows what belongs to the if.\n\n"
            "Compare values with:  ==  !=  <  >  <=  >=\n"
            "Note: = stores a value, == compares two values.\n\n"
            "elif checks the next condition when the first one is false:\n\n"
            "    if t > 30:\n"
            "        print(\"hot\")\n"
            "    elif t > 15:\n"
            "        print(\"warm\")\n"
            "    else:\n"
            "        print(\"cold\")\n\n"
            "Join conditions with and, or, not."
        ),
        "tasks": [
            {
                "title": "Even or odd",
                "statement": "Read a whole number. Print even if it is even, otherwise print odd.",
                "starter": "n = int(input())\n",
                "solution": "n = int(input())\nif n % 2 == 0:\n    print(\"even\")\nelse:\n    print(\"odd\")\n",
                "tests": [
                    ("4", "even", False),
                    ("7", "odd", False),
                    ("0", "even", True),
                    ("-3", "odd", True),
                ],
            },
            {
                "title": "Biggest of three",
                "statement": "Read three whole numbers, each on its own line, and print the biggest one.",
                "starter": "a = int(input())\nb = int(input())\nc = int(input())\n",
                "solution": (
                    "a = int(input())\nb = int(input())\nc = int(input())\n"
                    "biggest = a\n"
                    "if b > biggest:\n    biggest = b\n"
                    "if c > biggest:\n    biggest = c\n"
                    "print(biggest)\n"
                ),
                "tests": [
                    ("1\n5\n3", "5", False),
                    ("-1\n-5\n-3", "-1", True),
                    ("7\n7\n2", "7", True),
                    ("1\n2\n9", "9", True),
                ],
            },
            {
                "title": "Grade",
                "statement": (
                    "Read a score from 0 to 100 and print the grade:\n"
                    "A for 90 and more, B for 80-89, C for 70-79, F for less than 70."
                ),
                "starter": "score = int(input())\n",
                "solution": (
                    "score = int(input())\n"
                    "if score >= 90:\n    print(\"A\")\n"
                    "elif score >= 80:\n    print(\"B\")\n"
                    "elif score >= 70:\n    print(\"C\")\n"
                    "else:\n    print(\"F\")\n"
                ),
                "tests": [
                    ("95", "A", False),
                    ("85", "B", False),
                    ("90", "A", True),
                    ("70", "C", True),
                    ("69", "F", True),
                ],
            },
        ],
    },
    {
        "title": "Loops",
        "topic": "loops",
        "content": (
            "A loop repeats code many times.\n\n"
            "for goes over a range of numbers:\n\n"
            "    for i in range(1, 4):\n"
            "        print(i)\n\n"
            "This prints 1, 2, 3. range(1, 4) stops BEFORE 4.\n\n"
            "while repeats while a condition is true:\n\n"
            "    n = 3\n"
            "    while n > 0:\n"
            "        print(n)\n"
            "        n = n - 1\n\n"
            "Be careful: if the condition never becomes false, the loop never ends. "
            "On CodeCell such a program is stopped after 2 seconds.\n\n"
            "A common pattern is a counter or a total:\n\n"
            "    total = 0\n"
            "    for i in range(1, 6):\n"
            "        total = total + i\n"
            "    print(total)   # 15"
        ),
        "tasks": [
            {
                "title": "Sum from 1 to N",
                "statement": "Read a whole number N (0 or more) and print the sum 1 + 2 + ... + N.",
                "starter": "n = int(input())\ntotal = 0\n",
                "solution": "n = int(input())\ntotal = 0\nfor i in range(1, n + 1):\n    total += i\nprint(total)\n",
                "tests": [
                    ("5", "15", False),
                    ("1", "1", False),
                    ("100", "5050", True),
                    ("0", "0", True),
                ],
            },
            {
                "title": "Countdown",
                "statement": (
                    "Read a whole number N (1 or more). Print the numbers from N down to 1, "
                    "each on its own line, and then Go!\n\n"
                    "Input: 3\nOutput:\n3\n2\n1\nGo!"
                ),
                "starter": "n = int(input())\n",
                "solution": "n = int(input())\nwhile n > 0:\n    print(n)\n    n -= 1\nprint(\"Go!\")\n",
                "tests": [
                    ("3", "3\n2\n1\nGo!", False),
                    ("1", "1\nGo!", True),
                    ("5", "5\n4\n3\n2\n1\nGo!", True),
                ],
            },
            {
                "title": "Multiplication row",
                "statement": (
                    "Read a whole number n and print its multiplication row from 1 to 10.\n\n"
                    "Input: 2\nOutput:\n2 x 1 = 2\n2 x 2 = 4\n...\n2 x 10 = 20"
                ),
                "starter": "n = int(input())\n",
                "solution": "n = int(input())\nfor i in range(1, 11):\n    print(n, \"x\", i, \"=\", n * i)\n",
                "tests": [
                    ("2", multiplication_row(2), False),
                    ("7", multiplication_row(7), True),
                    ("0", multiplication_row(0), True),
                ],
            },
        ],
    },
    {
        "title": "Strings",
        "topic": "strings",
        "content": (
            "A string is text. Every character has an index that starts from 0:\n\n"
            "    word = \"code\"\n"
            "    print(word[0])     # c\n"
            "    print(word[-1])    # e  (last character)\n"
            "    print(len(word))   # 4\n\n"
            "Slices take a part of a string:\n\n"
            "    print(word[1:3])   # od\n"
            "    print(word[::-1])  # edoc  (reversed)\n\n"
            "Useful methods:\n\n"
            "    \"Hi\".lower()        # hi\n"
            "    \"Hi\".upper()        # HI\n"
            "    \"a,b\".split(\",\")    # ['a', 'b']\n\n"
            "You can go over a string with for:\n\n"
            "    for letter in \"abc\":\n"
            "        print(letter)"
        ),
        "tasks": [
            {
                "title": "Reverse",
                "statement": "Read a line and print it backwards.\n\nInput: hello\nOutput: olleh",
                "starter": "text = input()\n",
                "solution": "text = input()\nprint(text[::-1])\n",
                "tests": [
                    ("hello", "olleh", False),
                    ("a", "a", True),
                    ("Python 3", "3 nohtyP", True),
                ],
            },
            {
                "title": "Count vowels",
                "statement": (
                    "Read a line and print how many vowels (a, e, i, o, u) it has. "
                    "Big and small letters both count."
                ),
                "starter": "text = input()\ncount = 0\n",
                "solution": (
                    "text = input()\ncount = 0\n"
                    "for letter in text.lower():\n"
                    "    if letter in \"aeiou\":\n"
                    "        count += 1\n"
                    "print(count)\n"
                ),
                "tests": [
                    ("hello", "2", False),
                    ("AEIOU", "5", True),
                    ("rhythm", "0", True),
                    ("Programming is fun", "5", True),
                ],
            },
            {
                "title": "Palindrome",
                "statement": (
                    "A palindrome reads the same from both sides, like level. "
                    "Read a word and print yes if it is a palindrome, otherwise no. "
                    "Ignore big and small letters: Racecar is a palindrome."
                ),
                "starter": "word = input()\n",
                "solution": (
                    "word = input().lower()\n"
                    "if word == word[::-1]:\n    print(\"yes\")\nelse:\n    print(\"no\")\n"
                ),
                "tests": [
                    ("level", "yes", False),
                    ("hello", "no", False),
                    ("Racecar", "yes", True),
                    ("ab", "no", True),
                ],
            },
        ],
    },
    {
        "title": "Lists",
        "topic": "lists",
        "content": (
            "A list keeps many values in order:\n\n"
            "    numbers = [3, 1, 2]\n"
            "    print(numbers[0])      # 3\n"
            "    print(len(numbers))    # 3\n"
            "    numbers.append(10)     # [3, 1, 2, 10]\n\n"
            "Go over a list with for:\n\n"
            "    for n in numbers:\n"
            "        print(n)\n\n"
            "Read many numbers from one line:\n\n"
            "    parts = input().split()          # \"3 1 2\" -> ['3', '1', '2']\n"
            "    numbers = []\n"
            "    for part in parts:\n"
            "        numbers.append(int(part))\n\n"
            "Useful functions: max(numbers), min(numbers), sum(numbers), sorted(numbers).\n\n"
            "Print a list with spaces between the items:\n\n"
            "    print(\" \".join(str(n) for n in numbers))"
        ),
        "tasks": [
            {
                "title": "Biggest in a list",
                "statement": (
                    "Read whole numbers from one line, separated by spaces, "
                    "and print the biggest one."
                ),
                "starter": "parts = input().split()\n",
                "solution": (
                    "parts = input().split()\n"
                    "numbers = [int(p) for p in parts]\n"
                    "print(max(numbers))\n"
                ),
                "tests": [
                    ("3 9 2", "9", False),
                    ("-5 -2 -9", "-2", True),
                    ("4", "4", True),
                ],
            },
            {
                "title": "Only even",
                "statement": (
                    "Read whole numbers from one line and print only the even ones, "
                    "in the same order, separated by spaces. If there are none, print none."
                ),
                "starter": "parts = input().split()\n",
                "solution": (
                    "parts = input().split()\n"
                    "even = [p for p in parts if int(p) % 2 == 0]\n"
                    "if even:\n    print(\" \".join(even))\nelse:\n    print(\"none\")\n"
                ),
                "tests": [
                    ("1 2 3 4", "2 4", False),
                    ("1 3 5", "none", True),
                    ("10 -2 7", "10 -2", True),
                ],
            },
            {
                "title": "Sort numbers",
                "statement": (
                    "Read whole numbers from one line and print them from small to big, "
                    "separated by spaces."
                ),
                "starter": "parts = input().split()\n",
                "solution": (
                    "numbers = [int(p) for p in input().split()]\n"
                    "print(\" \".join(str(n) for n in sorted(numbers)))\n"
                ),
                "tests": [
                    ("3 1 2", "1 2 3", False),
                    ("5 -1 5 0", "-1 0 5 5", True),
                    ("10 9", "9 10", True),
                ],
            },
        ],
    },
    {
        "title": "Functions",
        "topic": "functions",
        "content": (
            "A function is a named piece of code that you can use many times:\n\n"
            "    def greet(name):\n"
            "        return \"Hi, \" + name\n\n"
            "    print(greet(\"Dana\"))   # Hi, Dana\n\n"
            "name is a parameter: the value you give the function.\n"
            "return sends the result back. A function without return gives None.\n\n"
            "A function can have many parameters:\n\n"
            "    def area(width, height):\n"
            "        return width * height\n\n"
            "Functions make code shorter, easier to read and easier to test."
        ),
        "tasks": [
            {
                "title": "Square",
                "statement": "Write the function square(n) that returns n * n. The rest of the code is ready.",
                "starter": (
                    "def square(n):\n"
                    "    # write the function here\n"
                    "    pass\n\n\n"
                    "n = int(input())\nprint(square(n))\n"
                ),
                "solution": "def square(n):\n    return n * n\n\n\nn = int(input())\nprint(square(n))\n",
                "tests": [
                    ("3", "9", False),
                    ("-4", "16", True),
                    ("0", "0", True),
                ],
            },
            {
                "title": "Is prime",
                "statement": (
                    "A prime number is bigger than 1 and divides only by 1 and by itself. "
                    "Write is_prime(n) that returns True or False. "
                    "The program prints yes or no."
                ),
                "starter": (
                    "def is_prime(n):\n"
                    "    # write the function here\n"
                    "    pass\n\n\n"
                    "n = int(input())\n"
                    "if is_prime(n):\n    print(\"yes\")\nelse:\n    print(\"no\")\n"
                ),
                "solution": (
                    "def is_prime(n):\n"
                    "    if n < 2:\n        return False\n"
                    "    for d in range(2, n):\n"
                    "        if n % d == 0:\n            return False\n"
                    "    return True\n\n\n"
                    "n = int(input())\n"
                    "if is_prime(n):\n    print(\"yes\")\nelse:\n    print(\"no\")\n"
                ),
                "tests": [
                    ("7", "yes", False),
                    ("8", "no", False),
                    ("1", "no", True),
                    ("2", "yes", True),
                    ("97", "yes", True),
                ],
            },
            {
                "title": "Factorial",
                "statement": (
                    "Write factorial(n) that returns 1 * 2 * ... * n. "
                    "factorial(0) is 1."
                ),
                "starter": (
                    "def factorial(n):\n"
                    "    # write the function here\n"
                    "    pass\n\n\n"
                    "n = int(input())\nprint(factorial(n))\n"
                ),
                "solution": (
                    "def factorial(n):\n"
                    "    result = 1\n"
                    "    for i in range(2, n + 1):\n"
                    "        result *= i\n"
                    "    return result\n\n\n"
                    "n = int(input())\nprint(factorial(n))\n"
                ),
                "tests": [
                    ("5", "120", False),
                    ("0", "1", True),
                    ("10", "3628800", True),
                ],
            },
        ],
    },
    {
        "title": "Dictionaries",
        "topic": "dicts",
        "content": (
            "A dictionary keeps pairs: a key and its value:\n\n"
            "    ages = {\"dana\": 17, \"sasha\": 18}\n"
            "    print(ages[\"sasha\"])     # 18\n"
            "    ages[\"yossi\"] = 16       # add a new pair\n\n"
            "Check if a key exists with in:\n\n"
            "    if \"dana\" in ages:\n"
            "        print(\"found\")\n\n"
            "Go over all pairs:\n\n"
            "    for name in ages:\n"
            "        print(name, ages[name])\n\n"
            "Counting with a dictionary is a very common pattern:\n\n"
            "    counts = {}\n"
            "    for word in [\"a\", \"b\", \"a\"]:\n"
            "        if word in counts:\n"
            "            counts[word] += 1\n"
            "        else:\n"
            "            counts[word] = 1\n"
            "    print(counts)   # {'a': 2, 'b': 1}"
        ),
        "tasks": [
            {
                "title": "Word count",
                "statement": (
                    "Read words from one line. For every different word print the word "
                    "and how many times it appears, in the order of first appearance.\n\n"
                    "Input: a b a\nOutput:\na 2\nb 1"
                ),
                "starter": "words = input().split()\ncounts = {}\n",
                "solution": (
                    "words = input().split()\ncounts = {}\n"
                    "for word in words:\n"
                    "    if word in counts:\n        counts[word] += 1\n"
                    "    else:\n        counts[word] = 1\n"
                    "for word in counts:\n    print(word, counts[word])\n"
                ),
                "tests": [
                    ("a b a", "a 2\nb 1", False),
                    ("one", "one 1", True),
                    ("x y z x y x", "x 3\ny 2\nz 1", True),
                ],
            },
            {
                "title": "Phone book",
                "statement": (
                    "The first line has a number N. The next N lines have a name and a phone, "
                    "separated by a space. The last line has a name to find. "
                    "Print the phone of that name, or not found.\n\n"
                    "Input:\n2\ndana 123\nsasha 456\nsasha\n\nOutput: 456"
                ),
                "starter": "n = int(input())\nbook = {}\n",
                "solution": (
                    "n = int(input())\nbook = {}\n"
                    "for i in range(n):\n"
                    "    name, phone = input().split()\n"
                    "    book[name] = phone\n"
                    "name = input()\n"
                    "if name in book:\n    print(book[name])\nelse:\n    print(\"not found\")\n"
                ),
                "tests": [
                    ("2\ndana 123\nsasha 456\nsasha", "456", False),
                    ("1\ndana 123\nyossi", "not found", True),
                    ("3\na 1\nb 2\nc 3\na", "1", True),
                ],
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
    for lesson_order, lesson in enumerate(LESSONS, start=1):
        lesson_id = db.create_lesson(
            lesson["title"], lesson["topic"], lesson["content"], lesson_order, teacher["id"]
        )
        for task_order, task in enumerate(lesson["tasks"], start=1):
            tests = [
                {"input": test[0], "expected_output": test[1], "is_hidden": test[2]}
                for test in task["tests"]
            ]
            # None: создать новую задачу; solution в базу не попадает
            db.save_task(None, lesson_id, task["title"], task["statement"], task["starter"], task_order, tests)
