"""Pack the three local WebGL experiments into one HTML file using only Python."""
import argparse
from base64 import b64encode
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab"
SCENES = ("burn", "moths", "planet")


def asset(path, mime):
    return f"data:{mime};base64," + b64encode(path.read_bytes()).decode("ascii")


def read(path):
    return (LAB / path).read_text(encoding="utf-8")


def inline(scene):
    doc = read(f"{scene}/index.html")
    src = re.sub(r"^export ", "", read("gl.js"), flags=re.M)
    match = re.search(r'^import \{[^}]+} from "\.\./gl\.js";', doc, re.M)
    if not match:
        raise ValueError(f"Expected the shared lab import in {scene}")
    # Each scene has its own document. Reuse the parent file's font and still
    # through the template so no relative assets are fetched from disk.
    doc = doc[:match.start()] + src + doc[match.end():]
    doc = doc.replace('<link rel="stylesheet" href="../lab.css">', "<style>" + read("lab.css") + "</style>")
    doc = doc.replace(f"../../assets/lab/{scene}-still.webp", "@POSTER@")
    return re.sub(r'  <a href="\.\./\.\./assets/lab/\w+\.webp">[^<]+</a>', "", doc)


def render():
    page = read("index.html").replace("barlow.woff2", asset(LAB / "barlow.woff2", "font/woff2"))
    for key in SCENES:
        poster = asset(ROOT / f"assets/lab/{key}-still.webp", "image/webp")
        page = page.replace(f"../assets/lab/{key}-still.webp", poster)
        page = page.replace(f'href="{key}/"', f'href="#{key}"')
    scenes = json.dumps({key: inline(key) for key in SCENES}, ensure_ascii=False)
    scenes = scenes.replace("<", r"\u003c")
    player = """<div id="stage" hidden>
  <nav aria-label="experiments"><a href="#menu">← after hours</a><span></span></nav>
</div>
<script>
const scenes = __SCENES__;
const stage = document.querySelector("#stage");
const menu = document.querySelector("main");
const back = stage.querySelector("a");
const links = Array.from(document.querySelectorAll("[data-scene]"));
const font = document.querySelector("style").textContent.match(/url\\((data:font[^)]+)\\)/)[1];
let previous;
function choose() {
  stage.querySelector("iframe")?.remove();
  const selected = links.find(a => a.hash === location.hash);
  menu.hidden = !!selected;
  stage.hidden = !selected;
  if (!selected) {
    previous?.focus();
    document.title = "after hours · victor ivanov";
    return;
  }
  previous = selected;
  const frame = document.createElement("iframe");
  frame.title = selected.querySelector("h2").firstChild.textContent.trim();
  stage.querySelector("span").textContent = frame.title;
  document.title = frame.title + " · after hours";
  frame.srcdoc = scenes[selected.dataset.scene].replace("barlow.woff2", font)
    .replaceAll("@POSTER@", selected.querySelector("img").src);
  stage.append(frame);
  back.focus();
}
addEventListener("hashchange", choose);
choose();
</script>
"""
    return page.replace("</html>", player.replace("__SCENES__", scenes) + "</html>")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new .html file")
    target = parser.parse_args().output
    if target.suffix.lower() != ".html":
        parser.error("choose an HTML filename")
    with target.open("x", encoding="utf-8", newline="\n") as out:
        out.write(render())
