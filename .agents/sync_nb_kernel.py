"""Push hackathon-notebook.py cell bodies into the live marimo kernel (code_mode)."""
import re
import marimo._code_mode as cm
from pathlib import Path
from textwrap import dedent

NB = Path("/Users/paramjeetsingh/Downloads/MBTA X Weather/hackathon-notebook.py")
text = NB.read_text()

CELLS = [
    "cell_01_title",
    "cell_02_framing",
    "cell_05_audit",
    "cell_06_cv",
    "cell_07_chart",
    "cell_08_route_widget",
    "cell_09_route_deep",
    "cell_10_trips_widget",
    "cell_11_commuter",
    "cell_12_seasonal",
    "cell_13_meta",
]


def extract_cell(func_name: str) -> str:
    pat = rf"@app\.cell\([^\)]*\)\ndef {re.escape(func_name)}\([^)]*\):\n"
    m = re.search(pat, text)
    if not m:
        raise ValueError(f"Cell function not found: {func_name}")
    start = m.end()
    rest = text[start:]
    m2 = re.search(r"\n@app\.cell\b|\nif __name__ == ", rest)
    body = rest[: m2.start()] if m2 else rest
    body = dedent(body).rstrip()
    body = re.sub(r"\nreturn\s*$", "", body)
    return body


async with cm.get_context(skip_validation=True) as ctx:
    for name in CELLS:
        ctx.edit_cell(name, code=extract_cell(name), hide_code=True)
