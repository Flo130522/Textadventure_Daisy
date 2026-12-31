"""Gestaltung der Desktop-Version. Die mitgelieferten Bilder bleiben unverändert."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from tkinter import ttk

from PIL import Image, ImageDraw, ImageOps, ImageTk

ASSET_DIR = Path(__file__).parent / "assets"
COLORS = {
    "background": "#08121a",
    "panel": "#101e28",
    "panel_light": "#152735",
    "text": "#f5ebd7",
    "muted": "#a9bdc6",
    "gold": "#f0bf74",
    "gold_active": "#ffda99",
    "danger": "#843f38",
    "health": "#6dc4a5",
}
TITLE_IMAGE = ASSET_DIR / "daisy-title.png"


def configure_styles(root: tk.Tk) -> None:
    style = ttk.Style(root)
    style.theme_use("clam")
    for name, normal, hover, ink, size, padding in [
        ("Daisy", COLORS["gold"], COLORS["gold_active"], "#1b1712", 15, 10),
        ("Quiet", "#203747", "#2c4b60", COLORS["text"], 14, 9),
        ("Danger", "#553139", "#753e41", COLORS["text"], 14, 9),
        ("Cover", COLORS["gold"], COLORS["gold_active"], "#1b1712", 17, 14),
        ("CoverQuiet", "#182d3e", "#294458", COLORS["text"], 16, 13),
        ("Nav", "#203747", "#2c4b60", COLORS["text"], 13, 9),
        ("Attack", "#294458", "#38566c", COLORS["text"], 14, 8),
        ("Choice", "#1c3342", "#2b4959", COLORS["text"], 16, 11),
    ]:
        key = name + ".TButton"
        style.configure(
            key,
            background=normal,
            foreground=ink,
            borderwidth=0,
            padding=(4 if name == "Nav" else 12, padding),
            width=1 if name == "Nav" else -1,
            font=("Segoe UI", -size, "bold"),
            anchor="w" if name == "Choice" else "center",
            focuscolor=ink,
        )
        style.map(
            key,
            background=[("disabled", "#16242e"), ("active", hover)],
            foreground=[("disabled", "#8195a3")],
        )
    style.configure(
        "Vertical.TScrollbar",
        troughcolor=COLORS["panel"],
        background="#375366",
        arrowcolor=COLORS["muted"],
        borderwidth=0,
        arrowsize=11,
        lightcolor="#375366",
        darkcolor="#375366",
        bordercolor=COLORS["panel"],
    )
    style.map("Vertical.TScrollbar", background=[("active", "#56768b")])


@lru_cache(maxsize=7)
def artwork(path: Path) -> Image.Image:
    with Image.open(path) as source:
        return source.convert("RGB")


def portrait(root: tk.Misc) -> ImageTk.PhotoImage:
    """Rundes Porträt aus dem Titelmotiv für die Werteanzeige und das Fenstersymbol."""
    tile = artwork(TITLE_IMAGE).crop((337, 298, 703, 664)).resize((216, 216))
    mask = Image.new("L", tile.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 215, 215), fill=255)
    tile.putalpha(mask)
    ImageDraw.Draw(tile).ellipse((0, 0, 215, 215), outline=COLORS["gold"], width=5)
    return ImageTk.PhotoImage(tile.resize((54, 54), Image.Resampling.LANCZOS), master=root)


def shaded(image: Image.Image, width: int, height: int, *, cover: bool) -> Image.Image:
    """Passt die Illustration ans Fenster an und hinterlegt den Text mit einem Verlauf."""
    picture = ImageOps.fit(image, (width, height), centering=(0.27 if cover else 0.66, 0.48))
    mask = Image.new("L", (256, 1))
    for x in range(256):
        opacity = min(1.0, max(0.0, (x - 90) / 86 if cover else (158 - x) / 100))
        mask.putpixel((x, 0), int(218 * opacity * opacity * (3 - 2 * opacity)))
    picture.paste(COLORS["background"], (0, 0, width, height), mask.resize((width, height)))
    return picture


class Illustration(tk.Canvas):
    """Zeichnet nach dem Vergrößern nur die jeweils letzte Fenstergröße."""

    def __init__(self, parent: tk.Misc, *, height: int) -> None:
        super().__init__(
            parent, height=height, width=1, highlightthickness=0, bg=COLORS["background"]
        )
        self.photo: ImageTk.PhotoImage | None = None
        self.pending: str | None = None
        self.bind("<Configure>", self._resize)

    def _resize(self, event: tk.Event) -> None:
        if self.pending:
            self.after_cancel(self.pending)
        self.pending = self.after(45 if self.photo else 0, self.draw)

    def destroy(self) -> None:
        if self.pending:
            self.after_cancel(self.pending)
        super().destroy()

    def draw(self) -> None:
        self.pending = None
        w, h = self.winfo_width(), self.winfo_height()
        if w > 1 and h > 1:
            self.paint(w, h)

    def paint(self, width: int, height: int) -> None:
        raise NotImplementedError

    def background(self, image: Image.Image) -> None:
        self.delete("art")
        self.photo = ImageTk.PhotoImage(image, master=self)
        self.create_image(0, 0, anchor="nw", image=self.photo, tags="art")
        self.tag_lower("art")


class Cover(Illustration):
    def __init__(self, parent: tk.Misc, new: Callable, load: Callable, has_saves: bool) -> None:
        super().__init__(parent, height=1)
        self.buttons = []
        for label, style, command in [
            ("Neues Abenteuer", "Cover", new),
            ("Spielstand laden", "CoverQuiet", load),
        ]:
            button = ttk.Button(self, text=label, style=style + ".TButton", command=command)
            if command == load and not has_saves:
                button.state(["disabled"])
            self.buttons.append(self.create_window(0, 0, window=button))

    def paint(self, width: int, height: int) -> None:
        self.background(shaded(artwork(TITLE_IMAGE), width, height, cover=True))
        x = int(width * 0.735)
        y = int(height * 0.45)
        scale = min(1.4, width / 1180, height / 760)
        gold = COLORS["gold"]
        for direction in [-1, 1]:
            self.create_line(
                x + direction * 22,
                y - 133 * scale,
                x + direction * 133 * scale,
                y - 133 * scale,
                fill="#94704a",
                tags="art",
            )
        for size in [11, 5]:
            top = y - 133 * scale
            self.create_polygon(
                x,
                top - size,
                x + size * 0.68,
                top,
                x,
                top + size,
                x - size * 0.68,
                top,
                fill=gold if size == 5 else "",
                outline=gold,
                tags="art",
            )
        for offset, text, family, size, weight, tint in [
            (-92, "DAS ABENTEUER DES RACHE-DACKELS", "Segoe UI", 15, "bold", gold),
            (-17, "DAISY", "Georgia", 98, "normal", COLORS["text"]),
            (57, "gegen Hubertus Snickers", "Georgia", 25, "italic", COLORS["text"]),
        ]:
            self.create_text(
                x,
                y + offset * scale,
                text=text,
                fill=tint,
                tags="art",
                font=(family, -round(size * scale), weight),
            )
        for index, item in enumerate(self.buttons):
            self.coords(item, x, y + 132 * scale + index * 66)
            self.itemconfigure(item, width=round(300 * scale))


def region(location: str, peaceful: bool) -> int:
    if peaceful:
        return 0
    if location in {"Water-City", "Bootswacht", "Wolkenstadt", "Wolkenbaumhaus"}:
        return 2
    if location in {"Feuerreich", "Schlosstor", "Thronsaal"}:
        return 3
    return 1


class Panorama(Illustration):
    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, height=145)
        self.details = ("", "", 0)

    def update_place(self, location: str, chapter: str, peaceful: bool) -> None:
        details = (location, chapter, region(location, peaceful))
        if self.details != details:
            self.details = details
            if not self.pending:
                self.draw()

    def paint(self, width: int, height: int) -> None:
        location, chapter, index = self.details
        sheet = artwork(ASSET_DIR / "regions.png")
        band = sheet.height / 4
        crop = sheet.crop((0, round(index * band) + 3, sheet.width, round((index + 1) * band) - 3))
        self.background(shaded(crop, width, height, cover=False))
        self.create_line(
            40, height / 2 - 24, 70, height / 2 - 24, fill=COLORS["gold"], width=2, tags="art"
        )
        self.create_text(
            82,
            height / 2 - 24,
            anchor="w",
            text=chapter.upper(),
            fill=COLORS["gold"],
            font=("Segoe UI", -14, "bold"),
            tags="art",
        )
        self.create_text(
            38,
            height / 2 + 15,
            anchor="w",
            text=location,
            fill=COLORS["text"],
            font=("Georgia", -37),
            tags="art",
        )
        self.create_line(0, height - 1, width, height - 1, fill="#855f36", tags="art")
