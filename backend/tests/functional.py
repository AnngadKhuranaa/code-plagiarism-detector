"""Behaviour checks for sample solutions: does a program still do the same thing?

Python solutions are imported and their four functions called; C++ solutions are
compiled and run on a command script, and their output compared. Used to prove
that the obfuscator never changes what a program does.
"""

import importlib.util
import io
import shutil
import subprocess
import sys
import tempfile
import uuid
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any
from unittest.mock import patch

RECORDS = [
    ("ann", "maths", 91), ("ann", "physics", 78), ("bo", "maths", 64), ("bo", "physics", 52),
    ("cy", "maths", 38), ("cy", "physics", 47), ("dee", "maths", 88), ("dee", "physics", 95),
    ("eli", "maths", 70), ("eli", "physics", 69),
]  # fmt: skip
EXPECTED_AVERAGES = {"ann": 84.5, "bo": 58.0, "cy": 42.5, "dee": 91.5, "eli": 69.5}
EXPECTED_TOPPERS = {"maths": ("ann", 91), "physics": ("dee", 95)}
GRADE_PROBES = (100, 85, 84.9, 70, 69.9, 55, 54.9, 40, 39.9, 0)

CPP_SCRIPT = (
    "add 30 Dune 1965\nadd 10 Emma 1815\nadd 20 Ulysses 1922\nadd 20 Dup 2000\n"
    "add 5 Beloved 1987\nprint\nfind 20\nfind 99\nbefore 1950\ndel 10\ndel 99\ndel 5\n"
    "add 40 Ivanhoe 1819\nprint\nbefore 1900\ndel 40\ndel 30\ndel 20\nprint\n"
    "before 3000\nadd 1 Solo 2001\nprint\n"
)
CPP_EXPECTED = (
    "5 Beloved (1987)\n10 Emma (1815)\n20 Ulysses (1922)\n30 Dune (1965)\nUlysses\n"
    "not found\n2\n20 Ulysses (1922)\n30 Dune (1965)\n40 Ivanhoe (1819)\n1\n0\n1 Solo (2001)\n"
)
COMPILER = shutil.which("clang++") or shutil.which("g++")


CSV = "\n".join(f"{s},{c},{m}" for s, c, m in RECORDS) + "\n"


def python_behaviour(source: str) -> str:
    """What a solution does: its functions' results and main()'s output, as text.

    Raises if the program fails. Results are normalised (dict order, missing zero
    counts) so that equivalent solutions describe themselves identically.
    """
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"solution_{uuid.uuid4().hex}.py"
        path.write_text(source)
        data = Path(tmp) / "marks.csv"
        data.write_text(CSV)
        spec = importlib.util.spec_from_file_location(path.stem, path)
        assert spec is not None and spec.loader is not None
        module: Any = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
            averages = module.student_averages(RECORDS)
            distribution = {k: 0 for k in "ABCDF"} | dict(module.grade_distribution(averages))
            grades = [module.letter_grade(x) for x in GRADE_PROBES]
            toppers = dict(module.subject_toppers(RECORDS))
            output = io.StringIO()
            with patch.object(sys, "argv", ["prog", str(data)]), redirect_stdout(output):
                module.main()
        finally:
            sys.modules.pop(path.stem, None)
    lines = [line for line in output.getvalue().splitlines() if not line.startswith("Distribution")]
    rounded = sorted((k, round(float(v), 6)) for k, v in averages.items())
    return repr((rounded, sorted(toppers.items()), grades, sorted(distribution.items()), lines))


def python_problem(source: str) -> str | None:
    """None if the solution behaves correctly, else what went wrong."""
    try:
        behaviour = python_behaviour(source)
    except Exception as exc:  # any failure is the finding
        return f"{type(exc).__name__}: {exc}"
    expected = (
        sorted(EXPECTED_AVERAGES.items()),
        sorted(EXPECTED_TOPPERS.items()),
        list("AABBCCDDFF"),
        [("A", 1), ("B", 1), ("C", 2), ("D", 1), ("F", 0)],
    )
    return None if behaviour.startswith(repr(expected)[:-1]) else f"behaviour {behaviour}"


def cpp_problem(source: str) -> str | None:
    """None if the program compiles and prints the expected output."""
    assert COMPILER is not None
    with tempfile.TemporaryDirectory() as tmp:
        path, exe = Path(tmp) / "main.cpp", Path(tmp) / "main"
        path.write_text(source)
        build = subprocess.run(
            [COMPILER, "-std=c++17", "-w", "-o", str(exe), str(path)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if build.returncode:
            return "compile error: " + build.stderr[:400]
        run = subprocess.run(
            [str(exe)], input=CPP_SCRIPT, capture_output=True, text=True, timeout=60
        )
    return None if run.stdout == CPP_EXPECTED else "output:\n" + run.stdout
