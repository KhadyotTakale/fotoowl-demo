"""Make a local page that shows every ceremony test photo with its label, to check them by eye.

Run: uv run --project backend python scripts/label_page.py
Then open data/eval/ceremony/labels.html, correct what is wrong and copy the corrections.
"""

import csv
from html import escape
from itertools import groupby

from download_test_photos import LIST, PHOTOS

CHOICES = ["haldi", "mehndi", "shaadi", "reception", "bidaai", "leave out"]
PAGE = """<!doctype html><meta charset="utf-8"><title>Check the labels</title>
<style>
body{{font:16px/1.4 system-ui;background:#f5f5f5;color:#15130f;margin:32px}}
ul{{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:18px;padding:0}}
li{{list-style:none;background:#fffdf8;border-radius:16px;padding:10px}}
img{{width:100%;height:210px;object-fit:contain}} small{{display:block;color:#5a5753;height:3em;
overflow:hidden}} select{{font:inherit;width:100%}} .changed{{outline:3px solid #fdbf36}}
#bar{{position:sticky;top:0;background:#fffdf8;padding:14px 18px;border-radius:16px;z-index:1}}
textarea{{width:100%;height:4em}}
</style>
<div id="bar"><b>{count} photos.</b> Change a label only if it is wrong. Then copy this text:
<textarea id="out" readonly placeholder="No corrections yet"></textarea></div>{groups}
<script>
document.addEventListener("change", (event) => {{
  const box = event.target;
  box.parentElement.classList.toggle("changed", box.value !== box.dataset.was);
  document.getElementById("out").value = [...document.querySelectorAll(".changed select")]
    .map((item) => `${{item.name}}: ${{item.value}}`).join("\\n");
}});
</script>"""


def card(row: dict[str, str]) -> str:
    options = "".join(
        f"<option{' selected' if name == row['ceremony'] else ''}>{name}</option>"
        for name in CHOICES
    )
    return (
        f'<li><img loading="lazy" src="{row["file"]}" alt=""><small>{row["file"]} '
        f"{escape(row['title'])}<br>{escape(row['author'])}, {escape(row['licence'])}</small>"
        f'<select name="{row["file"]}" data-was="{row["ceremony"]}">{options}</select></li>'
    )


def main() -> None:
    with LIST.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    groups = "".join(
        f"<h2>{name}</h2><ul>{''.join(card(row) for row in some)}</ul>"
        for name, some in groupby(rows, key=lambda row: row["ceremony"])
    )
    page = PHOTOS / "labels.html"
    page.write_text(PAGE.format(count=len(rows), groups=groups), encoding="utf-8")
    print(f"Open {page}")


if __name__ == "__main__":
    main()
