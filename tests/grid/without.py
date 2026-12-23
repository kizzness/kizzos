"""Prints Main.qml without one of the new blocks. Usage: without.py Main.qml PART"""
import pathlib, re, sys

PARTS = {"card": 'title: "Look"', "grid": "visible: root.looksOpen\n                    columns", "wallpaper": "id: wallpaperToo", "light": "id: light\n",
         "buttons": 'text: root.looksOpen ? "Close the list"'}
text = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
at = text.index(PARTS[sys.argv[2]])
lines, line = text.split("\n"), text[:at].count("\n")
opens = {"card": "Card {", "grid": "GridLayout {", "wallpaper": "Tick {", "light": "Tick {", "buttons": "Flow {"}[sys.argv[2]]
start = next(i for i in range(line, -1, -1) if lines[i].strip() == opens)
indent = re.match(" *", lines[start])[0]
end = next(i for i in range(start + 1, len(lines)) if lines[i] == indent + "}")
print("\n".join(lines[:start] + lines[end + 1:]), end="")
