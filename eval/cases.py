"""Small hand-written benchmark: (name, code, line numbers that are truly buggy)."""
# ruff: noqa: ISC004 - multi-line code snippets are intentional

CASES = [
    ("shell", "import os\n\ndef run(name):\n    os.system('ping ' + name)\n", {4}),
    ("eval", "def calc(expr):\n    return eval(expr)\n", {2}),
    ("yaml", "import yaml\n\ndef load(s):\n    return yaml.load(s, Loader=yaml.Loader)\n", {4}),
    ("mutable_default", "def add(x, items=[]):\n    items.append(x)\n    return items\n", {1}),
    ("undefined", "def total(prices):\n    return sum(price)\n", {2}),
    ("sql", "def find(db, name):\n"
            "    return db.execute(f\"SELECT * FROM u WHERE name = '{name}'\")\n", {2}),
    ("off_by_one", "def last(items):\n    return items[len(items)]\n", {2}),
    ("zero_division", "def mean(xs):\n    return sum(xs) / len(xs)\n", {2}),
    ("wrong_logic", "def is_adult(age):\n    return age > 18  # 18 counts as adult\n", {2}),
    ("path_traversal", "def read(name):\n    with open('/srv/files/' + name) as f:\n"
                       "        return f.read()\n", {2}),
    ("clean_add", "def add(a: int, b: int) -> int:\n    return a + b\n", set()),
    ("clean_query", "def find(db, name):\n"
                    "    return db.execute('SELECT * FROM u WHERE name = ?', (name,))\n", set()),
    ("clean_subprocess", "import subprocess\n\ndef version():\n"
                         "    return subprocess.run(['git', '--version'], check=True)\n", set()),
]
