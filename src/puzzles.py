# -*- coding: utf-8 -*-
"""
بانک پازل — ۱۳ بازی × زبان × سطح. فقط سمت سرور.
هر پازل: عنوان، خط‌های کد (به ترتیب درست)، و خروجی مورد انتظار.
"""
from __future__ import annotations

import random

# ---------- الگوهای تکراری ----------
def _prog(lang: str, level: int) -> list[dict]:
    """مرتب‌سازی کد — ستون فقرات بازی."""
    pool = {
        ("js", 1): [
            ("جمع یک آرایه", 'const nums = [4, 8, 15, 16, 23, 42];\nlet sum = 0;\nfor (const n of nums) {\n  sum += n;\n}\nconsole.log("Sum:", sum);', "Sum: 108"),
            ("زوج یا فرد", 'const n = 17;\nif (n % 2 === 0) {\n  console.log("even");\n} else {\n  console.log("odd");\n}', "odd"),
            ("مربع اعداد", 'const squares = [];\nfor (let i = 1; i <= 5; i++) {\n  squares.push(i * i);\n}\nconsole.log(squares.join(" "));', "1 4 9 16 25"),
        ],
        ("js", 2): [
            ("فاکتوریل", 'const n = 6;\nlet result = 1;\nfor (let i = 2; i <= n; i++) {\n  result *= i;\n}\nconsole.log(n + "! = " + result);\nconsole.log("Digits:", String(result).length);', "6! = 720\nDigits: 3"),
            ("FizzBuzz", 'for (let i = 1; i <= 15; i++) {\n  if (i % 15 === 0) {\n    console.log("FizzBuzz");\n  } else if (i % 3 === 0) {\n    console.log("Fizz");\n  } else if (i % 5 === 0) {\n    console.log("Buzz");\n  } else {\n    console.log(i);\n  }\n}', "1\n2\nFizz\n4\nBuzz\nFizz\n7\n8\nFizz\nBuzz\n11\nFizz\n13\n14\nFizzBuzz"),
        ],
        ("js", 3): [
            ("فیبوناچی", 'const N = 10;\nconst fib = [0, 1];\nwhile (fib.length < N) {\n  fib.push(fib.at(-1) + fib.at(-2));\n}\nconsole.log(fib.join(", "));', "0, 1, 1, 2, 3, 5, 8, 13, 21, 34"),
            ("بزرگ‌ترین عدد", 'const arr = [3, 41, 12, 9, 74, 15];\nlet best = arr[0];\nfor (const x of arr) {\n  if (x > best) best = x;\n}\nconsole.log("Max:", best);', "Max: 74"),
        ],
        ("py", 1): [
            ("جمع لیست", 'nums = [4, 8, 15, 16, 23, 42]\ntotal = 0\nfor n in nums:\n    total += n\nprint("Sum:", total)', "Sum: 108"),
            ("معکوس رشته", 's = "computer"\nrev = ""\nfor ch in s:\n    rev = ch + rev\nprint(rev)', "retupmoc"),
        ],
        ("py", 2): [
            ("فاکتوریل", 'n = 6\nresult = 1\nfor i in range(2, n + 1):\n    result *= i\nprint(f"{n}! = {result}")\nprint("Digits:", len(str(result)))', "6! = 720\nDigits: 3"),
            ("اعداد اول", 'primes = []\nfor n in range(2, 20):\n    if all(n % d for d in range(2, n)):\n        primes.append(n)\nprint(primes)', "[2, 3, 5, 7, 11, 13, 17, 19]"),
        ],
        ("py", 3): [
            ("فیبوناچی بازگشتی", 'def fib(n):\n    if n < 2:\n        return n\n    return fib(n - 1) + fib(n - 2)\n\nprint([fib(i) for i in range(10)])', "[0, 1, 1, 2, 3, 5, 8, 13, 21, 34]"),
        ],
        ("cpp", 1): [
            ("حلقهٔ جمع", '#include <iostream>\nint main() {\n    int sum = 0;\n    for (int i = 1; i <= 10; i++)\n        sum += i;\n    std::cout << "Sum: " << sum << "\\n";\n    return 0;\n}', "Sum: 55"),
        ],
        ("cpp", 2): [
            ("بررسی زوج", '#include <iostream>\nint main() {\n    int n = 42;\n    if (n % 2 == 0)\n        std::cout << "even" << "\\n";\n    else\n        std::cout << "odd" << "\\n";\n    return 0;\n}', "even"),
        ],
        ("cpp", 3): [
            ("بیشینه در آرایه", '#include <algorithm>\n#include <iostream>\nint main() {\n    int a[] = {5, 2, 9, 1, 7};\n    int m = *std::max_element(a, a + 5);\n    std::cout << "Max: " << m << "\\n";\n    return 0;\n}', "Max: 9"),
        ],
        ("java", 1): [
            ("چاپ اعداد", 'public class Main {\n    public static void main(String[] args) {\n        for (int i = 1; i <= 5; i++)\n            System.out.print(i + " ");\n        System.out.println();\n    }\n}', "1 2 3 4 5"),
        ],
        ("java", 2): [
            ("جمع ارقام", 'public class Main {\n    public static void main(String[] args) {\n        int n = 9875, sum = 0;\n        while (n > 0) {\n            sum += n % 10;\n            n /= 10;\n        }\n        System.out.println("Digit sum: " + sum);\n    }\n}', "Digit sum: 29"),
        ],
        ("java", 3): [
            ("آرایهٔ معکوس", 'import java.util.Arrays;\npublic class Main {\n    public static void main(String[] args) {\n        int[] a = {2, 4, 6, 8};\n        for (int i = 0, j = a.length - 1; i < j; i++, j--) {\n            int t = a[i]; a[i] = a[j]; a[j] = t;\n        }\n        System.out.println(Arrays.toString(a));\n    }\n}', "[8, 6, 4, 2]"),
        ],
    }
    return [{"title": t, "code": c, "output": o} for t, c, o in pool.get((lang, level), pool[("js", 2)])]


