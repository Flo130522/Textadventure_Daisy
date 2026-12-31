"""Grafische Desktop-Oberfläche für das Daisy-Textadventure."""

from __future__ import annotations

import ctypes
import sys
import tkinter as tk
from collections import Counter
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

from PIL import Image, ImageOps, ImageTk

from .battle_view import BattleView
from .models import item_definition
from .persistence import (
    DEFAULT_SAVE_FILE,
    MANUAL_SLOTS,
    autosave,
    available_saves,
    load_with_backup,
    save_exists,
    save_slot,
    slot_path,
)
from .story import StoryEngine
from .visuals import ASSET_DIR, COLORS, Cover, Panorama, artwork, configure_styles, portrait
from .world import create_game

if TYPE_CHECKING:
    from .game import Game
    from .models import Attack, Enemy


class DaisyApp(tk.Tk):
    """Hauptfenster mit Titel- und Spielansicht."""

    def __init__(self) -> None:
        super().__init__()
        self.title("Das Abenteuer des Rache-Dackels")
        self.geometry("1180x760")
        self.minsize(980, 680)
        self.configure(bg=COLORS["background"])
        self.game: Game | None = None
        self.active_slot: str | None = None
        self.enemies: list[Enemy] = []
        self.scene_image: ImageTk.PhotoImage | None = None
        self.unsaved_ending = False
        self.save_button: ttk.Button | None = None
        self.input_locked = False
        self.exit_save_failed = False
        self.protocol("WM_DELETE_WINDOW", self.close_game)
        configure_styles(self)
        self.avatar = portrait(self)
        self.iconphoto(True, self.avatar)
        self.bind("<KeyPress>", self._shortcut)
        self.show_title()

    def _shortcut(self, event: tk.Event) -> None:
        if event.widget.winfo_toplevel() != self or self.game is None:
            return
        if not self.actions.winfo_exists() or event.state & 0xC:
            return
        buttons = [b for b in self.actions.winfo_children() if isinstance(b, ttk.Button)]
        if event.keysym == "Escape":
            for button in buttons:
                if button["text"] == "Zurück":
                    button.invoke()
                    break
        elif event.char in "123456789" and event.char:
            index = int(event.char) - 1
            if index < len(buttons):
                buttons[index].invoke()

    def clear(self) -> None:
        for child in self.winfo_children():
            child.destroy()

    def show_title(self) -> None:
        self.game = None
        self.enemies = []
        self.clear()
        Cover(self, self.start_new_game, self.show_load_slots, self.has_saves()).pack(
            fill="both", expand=True
        )

    def start_new_game(self) -> None:
        self.game = create_game()
        self.active_slot = None
        self.show_game()

    @staticmethod
    def has_saves() -> bool:
        return save_exists() or any(
            save_exists(slot_path(slot)) for slot in ("autosave", *MANUAL_SLOTS)
        )

    def show_load_slots(self) -> None:
        """Zeigt valide Saves mit genug Kontext für eine sichere Auswahl."""

        self.clear()
        banner = Panorama(self)
        banner.pack(fill="x")
        banner.update_place("Spielstand laden", "Daisy  /  Abenteuer fortsetzen", False)
        frame = tk.Frame(self, bg=COLORS["background"], padx=80, pady=20)
        frame.pack(fill="both", expand=True)
        saves = {save.slot: save for save in available_saves()}
        for slot in ("autosave", *MANUAL_SLOTS):
            label = "Autosave" if slot == "autosave" else slot.replace("slot-", "Slot ")
            if metadata := saves.get(slot):
                if metadata.from_backup:
                    label += " (Sicherung)"
                if metadata.finished:
                    label += " · Abgeschlossen"
                label += (
                    f" · {metadata.location}, Level {metadata.level}\n"
                    f"{metadata.chapter} · {metadata.modified:%d.%m.%Y %H:%M}"
                )
            elif save_exists(slot_path(slot)):
                label += " · Nicht lesbar (Details anzeigen)"
            else:
                continue
            ttk.Button(
                frame,
                text=label,
                style="Choice.TButton",
                command=lambda selected=slot: self.load_saved_game(slot=selected),
            ).pack(fill="x", pady=5)
        if save_exists():
            ttk.Button(
                frame,
                text="Terminal-Spielstand laden (saved_game.json)",
                style="Quiet.TButton",
                command=lambda: self.load_saved_game(legacy=True),
            ).pack(fill="x", pady=5)
        ttk.Button(frame, text="Zurück", style="Danger.TButton", command=self.show_title).pack(
            pady=(24, 0)
        )

    def load_saved_game(self, *, slot: str | None = None, legacy: bool = False) -> None:
        try:
            path = DEFAULT_SAVE_FILE if legacy else slot_path(slot or "autosave")
            self.game, from_backup = load_with_backup(path)
        except (OSError, TypeError, ValueError, KeyError) as error:
            messagebox.showerror(
                "Spielstand", f"Der Spielstand konnte nicht geladen werden:\n{error}"
            )
            return
        self.active_slot = None if legacy or slot == "autosave" else slot
        self.show_game()
        if from_backup:
            self.log("Spielstand aus der Sicherung (.bak) wiederhergestellt.", "notice")
        elif self.interaction_mode == "world":
            self.log("Willkommen zurück, Daisy. Dein Abenteuer geht weiter.")

    def show_game(self) -> None:
        if self.game is None:
            return
        self.clear()
        self.enemies = []
        self.exit_save_failed = False

        self.unsaved_ending = False
        self.history: list[str] = []
        self.header = Panorama(self)
        self.header.pack(fill="x")
        body = tk.Frame(self, bg=COLORS["background"], padx=18, pady=14)
        body.pack(fill="both", expand=True)
        left = tk.Frame(body, bg=COLORS["panel"], padx=20, pady=12)
        right = tk.Frame(body, bg=COLORS["panel_light"], width=300, padx=16, pady=14)
        right.pack(side="right", fill="y", padx=(14, 0))
        right.pack_propagate(False)
        left.pack(side="left", fill="both", expand=True)

        # Die permanente Navigation reserviert ihren Platz vor den variablen
        # Status- und Inventartexten, damit sie auch bei kleinen Fenstern sichtbar bleibt.
        bottom = tk.Frame(right, bg=COLORS["panel_light"])
        bottom.pack(side="bottom", fill="x")
        ttk.Button(bottom, text="Verlauf", style="Nav.TButton", command=self.show_history).pack(
            side="left", fill="x", expand=True, padx=(0, 6)
        )
        self.save_button = ttk.Button(
            bottom,
            text="Speichern",
            style="Nav.TButton",
            command=self.show_save_actions,
        )
        self.save_button.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(
            bottom,
            text="Zum Titel",
            style="Nav.TButton",
            command=self.return_to_title,
        ).pack(side="left", fill="x", expand=True)

        self.scene_label = tk.Label(
            left,
            bg=COLORS["panel"],
            bd=0,
        )
        # Die Aktionsleiste behält ihren Platz auch bei einem großen Szenenbild.
        self.actions = tk.Frame(left, bg=COLORS["panel"], pady=4)
        self.actions.pack(side="bottom", fill="x")
        self.log_panel = tk.Frame(left, bg=COLORS["panel"])
        self.log_panel.pack(fill="both", expand=True)
        self.story = tk.Text(
            self.log_panel,
            height=1,
            width=1,
            wrap="word",
            bg=COLORS["panel"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            relief="flat",
            font=("Georgia", -18),
            spacing1=2,
            spacing2=4,
            spacing3=4,
            padx=6,
            pady=6,
            state="disabled",
        )
        self.story.tag_configure("story", spacing3=12)
        self.story.tag_configure("notice", foreground=COLORS["gold"])
        self.pack_scrollable(self.story)
        self.story.tag_configure(
            "scene", foreground=COLORS["gold"], font=("Georgia", -23, "bold"), spacing3=12
        )
        self.story.tag_configure("entry", foreground=COLORS["muted"], font=("Segoe UI", -15))
        self.battle_label = BattleView(left)
        self.health_canvas = tk.Canvas(
            right, height=124, bg=COLORS["panel_light"], highlightthickness=0
        )
        self.health_canvas.pack(fill="x", pady=(0, 8))
        self.status = tk.Text(
            right,
            height=1,
            width=1,
            wrap="word",
            bg=COLORS["panel_light"],
            fg=COLORS["text"],
            font=("Segoe UI", -15),
            relief="flat",
            state="disabled",
        )
        self.status.tag_configure(
            "heading",
            foreground=COLORS["gold"],
            font=("Segoe UI", -13, "bold"),
            spacing3=5,
            spacing1=7,
        )
        self.status.tag_configure("inventory", foreground=COLORS["muted"], font=("Segoe UI", -14))
        self.status.tag_configure("warning", foreground="#fa9680")
        self.pack_scrollable(self.status)
        self.refresh()
        self.restore_actions(new_scene=True)

    @staticmethod
    def pack_scrollable(widget: tk.Text) -> None:
        scrollbar = ttk.Scrollbar(widget.master, command=widget.yview)
        scrollbar.pack(side="right", fill="y")
        widget.configure(yscrollcommand=scrollbar.set)
        widget.pack(fill="both", expand=True)

    def refresh(self) -> None:
        if self.game is None:
            return
        player = self.game.player
        state = self.game.story
        self.header.update_place(
            self.game.current_location,
            state.chapter,
            state.current_node
            in {"prologue_morning", "morning_father", "morning_mother", "collectors_arrive"}
            and self.interaction_mode == "story",
        )
        if self.interaction_mode == "battle":
            objective = "Wähle eine Attacke, nutze ein Heilitem oder fliehe."
        elif self.interaction_mode == "story":
            objective = "Wähle unten, wie es weitergeht."
        else:
            objective = self.game.primary_objective()
        self.status.configure(state="normal")
        self.status.delete("1.0", "end")
        self.status.insert("end", "NÄCHSTES ZIEL\n", "heading")
        self.status.insert("end", objective + "\n")
        if poison := player.statuses.get("Vergiftung"):
            self.status.insert("end", f"Vergiftet: noch {poison}× 5 LP\n", "warning")
        self.status.insert("end", "TEAM\n", "heading")
        self.status.insert("end", (", ".join(state.party) or "Daisy allein") + "\n")
        self.status.insert("end", "AUSRÜSTUNG\n", "heading")
        equipment = ", ".join(player.equipment.values()) or "Kein Halsband angelegt"
        self.status.insert("end", equipment + "\n")
        if player.equipment:
            self.status.insert(
                "end",
                f"ANG +{player.equipment_attack_bonus}   VER +{player.equipment_defense_bonus}\n",
                "inventory",
            )
        self.status.insert("end", "INVENTAR\n", "heading")
        items = self.game.inventory_summary(detailed=False)
        self.status.insert(
            "end", f"{len(player.inventory)}/{player.inventory_capacity} Plätze\n", "inventory"
        )
        self.status.insert(
            "end", "\n".join(f"• {line}" for line in items) or "Noch leer", "inventory"
        )
        self.status.yview_moveto(0)
        self.status.configure(state="disabled")
        self._draw_stats()

    def _draw_stats(self) -> None:
        player = self.game.player
        canvas = self.health_canvas
        canvas.delete("all")
        canvas.create_image(28, 29, image=self.avatar)
        canvas.create_text(
            66, 16, anchor="w", text="Daisy", font=("Georgia", -23, "bold"), fill=COLORS["text"]
        )
        canvas.create_text(
            66,
            42,
            anchor="w",
            text=f"Level {player.level}   ·   {sum(player.defeated_enemies.values())} Siege",
            font=("Segoe UI", -14, "bold"),
            fill=COLORS["gold"],
        )
        for y, label, value, maximum, tint in [
            (
                69,
                "Lebenspunkte",
                player.health,
                player.max_health,
                "#ee8772" if player.health / player.max_health <= 0.3 else COLORS["health"],
            ),
            (103, "Erfahrung", player.experience, player.experience_for_next_level, COLORS["gold"]),
        ]:
            canvas.create_text(
                1, y, anchor="w", text=label, font=("Segoe UI", -13), fill=COLORS["muted"]
            )
            canvas.create_text(
                249,
                y,
                anchor="e",
                text=f"{value} / {maximum}",
                font=("Segoe UI", -13, "bold"),
                fill=tint,
            )
            canvas.create_line(3, y + 14, 247, y + 14, width=5, fill="#314654", capstyle="round")
            if value:
                canvas.create_line(
                    3,
                    y + 14,
                    3 + 244 * (value / maximum),
                    y + 14,
                    width=5,
                    fill=tint,
                    capstyle="round",
                )

    def log(self, message: str, tag: str = "entry") -> None:
        self.history.append(message.strip())
        self.story.configure(state="normal")
        if tag == "scene":
            self.story.delete("1.0", "end")
        self.story.insert("end", message.strip() + "\n", tag)
        self.story.configure(state="disabled")
        if tag == "notice":
            self.story.see("end")
        elif tag == "entry":
            self.after_idle(self._scroll_to_latest)
        elif tag == "scene":
            self.story.yview_moveto(0)

    def _scroll_to_latest(self) -> None:
        if self.story.winfo_exists() and self.interaction_mode != "story":
            self.story.see("end")

    def show_history(self) -> None:
        popup = tk.Toplevel(self)
        popup.title("Verlauf seit Spielbeginn oder Laden")
        popup.geometry("720x520")
        popup.bind("<Escape>", lambda _event: popup.destroy())
        log = tk.Text(
            popup,
            bg=COLORS["panel"],
            fg=COLORS["text"],
            padx=20,
            pady=20,
            font=("Georgia", -17),
            wrap="word",
            borderwidth=0,
        )
        self.pack_scrollable(log)
        log.insert("end", "\n\n".join(self.history))
        log.configure(state="disabled")
        log.see("end")
        popup.focus_set()

    def set_actions(
        self,
        actions: list[tuple[str, Callable[[], None], str]],
        *,
        vertical: bool = False,
    ) -> None:
        for child in self.actions.winfo_children():
            child.destroy()
        columns = 1 if vertical else 3
        for col in range(3):
            self.actions.grid_columnconfigure(
                col, weight=int(col < columns), uniform="action" if col < columns else ""
            )
        for index, (text, command, style) in enumerate(actions):
            # Die Ziffern entsprechen der Reihenfolge im Aktionsbereich.
            key = "Esc" if text == "Zurück" else str(index + 1)
            button = ttk.Button(
                self.actions,
                text=text,
                command=lambda callback=command: self.invoke_action(callback),
                style=style,
            )
            button.grid(row=index // columns, column=index % columns, sticky="nsew", padx=3, pady=3)
            if vertical:
                badge = tk.Label(
                    button,
                    text=key,
                    bg=COLORS["panel"],
                    fg=COLORS["gold"],
                    padx=6,
                    font=("Segoe UI", -13, "bold"),
                    cursor="hand2",
                )
                badge.place(relx=1.0, x=-10, rely=0.5, anchor="e")
                badge.bind("<Button-1>", lambda _, action=button: action.invoke())

    def invoke_action(self, command: Callable[[], None]) -> None:
        """Ignoriert doppelte Klicks, solange die erste Aktion den Zustand wechselt."""

        if self.input_locked:
            return
        self.input_locked = True
        try:
            command()
        finally:
            self.after_idle(self._unlock_input)

    def _unlock_input(self) -> None:
        self.input_locked = False

    @property
    def interaction_mode(self) -> str:
        if self.game is None:
            return "title"
        return self.game.phase(in_battle=bool(self.enemies))

    def restore_actions(self, *, new_scene: bool = False) -> None:
        """Kehrt nach Untermenüs zum tatsächlichen Spielzustand zurück."""
        mode = self.interaction_mode
        self.set_save_enabled(mode in {"world", "story"})
        if mode == "defeat":
            self.show_defeat_actions()
        elif mode == "finished":
            if new_scene:
                self.log("Daisys Abenteuer ist abgeschlossen.")
            self.set_actions([("Zum Titel", self.return_to_title, "Daisy.TButton")])
        elif mode == "battle":
            self.show_attack_actions()
        elif mode == "story":
            self.show_story_node(new_scene=new_scene)
        elif mode == "world":
            self.show_main_actions()

    def allow_mode(self, *modes: str) -> bool:
        if self.interaction_mode in modes:
            return True
        self.restore_actions()
        return False

    def show_main_actions(self) -> None:
        if not self.allow_mode("world"):
            return
        self.show_story_image(None)
        actions = [
            ("Erkunden", self.explore, "Daisy.TButton"),
            ("Reisen", self.show_travel_actions, "Quiet.TButton"),
            ("Heilen", self.show_healing_actions, "Quiet.TButton"),
            ("Inventar", self.show_inventory, "Quiet.TButton"),
            ("Quests", self.show_quests, "Quiet.TButton"),
            ("Team", self.show_team, "Quiet.TButton"),
            ("Ausrüstung", self.show_equipment_actions, "Quiet.TButton"),
        ]
        if self.game.available_quest_turn_ins():
            actions.append(("Quest abgeben", self.show_quest_turn_ins, "Daisy.TButton"))
        if self.game.location.dungeon_name and self.game.location.encounters:
            actions.append(("Dungeon", self.enter_dungeon, "Danger.TButton"))
        if self.game.location.safe_haven:
            actions.extend(
                [
                    ("Rasten & speichern", self.rest, "Quiet.TButton"),
                    ("Inventar ausmisten", self.show_discard_actions, "Quiet.TButton"),
                ]
            )
        self.set_actions(actions)

    def show_quests(self) -> None:
        if not self.allow_mode("world"):
            return
        quests = self.game.quest_summary()
        self.log("QUESTBUCH\n" + ("\n".join(quests) if quests else "Noch keine Quests."))
        self.show_main_actions()

    def show_inventory(self) -> None:
        if not self.allow_mode("world"):
            return
        items = self.game.inventory_summary()
        self.log("INVENTAR\n" + ("\n".join(items) if items else "Noch leer."))
        self.show_main_actions()

    def show_team(self) -> None:
        if not self.allow_mode("world"):
            return
        members = self.game.party_summary()
        details = "\n\n".join(members) if members else "Daisy reist allein."
        self.log("TEAM & FREUNDSCHAFT\n" + details)
        self.show_main_actions()

    def show_quest_turn_ins(self) -> None:
        if not self.allow_mode("world"):
            return
        actions = []
        for quest_id, quest in self.game.available_quest_turn_ins():
            owned = self.game.player.inventory.count(quest.objective_target or "")
            remaining = quest.target - quest.progress
            actions.append(
                (
                    f"{quest.objective_target} übergeben ({owned}/{remaining})",
                    lambda selected=quest_id: self.turn_in_quest(selected),
                    "Daisy.TButton",
                )
            )
        actions.append(("Zurück", self.show_main_actions, "Danger.TButton"))
        self.set_actions(actions, vertical=True)

    def turn_in_quest(self, quest_id: str) -> None:
        if not self.allow_mode("world"):
            return
        for message in self.game.submit_quest(quest_id):
            self.log(message)
        self.resume_after_action()

    def show_equipment_actions(self) -> None:
        if not self.allow_mode("world"):
            return
        equipment = [
            item
            for item in dict.fromkeys(self.game.player.inventory)
            if item_definition(item).kind == "equipment"
        ]
        if not equipment:
            self.log("Daisy besitzt noch keine Ausrüstung.")
            self.show_main_actions()
            return
        actions = []
        for item in equipment:
            definition = item_definition(item)
            marker = " ✓" if item in self.game.player.equipment.values() else ""
            label = (
                f"{item}{marker} (ANG +{definition.attack_bonus}, VER +{definition.defense_bonus})"
            )
            actions.append(
                (label, lambda selected=item: self.equip_item(selected), "Quiet.TButton")
            )
        actions.append(("Zurück", self.show_main_actions, "Danger.TButton"))
        self.set_actions(actions, vertical=True)

    def equip_item(self, item: str) -> None:
        if not self.allow_mode("world"):
            return
        definition = item_definition(item)
        previous = self.game.player.equipment.get(definition.slot or "")
        if self.game.player.equip(item):
            if previous and previous != item:
                self.log(f"Daisy wechselt {previous} gegen {item}.")
            else:
                self.log(f"Daisy legt {item} an.")
        else:
            self.log(f"{item} kann nicht angelegt werden.")
        self.refresh()
        self.show_equipment_actions()

    def show_healing_actions(self, *, battle: bool = False) -> None:
        if not self.allow_mode("battle" if battle else "world"):
            return
        consumables = self.game.available_consumables()
        if not consumables:
            self.log("Daisy besitzt kein verwendbares Heilitem.")
            self.show_attack_actions() if battle else self.show_main_actions()
            return
        actions = [
            (
                f"{item} (+{item_definition(item).healing} LP)",
                lambda selected=item: self.use_consumable(selected, battle=battle),
                "Quiet.TButton",
            )
            for item in consumables
        ]
        back = self.show_attack_actions if battle else self.show_main_actions
        actions.append(("Zurück", back, "Danger.TButton"))
        self.set_actions(actions, vertical=True)

    def use_consumable(self, item: str, *, battle: bool = False) -> None:
        if not self.allow_mode("battle" if battle else "world"):
            return
        healed = self.game.player.use_consumable(item)
        self.log(f"{item}: Daisy heilt {healed} LP." if healed else "Heilung nicht nötig.")
        self.refresh()
        if battle and healed:
            self.enemy_turn()
        elif battle:
            self.show_attack_actions()
        else:
            self.show_main_actions()

    def show_story_node(self, *, new_scene: bool = True) -> None:
        if not self.allow_mode("story"):
            return
        engine = StoryEngine(self.game)
        if new_scene:
            node = engine.current
            self.show_story_image(node.image)
            self.log(node.title, "scene")
            for paragraph in node.text:
                self.log(paragraph, "story")
            self.story.yview_moveto(0)
        self.set_actions(
            [
                (
                    choice.label,
                    lambda choice_id=choice.id: self.choose_story(choice_id),
                    "Choice.TButton",
                )
                for choice in engine.available_choices
            ],
            vertical=True,
        )

    def show_story_image(self, filename: str | None) -> None:
        """Blendet ein optionales, vom Storyknoten referenziertes Szenenbild ein."""

        self.scene_label.pack_forget()
        self.scene_image = None
        if not filename:
            return
        path = ASSET_DIR / filename
        if not path.exists():
            self.log(f"Szenenbild fehlt: {filename}")
            return
        self.update_idletasks()
        available_width = max(1, self.story.winfo_width())
        available_height = max(115, int((self.winfo_height() - 400) * 0.46))
        self.scene_image = ImageTk.PhotoImage(
            ImageOps.contain(
                artwork(path), (available_width, available_height), Image.Resampling.LANCZOS
            ),
            master=self,
        )
        self.scene_label.configure(image=self.scene_image, cursor="hand2")
        self.scene_label.bind("<Button-1>", lambda _event: self.enlarge_story_image(path))
        self.scene_label.pack(fill="x", before=self.log_panel, pady=(0, 12))

    def enlarge_story_image(self, path: Path) -> None:
        """Öffnet ein Szenenbild möglichst groß, ohne es abzuschneiden."""

        popup = tk.Toplevel(self)
        popup.title("Szenenbild – zum Schließen anklicken")
        popup.configure(bg=COLORS["background"])
        size = (int(self.winfo_screenwidth() * 0.9), int(self.winfo_screenheight() * 0.85))
        popup.scene_image = ImageTk.PhotoImage(ImageOps.contain(artwork(path), size), master=popup)
        popup.bind("<Escape>", lambda _event: popup.destroy())
        label = tk.Label(
            popup,
            image=popup.scene_image,
            bg=COLORS["background"],
            cursor="hand2",
        )
        label.pack()
        label.bind("<Button-1>", lambda _event: popup.destroy())

    def choose_story(self, choice_id: str) -> None:
        if not self.allow_mode("story"):
            return
        result = self.game.choose_story(choice_id)
        for message in result.messages:
            self.log(message)
        self.resume_after_action(result.enemy)

    def explore(self) -> None:
        if not self.allow_mode("world"):
            return
        self.log(f"{self.game.location.name}\n{self.game.location.description}")
        result = self.game.explore()
        for message in result.messages:
            self.log(message)
        self.resume_after_action(result.enemy)

    def resume_after_action(self, enemy: Enemy | None = None) -> None:
        """Sichert die neue Szene oder den Stand direkt vor einem festen Kampf."""

        saved = self.autosave_safely()
        self.unsaved_ending = self.game.finished and not saved
        if not saved:
            messagebox.showwarning(
                "Autosave", "Automatisches Speichern fehlgeschlagen. Details im Verlauf."
            )
        if enemy is not None:
            self.start_battle(enemy)
        else:
            self.refresh()
            self.restore_actions(new_scene=True)

    def show_travel_actions(self) -> None:
        if not self.allow_mode("world"):
            return
        actions = [
            (name, lambda destination=name: self.travel(destination), "Quiet.TButton")
            for name in self.game.location.connections
        ]
        actions.append(("Zurück", self.show_main_actions, "Danger.TButton"))
        self.set_actions(actions)

    def travel(self, destination: str) -> None:
        if not self.allow_mode("world"):
            return
        reason = self.game.travel_block_reason(destination)
        if reason:
            self.log(reason)
            self.show_main_actions()
            return
        enemies = self.game.start_journey(destination)
        self.log(destination, "scene")
        self.log(self.game.location.description, "story")
        if self.interaction_mode == "story":
            self.resume_after_action()
        elif enemies:
            self.log("Auf dem Weg lauert Daisy eine Gegnergruppe auf.")
            self.start_battle(enemies)
        else:
            self.refresh()
            self.restore_actions()

    def enter_dungeon(self) -> None:
        if not self.allow_mode("world"):
            return
        enemies = self.game.create_encounter_group(dungeon=True)
        if not enemies or not self.game.location.dungeon_name:
            self.log("An diesem Ort gibt es keinen zugänglichen Dungeon.")
            self.show_main_actions()
            return
        self.log(f"Daisy betritt: {self.game.location.dungeon_name}")
        self.start_battle(enemies)

    def rest(self) -> None:
        if not self.allow_mode("world"):
            return
        healed = self.game.rest()
        if healed is None:
            self.log("Daisy kann hier nicht sicher rasten.")
            return
        saved = self.autosave_safely()
        self.log(f"Daisy ruht sich aus und heilt {healed} LP.")
        if saved:
            self.log("Der Autosave wurde aktualisiert.")
        self.refresh()

    def show_discard_actions(self, page: int = 0) -> None:
        if not self.allow_mode("world"):
            return
        if not self.game.location.safe_haven:
            self.show_main_actions()
            return
        stacks = [
            item
            for item in Counter(self.game.player.inventory)
            if not self.game.discard_block_reason(item)
        ]
        if not stacks:
            self.log("Daisy hat keine ablegbaren Gegenstände.")
            self.show_main_actions()
            return
        page_size = 6
        start = page * page_size
        actions = [
            (
                f"{item} ({self.game.player.inventory.count(item)}×)",
                lambda selected=item: self.discard_stack(selected),
                "Danger.TButton",
            )
            for item in stacks[start : start + page_size]
        ]
        if page:
            actions.append(
                ("Vorige Seite", lambda: self.show_discard_actions(page - 1), "Quiet.TButton")
            )
        if start + page_size < len(stacks):
            actions.append(
                ("Nächste Seite", lambda: self.show_discard_actions(page + 1), "Quiet.TButton")
            )
        actions.append(("Zurück", self.show_main_actions, "Quiet.TButton"))
        self.set_actions(actions, vertical=True)

    def discard_stack(self, item: str) -> None:
        if not self.allow_mode("world"):
            return
        amount = self.game.discard_inventory_stack(item)
        self.log(f"{amount}× {item} zurückgelassen.")
        self.refresh()
        self.show_discard_actions()

    def show_save_actions(self) -> None:
        if not self.allow_mode("world", "story"):
            return
        metadata = {save.slot: save for save in available_saves()}
        actions = []
        for slot in MANUAL_SLOTS:
            saved = metadata.get(slot)
            label = slot.replace("slot-", "Slot ")
            if saved:
                label += f" überschreiben ({saved.location}, Level {saved.level})"
                if saved.from_backup:
                    label += " · Sicherung"
            elif save_exists(slot_path(slot)):
                label += " überschreiben (nicht lesbar)"
            actions.append(
                (label, lambda selected=slot: self.save_to_slot(selected), "Quiet.TButton")
            )
        actions.append(("Zurück", self.restore_actions, "Danger.TButton"))
        self.set_actions(actions, vertical=True)

    def save_to_slot(self, slot: str) -> None:
        if not self.allow_mode("world", "story"):
            return
        if save_exists(slot_path(slot)) and not messagebox.askyesno(
            "Spielstand überschreiben", "Diesen Spielstand wirklich überschreiben?"
        ):
            self.restore_actions()
            return
        try:
            save_slot(self.game, slot)
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror("Spielstand", f"Speichern fehlgeschlagen:\n{error}")
            self.restore_actions()
            return
        self.active_slot = slot
        self.log(f"{slot.replace('slot-', 'Slot ')} gespeichert.", "notice")
        self.restore_actions()

    def autosave_safely(self) -> bool:
        # Eine Niederlage darf den letzten fortsetzbaren Autosave nicht ersetzen.
        if self.interaction_mode in {"title", "battle", "defeat"}:
            return False
        try:
            autosave(self.game)
        except (OSError, ValueError, TypeError) as error:
            self.log(f"Autosave fehlgeschlagen: {error}")
            return False
        self.exit_save_failed = False
        self.unsaved_ending = False
        return True

    def prepare_exit(self) -> bool:
        if self.interaction_mode in {"title", "defeat"} or (
            self.interaction_mode == "finished" and not self.unsaved_ending
        ):
            return True
        if self.enemies:
            if not messagebox.askyesno(
                "Kampf verlassen",
                "Zurückziehen und speichern?\nDer laufende Kampf wird durch einen Rückzug beendet.",
            ):
                return False
            self.flee()
        if not self.autosave_safely():
            self.restore_actions()
            if self.exit_save_failed:
                return messagebox.askyesno(
                    "Speichern erneut fehlgeschlagen",
                    "Wirklich ohne Autosave verlassen? Ungesicherter Fortschritt geht verloren.",
                    default="no",
                )
            self.exit_save_failed = True
            messagebox.showerror(
                "Spielstand",
                "Autosave fehlgeschlagen. Beim nächsten "
                "Versuch kannst du das Abenteuer auch ohne Autosave verlassen.",
            )
            return False
        return True

    def return_to_title(self) -> None:
        if self.prepare_exit():
            self.show_title()

    def close_game(self) -> None:
        if self.prepare_exit():
            self.destroy()

    def start_battle(self, enemies: Enemy | list[Enemy]) -> None:
        self.enemies = enemies if isinstance(enemies, list) else [enemies]
        self.set_save_enabled(False)
        self.refresh()
        heading = self.enemies[0].name if len(self.enemies) == 1 else f"{len(self.enemies)} Gegner"
        self.log(f"Kampf gegen {heading}", "scene")
        self.battle_label.pack(fill="x", before=self.log_panel, pady=(8, 0))
        self.refresh_battle_status()
        self.show_attack_actions()

    def set_save_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        if self.save_button is not None and self.save_button.winfo_exists():
            self.save_button.configure(state=state)

    def refresh_battle_status(self) -> None:
        if not self.enemies:
            self.battle_label.pack_forget()
            return
        self.battle_label.show(self.enemies)

    def attack_label(self, attack: Attack) -> str:
        effect = (
            f"{attack.effect_chance:.0%} {attack.effect}" if attack.effect else "Direkter Treffer"
        )
        return f"{attack.name}\n{self.game.attack_preview(attack)}\n{effect}"

    def show_attack_actions(self) -> None:
        if not self.allow_mode("battle"):
            return
        actions = [
            (
                self.attack_label(attack),
                lambda selected=attack: self.show_target_actions(selected),
                "Attack.TButton",
            )
            for attack in self.game.player.attacks
        ]
        actions.extend(
            [
                ("Heilitem", lambda: self.show_healing_actions(battle=True), "Quiet.TButton"),
                ("Fliehen", self.flee, "Danger.TButton"),
            ]
        )
        self.set_actions(actions)

    def show_target_actions(self, attack: Attack) -> None:
        if not self.allow_mode("battle"):
            return
        if attack not in self.game.player.attacks:
            return
        if len(self.enemies) == 1:
            self.perform_attack(attack, self.enemies[0])
            return
        actions = [
            (
                f"Ziel {index}  ·  {enemy.health} LP",
                lambda target=enemy: self.perform_attack(attack, target),
                "Danger.TButton",
            )
            for index, enemy in enumerate(self.enemies, 1)
        ]
        actions.append(("Zurück", self.show_attack_actions, "Quiet.TButton"))
        self.set_actions(actions)

    def perform_attack(self, attack: Attack, enemy: Enemy) -> None:
        if not self.allow_mode("battle"):
            return
        if attack not in self.game.player.attacks:
            return
        if enemy not in self.enemies:
            return
        damage = self.game.attack(enemy, attack=attack)
        self.log(f"{attack.name} gegen {enemy.name}: {damage} Schaden.")
        self.refresh_battle_status()
        if not self.game.player.is_alive:
            self.refresh()
            self.show_defeat_actions()
            self.log("Die Vergiftung war zu stark. Daisy wurde besiegt.")
            return
        if not enemy.is_alive:
            for message in self.game.complete_victory(enemy):
                self.log(message)
            self.enemies.remove(enemy)
        if not self.enemies:
            self.finish_battle()
            return
        self.enemy_turn()

    def enemy_turn(self) -> None:
        if not self.allow_mode("battle"):
            return
        for enemy in self.enemies:
            _result, message = self.game.resolve_enemy_action(enemy)
            self.log(message)
            if not self.game.player.is_alive:
                break
        self.refresh()
        self.refresh_battle_status()
        if not self.game.player.is_alive:
            self.show_defeat_actions()
            self.log("Daisy wurde besiegt. Das Abenteuer ist noch nicht vorbei.")
        else:
            self.show_attack_actions()

    def finish_battle(self) -> None:
        if self.game is None or self.enemies:
            return
        self.refresh_battle_status()
        self.game.activate_story_for_location()
        self.resume_after_action()

    def flee(self) -> None:
        if not self.allow_mode("battle"):
            return
        self.log("Daisy zieht sich zurück.")
        self.enemies = []
        self.refresh_battle_status()
        self.refresh()
        self.restore_actions()

    def show_defeat_actions(self) -> None:
        self.set_actions(
            [
                ("Spielstand laden", self.show_load_slots, "Daisy.TButton"),
                ("Neues Spiel", self.start_new_game, "Danger.TButton"),
                ("Zum Titel", self.return_to_title, "Quiet.TButton"),
            ],
            vertical=True,
        )


def main() -> None:
    """Startet die grafische Oberfläche."""

    _enable_dpi_awareness()
    DaisyApp().mainloop()


def _enable_dpi_awareness() -> None:
    """Verhindert unscharfe Windows-Skalierung auf hochauflösenden Displays."""

    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        with suppress(AttributeError, OSError):
            ctypes.windll.user32.SetProcessDPIAware()


if __name__ == "__main__":
    main()