# ---------- بازی‌های غیرخطی ----------
def _tree(lang: str, level: int) -> list[dict]:
    return [{
        "title": "پیمایش میان‌ترتیب BST",
        "code": 'root = Node(8)\nroot.left = Node(3)\nroot.right = Node(10)\nroot.left.left = Node(1)\nroot.left.right = Node(6)\nprint(inorder(root))',
        "output": "[1, 3, 6, 8, 10]",
    }]


def _huffman(lang: str, level: int) -> list[dict]:
    return [{
        "title": "کدگذاری هافمن",
        "code": 'freq = {"a": 5, "b": 2, "c": 1}\nheap = build_heap(freq)\nroot = merge_all(heap)\ncodes = build_codes(root)\nprint(sorted(codes.items()))',
        "output": "[('a', '0'), ('b', '11'), ('c', '10')]",
    }]


def _dfa(lang: str, level: int) -> list[dict]:
    return [{
        "title": "DFA زوج بودن تعداد ۱",
        "code": 'state = "even"\nfor ch in input_str:\n    if ch == "1":\n        state = "odd" if state == "even" else "even"\nprint("accepted" if state == "even" else "rejected")',
        "output": "accepted",
    }]


def _paging(lang: str, level: int) -> list[dict]:
    return [{
        "title": "جایگزینی صفحهٔ LRU",
        "code": 'frames = []\nfor page in [1, 2, 3, 1, 4, 5]:\n    if page in frames:\n        frames.remove(page)\n    elif len(frames) == 3:\n        frames.pop(0)\n    frames.append(page)\nprint(frames)',
        "output": "[1, 4, 5]",
    }]


def _knapsack(lang: str, level: int) -> list[dict]:
    return [{
        "title": "کوله‌پشتی ۰/۱",
        "code": 'weights = [2, 3, 4, 5]\nvalues = [3, 4, 5, 6]\ncap = 5\ndp = [0] * (cap + 1)\nfor w, v in zip(weights, values):\n    for c in range(cap, w - 1, -1):\n        dp[c] = max(dp[c], dp[c - w] + v)\nprint(dp[cap])',
        "output": "7",
    }]


def _konigsberg(lang: str, level: int) -> list[dict]:
    return [{
        "title": "پل‌های کونیگزبرگ",
        "code": 'graph = {0: [1, 1], 1: [0, 0, 2], 2: [1, 3], 3: [2]}\nodd = [v for v in graph if len(graph[v]) % 2]\nprint("Eulerian" if not odd else "not Eulerian", odd)',
        "output": "not Eulerian [2, 3]",
    }]


def _schedule(lang: str, level: int) -> list[dict]:
    return [{
        "title": "زمان‌بندی با پایان زودتر",
        "code": 'jobs = [(1, 4), (3, 5), (0, 6), (5, 7), (8, 9)]\njobs.sort(key=lambda j: j[1])\nend = 0\npicked = []\nfor s, e in jobs:\n    if s >= end:\n        picked.append((s, e))\n        end = e\nprint(len(picked), picked)',
        "output": "3 [(1, 4), (5, 7), (8, 9)]",
    }]


def _stack(lang: str, level: int) -> list[dict]:
    return [{
        "title": "تشخیص پرانتزهای متوازن",
        "code": 'stack = []\nfor ch in "(()())":\n    if ch == "(":\n        stack.append(ch)\n    elif stack:\n        stack.pop()\nprint("balanced" if not stack else "unbalanced")',
        "output": "balanced",
    }]


def _sortlive(lang: str, level: int) -> list[dict]:
    return [{
        "title": "مرتب‌سازی درجی گام‌به‌گام",
        "code": 'a = [5, 2, 4, 1]\nfor i in range(1, len(a)):\n    key = a[i]\n    j = i - 1\n    while j >= 0 and a[j] > key:\n        a[j + 1] = a[j]\n        j -= 1\n    a[j + 1] = key\nprint(a)',
        "output": "[1, 2, 4, 5]",
    }]


def _graph(lang: str, level: int) -> list[dict]:
    return [{
        "title": "کوتاه‌ترین مسیر (دایجسترا)",
        "code": 'dist = {v: float("inf") for v in graph}\ndist[start] = 0\nqueue = [(0, start)]\nwhile queue:\n    d, v = heappop(queue)\n    for u, w in graph[v]:\n        if d + w < dist[u]:\n            dist[u] = d + w\n            heappush(queue, (dist[u], u))\nprint(dist)',
        "output": "{'A': 0, 'B': 3, 'C': 4, 'D': 7}",
    }]


def _predict(lang: str, level: int) -> list[dict]:
    code = {
        "py": "nums = [1, 2, 3]\nprint([n * 2 for n in nums])",
        "js": "const nums = [1, 2, 3];\nconsole.log(nums.map(n => n * 2));",
        "java": "int[] nums = {1, 2, 3};\nfor (int i = 0; i < nums.length; i++) nums[i] *= 2;\nSystem.out.println(java.util.Arrays.toString(nums));",
        "cpp": 'int nums[] = {1, 2, 3};\nfor (int &n : nums) n *= 2;\nstd::cout << "[" << nums[0] << ", " << nums[1] << ", " << nums[2] << "]";',
    }
    return [{"title": "حدس خروجی", "code": code[lang], "output": "[2, 4, 6]",
             "choices": ["[1, 2, 3]", "[2, 4, 6]", "[3, 4, 5]", "[1, 4, 9]"]}]


def _flash(lang: str, level: int) -> list[dict]:
    return [{
        "title": "فینال حافظه‌ای",
        "code": 'total = 0\nfor i in range(1, 6):\n    total += i * i\nprint(total)',
        "output": "55",
    }]


def _sort(lang: str, level: int) -> list[dict]:
    return _prog(lang, level)


BUILDERS = {
    "sort": _sort, "predict": _predict, "flash": _flash, "graph": _graph,
    "tree": _tree, "stack": _stack, "paging": _paging, "huffman": _huffman,
    "dfa": _dfa, "sortlive": _sortlive, "knapsack": _knapsack,
    "konigsberg": _konigsberg, "schedule": _schedule,
}

MODE_NAMES = {
    "sort": "مرتب‌سازی کد", "predict": "حدس خروجی", "flash": "فینال حافظه‌ای",
    "graph": "مسیر گمشده", "tree": "ترتیب پیمایش درخت", "stack": "پشته و پرانتزها",
    "paging": "جایگزینی صفحه", "huffman": "رمزگذاری هافمن", "dfa": "ماشین حالت",
    "sortlive": "مرتب‌سازی زنده", "knapsack": "کوله‌پشتی", "konigsberg": "پل‌های کونیگزبرگ",
    "schedule": "زمان‌بندی پردازنده",
}


def get(mode: str, lang: str, level: int, rng: random.Random | None = None) -> dict:
    """یک پازل برای این بازی/زبان/سطح (دقیقاً همان بازی، نه چیز دیگر)."""
    rng = rng or random
    builder = BUILDERS.get(mode)
    if builder is None:
        raise ValueError(f"بازی ناشناخته: {mode}")
    return rng.choice(builder(lang, level))
