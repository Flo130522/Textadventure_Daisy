"""Interaktiver Spielablauf."""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

from .combat import EnemyTurn
from .combat import enemy_turn as resolve_enemy_turn
from .models import Attack, Character, Enemy, Location, item_definition
from .story import QuestState, StoryEngine, StoryState, campaign_guidance

Input = Callable[[str], str]
Output = Callable[[str], None]


def _valid_selection(answer: str, count: int) -> bool:
    # isdigit() akzeptiert auch Hochzahlen, die int() nicht verarbeiten kann.
    return answer.isdecimal() and len(answer) <= len(str(count)) and 1 <= int(answer) <= count


@dataclass(frozen=True)
class ActionResult:
    """Meldungen und gegebenenfalls der direkt anschließende Ortskampf."""

    messages: list[str]
    enemy: Enemy | None = None


@dataclass
class Game:
    """Aktueller Zustand einer Spielrunde."""

    player: Character
    locations: dict[str, Location]
    current_location: str
    finished: bool = False
    story: StoryState = field(default_factory=StoryState)

    @property
    def location(self) -> Location:
        return self.locations[self.current_location]

    @property
    def over(self) -> bool:
        return self.finished or not self.player.is_alive

    def phase(self, *, in_battle: bool = False) -> str:
        """Die Oberfläche hält nur die vorübergehende Kampfgruppe."""
        if not self.player.is_alive:
            return "defeat"
        if self.finished:
            return "finished"
        if in_battle:
            return "battle"
        return "world" if self.story.complete else "story"

    def choose_story(self, choice_id: str) -> ActionResult:
        engine = StoryEngine(self)
        node = engine.current
        messages = engine.choose(choice_id)
        choice = next(choice for choice in node.choices if choice.id == choice_id)
        enemy = self.location.enemy
        if choice.starts_battle and enemy and enemy.is_alive:
            return ActionResult(messages, enemy)
        return ActionResult(messages)

    def start_journey(self, destination: str, rng: random.Random | None = None) -> list[Enemy]:
        """Am Ziel haben Storyszenen Vorrang vor Zufallsbegegnungen."""
        if self.phase() != "world" or not self.travel(destination):
            return []
        if (
            not self.activate_story_for_location()
            and self.location.encounters
            and (rng or random).random() < 0.25
        ):
            return self.create_encounter_group(rng)
        return []

    def explore(self) -> ActionResult:
        if self.phase() != "world":
            return ActionResult([])
        first_visit = not self.location.visited
        self.location.visited = True
        found = self.collect_items()
        messages = []
        if found:
            messages.append("Gefunden: " + ", ".join(found))
        elif first_visit:
            messages.append("Daisy untersucht jeden Winkel, findet aber nichts.")
        else:
            messages.append("Daisy findet nichts Neues.")
        if self.location.items:
            messages.append("Inventar voll. Weitere Funde bleiben hier liegen.")
        messages.extend(self.update_location_quests())
        if self.activate_story_for_location():
            return ActionResult(messages)
        enemy = self.location.enemy
        return ActionResult(messages, enemy if enemy and enemy.is_alive else None)

    def submit_quest(self, quest_id: str) -> list[str]:
        if self.phase() != "world":
            return []
        messages = self.turn_in_quest(quest_id)
        quest = self.story.quests.get(quest_id)
        if quest and quest.completed:
            self.activate_story_for_location()
        return messages

    def travel(self, destination: str) -> bool:
        if self.travel_block_reason(destination):
            return False
        self.current_location = destination
        return True

    def travel_block_reason(self, destination: str) -> str | None:
        if self.over:
            return "Das Abenteuer ist beendet."
        if destination not in self.location.connections:
            return "Dieses Ziel ist von hier aus nicht erreichbar."
        target = self.locations[destination]
        if self.player.level < target.required_level:
            return f"Benötigtes Level: {target.required_level}"
        missing = set(target.required_flags) - self.story.flags
        if missing:
            return target.locked_reason or "Der Weg ist noch verborgen. Folge zuerst dem Hauptziel."
        return None

    def collect_items(self) -> list[str]:
        if self.over:
            return []
        found: list[str] = []
        remaining: list[str] = []
        for item in self.location.items:
            if self.player.add_item(item):
                found.append(item)
            else:
                remaining.append(item)
        self.location.items = remaining
        return found

    def _damage_bounds(self, attack: Attack) -> tuple[int, int]:
        spread = 5 if attack.name == "Sprung" else 3
        base = (
            self.player.attack_power
            + attack.power
            + self._team_attack_bonus()
            + self.player.equipment_attack_bonus
        )
        return base - spread, base + spread

    def attack_preview(self, attack: Attack) -> str:
        """Schaden vor gegnerischer Verteidigung und verbleibenden LP."""
        low, high = self._damage_bounds(attack)
        return f"{max(1, low)}–{max(1, high)} Schaden"

    def attack(
        self,
        enemy: Enemy,
        rng: random.Random | None = None,
        attack: Attack | None = None,
    ) -> int:
        if self.over or not enemy.is_alive:
            return 0
        generator = rng or random
        selected_attack = attack or self.player.attacks[0]
        self._apply_player_status_tick()
        if not self.player.is_alive:
            return 0
        low, high = self._damage_bounds(selected_attack)
        damage = max(1, generator.randint(low, high))
        if enemy.statuses.pop("Verteidigung", 0):
            damage = max(1, damage // 2)
        dealt = enemy.take_damage(damage)
        if selected_attack.effect and generator.random() < selected_attack.effect_chance:
            enemy.statuses[selected_attack.effect] = selected_attack.effect_duration
        return dealt

    def enemy_attack(self, enemy: Enemy, rng: random.Random | None = None) -> int:
        return self.enemy_turn(enemy, rng).damage

    def enemy_turn(self, enemy: Enemy, rng: random.Random | None = None) -> EnemyTurn:
        if self.over:
            return EnemyTurn("inactive")
        return resolve_enemy_turn(
            self.player,
            enemy,
            self._team_defense_bonus() + self.player.equipment_defense_bonus,
            rng,
        )

    def resolve_enemy_action(
        self, enemy: Enemy, rng: random.Random | None = None
    ) -> tuple[EnemyTurn, str]:
        """Gemeinsame Gegneraktion samt Text für CLI und GUI."""

        result = self.enemy_turn(enemy, rng)
        messages = {
            "inactive": f"{enemy.name} kann nicht handeln.",
            "paralyzed": f"{enemy.name} ist gelähmt und setzt aus.",
            "defend": f"{enemy.name} geht in Verteidigung.",
            "prepare": f"{enemy.name} bereitet einen starken Angriff vor!",
            "heal": f"{enemy.name} regeneriert {result.healing} LP.",
            "strong": f"{enemy.name} entfesselt den starken Angriff: {result.damage} Schaden.",
            "attack": f"{enemy.name} verursacht {result.damage} Schaden.",
        }
        return result, messages[result.action]

    def _apply_player_status_tick(self) -> None:
        if self.player.statuses.get("Vergiftung", 0) > 0:
            self.player.take_damage(5)
            self.player.statuses["Vergiftung"] -= 1
            if self.player.statuses["Vergiftung"] <= 0:
                del self.player.statuses["Vergiftung"]

    def _team_attack_bonus(self) -> int:
        bonus = 0
        if "Leika" in self.story.party:
            bonus += 2 + self.story.friendship_level("Leika")
        if "Leo" in self.story.party:
            bonus += 2 + self.story.friendship_level("Leo")
        return bonus

    def _team_defense_bonus(self) -> int:
        bonus = 0
        if "Bruno" in self.story.party:
            bonus += 2 + self.story.friendship_level("Bruno")
        if "Jack" in self.story.party:
            bonus += 1 + self.story.friendship_level("Jack")
        return bonus

    def complete_victory(self, enemy: Enemy) -> list[str]:
        """Verarbeitet Belohnungen und gibt passende Meldungen zurück."""

        if self.over or enemy.is_alive or enemy.victory_processed:
            return []
        if self.pacified(enemy):
            return []
        enemy.victory_processed = True
        messages = [f"{enemy.name} wurde besiegt!"]
        self.story.flags.add(f"defeated:{enemy.name}")
        self.player.record_victory(enemy.name)
        levels = self.player.gain_experience(enemy.experience_reward)
        messages.append(f"Daisy erhält {enemy.experience_reward} EP.")
        if levels:
            messages.append(f"Levelaufstieg! Daisy ist jetzt Level {self.player.level}.")
        if enemy.reward:
            if self.player.add_item(enemy.reward):
                messages.append(f"Daisy erhält: {enemy.reward}")
            else:
                self.location.items.append(enemy.reward)
                messages.append(f"Inventar voll – {enemy.reward} liegt am Ort bereit.")
        messages.extend(self.process_quest_event("defeat_enemy", enemy.name))
        if "Jack" in self.story.party and self.player.is_alive:
            healing = 10 + self.story.friendship_level("Jack") * 5
            healed = self.player.heal(healing)
            if healed:
                messages.append(f"Jack versorgt das Team und heilt Daisy um {healed} LP.")
        return messages

    def advance_quest(self, quest_id: str, amount: int = 1, *, complete: bool = False) -> list[str]:
        """Aktualisiert eine Quest und vergibt ihre Belohnung genau einmal."""

        quest = self.story.quests.get(quest_id)
        if self.over or quest is None or quest.completed:
            return []
        completed = quest.advance(quest.target if complete else amount)
        if not completed:
            return []

        messages = [f"Quest abgeschlossen: {quest.title}"]
        if quest.completion_text:
            messages.append(quest.completion_text)
        if not quest.rewards_claimed:
            levels = self.player.gain_experience(quest.reward_experience)
            if quest.reward_experience:
                messages.append(f"Questbelohnung: {quest.reward_experience} EP.")
            if levels:
                messages.append(f"Levelaufstieg! Daisy ist jetzt Level {self.player.level}.")
            for item in quest.reward_items:
                if self.player.add_item(item):
                    messages.append(f"Questbelohnung: {item}")
                else:
                    self.location.items.append(item)
                    messages.append(f"Inventar voll – Questbelohnung {item} liegt am Ort bereit.")
            quest.rewards_claimed = True
        return messages

    def pacified(self, enemy: Enemy) -> bool:
        return enemy.name == "Willy" and "freed_willy" in self.story.flags

    def victory_recorded(self, enemy: Enemy) -> bool:
        """Beleg für einen festen Gegner. Null LP allein können auch Befreiung bedeuten."""
        return (
            f"defeated:{enemy.name}" in self.story.flags
            or self.player.defeated_enemies.get(enemy.name, 0) > 0
            or (enemy.victory_processed and not enemy.is_alive)
        )

    def reconcile_completed_objectives(self) -> list[str]:
        """Einmalige Ziele nachtragen, ohne Kampfsiege oder Beute erneut zu vergeben."""
        if self.over:
            return []
        fixed = [loc for loc in self.locations.values() if loc.enemy]
        counts = Counter(loc.enemy.name for loc in fixed)
        repeatable = {
            template.name for loc in self.locations.values() for template in loc.encounters
        }
        defeated = {}
        for location in fixed:
            enemy = location.enemy
            if counts[enemy.name] != 1 or enemy.name in repeatable:
                continue
            if not self.pacified(enemy) and self.victory_recorded(enemy):
                self.story.flags.add(f"defeated:{enemy.name}")
                enemy.health = 0
                enemy.victory_processed = True
                defeated[enemy.name] = location.name

        messages = []
        for quest_id, quest in self.story.quests.items():
            if quest.completed or quest.target != 1:
                continue
            target = quest.objective_target
            if quest.objective_type == "defeat_enemy":
                place = defeated.get(target)
            elif quest.objective_type == "visit_location":
                location = self.locations.get(target)
                place = target if location and location.visited else None
            else:
                continue
            if place and (not quest.objective_location or quest.objective_location == place):
                messages.extend(self.advance_quest(quest_id, complete=True))
        return messages

    def process_quest_event(
        self, objective_type: str, target: str, *, selected_quest: str | None = None
    ) -> list[str]:
        """Wendet ein Gameplay-Ereignis auf passende aktive Quests an."""

        if self.over:
            return []
        messages: list[str] = []
        for quest_id, quest in self.story.quests.items():
            if selected_quest is not None and quest_id != selected_quest:
                continue
            if quest.completed or quest.objective_type != objective_type:
                continue
            target_matches = quest.objective_target == target
            if objective_type == "defeat_enemy" and quest.objective_target:
                target_matches = target_matches or target.startswith(
                    f"{quest.objective_target} (Level "
                )
            if not target_matches:
                continue
            if quest.objective_location and quest.objective_location != self.current_location:
                continue

            amount = 1
            if objective_type == "deliver_item":
                amount = min(
                    self.player.inventory.count(target),
                    quest.target - quest.progress,
                )
                if amount <= 0:
                    continue
                for _ in range(amount):
                    self.player.inventory.remove(target)
                messages.append(f"Abgegeben: {amount}× {target}")
            messages.extend(self.advance_quest(quest_id, amount))
        return messages

    def quest_summary(self) -> list[str]:
        labels = {"main": "Hauptquest", "side": "Nebenquest", "personal": "Persönlich"}
        status_labels = {"active": "Aktiv", "completed": "Abgeschlossen"}
        summaries = []
        quests = sorted(
            self.story.quests.values(),
            key=lambda quest: (
                quest.completed,
                {"main": 0, "personal": 1, "side": 2}.get(quest.kind, 3),
                quest.title,
            ),
        )
        for quest in quests:
            heading = (
                f"[{labels.get(quest.kind, quest.kind)}] {quest.title}: "
                f"{quest.progress}/{quest.target} – {status_labels.get(quest.status, quest.status)}"
            )
            objective = None if quest.completed else self._quest_objective_text(quest)
            detail = "Abgeschlossen." if quest.completed else objective or quest.description
            summaries.append(f"{heading}\n{detail}")
        return summaries

    def primary_objective(self) -> str:
        """Kurzes nächstes Ziel für die ständig sichtbare Statusanzeige."""

        if not self.player.is_alive:
            return "Daisy wurde besiegt."
        if self.finished:
            return "Das Abenteuer ist abgeschlossen."
        turn_ins = self.available_quest_turn_ins()
        if turn_ins:
            _quest_id, quest = turn_ins[0]
            return f"„Quest abgeben“: {quest.objective_target} für „{quest.title}“ übergeben."
        herbs = self.story.quests.get("gather_herbs_for_jack")
        if herbs and not herbs.completed:
            missing = herbs.target - herbs.progress
            in_bag = self.player.inventory.count("Heilkraut")
            if in_bag >= missing:
                return "Bringe die Heilkräuter zu Jack in die Rettungs-Hundehütte."
            return (
                f"Noch {missing - in_bag}× Heilkraut für Jack. "
                "Erkunde die Heilkräuterhöhle bei Hundewacht."
            )
        guidance = next(
            (item for item in campaign_guidance() if item.matches(self)),
            None,
        )
        if guidance:
            if (
                guidance.destination == self.current_location
                and self.location.enemy
                and self.location.enemy.is_alive
            ):
                return f"„Erkunden“ wählen, um {self.location.enemy.name} herauszufordern."
            return guidance.text
        active = [quest for quest in self.story.quests.values() if not quest.completed]
        if not active:
            return "Erkunde die Welt und folge Daisys Geschichte."
        quest = min(
            active,
            key=lambda item: ({"main": 0, "personal": 1, "side": 2}.get(item.kind, 3), item.title),
        )
        objective = self._quest_objective_text(quest) or quest.description
        if objective.startswith("Ziel: "):
            objective = objective.removeprefix("Ziel: ")
        return f"{quest.title}: {objective}"

    def inventory_summary(self, *, detailed: bool = True) -> list[str]:
        kind_labels = {
            "consumable": "Verbrauch",
            "equipment": "Ausrüstung",
            "quest": "Questitem",
            "misc": "Beute",
        }
        summaries = []
        items = Counter(self.player.inventory).items()
        ordered_items = sorted(
            items,
            key=lambda entry: (
                {"quest": 0, "equipment": 1, "consumable": 2, "misc": 3}.get(
                    item_definition(entry[0]).kind, 4
                ),
                entry[0] not in self.player.equipment.values(),
                entry[0],
            ),
        )
        for item, amount in ordered_items:
            definition = item_definition(item)
            equipped = " – angelegt" if item in self.player.equipment.values() else ""
            summary = (
                f"{amount}× {item} [{kind_labels.get(definition.kind, definition.kind)}]{equipped}"
            )
            if detailed:
                summary += f": {definition.description}"
            summaries.append(summary)
        return summaries

    def party_summary(self) -> list[str]:
        """Erklärt Freundschaft, Perks und die tatsächlich aktiven Team-Boni."""

        summaries = []
        for character in self.story.party:
            level = self.story.friendship_level(character)
            points = self.story.friendship.get(character, 0)
            perks = ", ".join(self.story.friendship_perks(character)) or "Noch kein Perk"
            bonus = {
                "Leika": f"Angriff +{2 + level}",
                "Leo": f"Angriff +{2 + level}",
                "Bruno": f"Verteidigung +{2 + level}",
                "Jack": (f"Verteidigung +{1 + level}; heilt nach Siegen {10 + level * 5} LP"),
            }.get(character, "Kein aktiver Kampfbonus")
            summaries.append(
                f"{character} – Freundschaft {points} Punkte / Stufe {level}\n"
                f"Perks: {perks}\nBonus: {bonus}"
            )
        return summaries

    def available_consumables(self) -> list[str]:
        return [
            item
            for item in dict.fromkeys(self.player.inventory)
            if item_definition(item).kind == "consumable" and item_definition(item).healing > 0
        ]

    @staticmethod
    def _quest_objective_text(quest: QuestState) -> str | None:
        if quest.objective_type == "visit_location":
            return f"Ziel: {quest.objective_target} besuchen."
        if quest.objective_type == "defeat_enemy":
            return f"Ziel: {quest.objective_target} besiegen."
        if quest.objective_type == "deliver_item":
            destination = f" nach {quest.objective_location}" if quest.objective_location else ""
            remaining = max(0, quest.target - quest.progress)
            return f"Ziel: {remaining}× {quest.objective_target}{destination} bringen."
        return None

    def update_location_quests(self) -> list[str]:
        """Aktualisiert Storyquests für den gegenwärtigen Ort."""

        return self.process_quest_event("visit_location", self.current_location)

    def available_quest_turn_ins(self) -> list[tuple[str, QuestState]]:
        return [
            (quest_id, quest)
            for quest_id, quest in self.story.quests.items()
            if not quest.completed
            and quest.objective_type == "deliver_item"
            and quest.objective_target in self.player.inventory
            and (not quest.objective_location or quest.objective_location == self.current_location)
        ]

    def turn_in_quest(self, quest_id: str) -> list[str]:
        quest = self.story.quests.get(quest_id)
        if not quest or (quest_id, quest) not in self.available_quest_turn_ins():
            return ["Diese Quest kann hier gerade nicht abgegeben werden."]
        return self.process_quest_event(
            "deliver_item", quest.objective_target or "", selected_quest=quest_id
        )

    def activate_story_for_location(self) -> bool:
        return StoryEngine(self).activate_location_trigger()

    def create_encounter(
        self,
        rng: random.Random | None = None,
        *,
        dungeon: bool = False,
    ) -> Enemy | None:
        """Erzeugt eine zum Spielerlevel passende Begegnung am aktuellen Ort."""

        if self.over or not self.location.encounters:
            return None
        generator = rng or random
        template = generator.choice(self.location.encounters)
        enemy = template.create_enemy(self.player.level, generator)
        if dungeon and self.location.dungeon_loot:
            enemy.reward = generator.choice(self.location.dungeon_loot)
        return enemy

    def create_encounter_group(
        self,
        rng: random.Random | None = None,
        *,
        dungeon: bool = False,
    ) -> list[Enemy]:
        """Erzeugt eine Gegnergruppe passend zur Größe von Daisys Team."""

        if self.over or not self.location.encounters:
            return []
        generator = rng or random
        team_size = 1 + len(self.story.party)
        enemy_count = generator.randint(1, team_size)
        enemies = [self.create_encounter(generator) for _ in range(enemy_count)]
        group = [enemy for enemy in enemies if enemy is not None]
        # Daisy hat nur eine Aktion pro Runde. Ab drei Gegnern wachsen die
        # gemeinsamen LP und die Angriffsstärke langsamer als die Gruppengröße.
        if len(group) > 2:
            # Freiwillige Dungeons bleiben gefährlicher als Reiseüberfälle.
            weight = 5 if dungeon else 4
            factor = weight / (weight + len(group) - 2)
            for enemy in group:
                enemy.health = enemy.max_health = max(1, round(enemy.health * factor))
                enemy.attack_power = round(enemy.attack_power * factor)
        if dungeon and group and self.location.dungeon_loot:
            generator.choice(group).reward = generator.choice(self.location.dungeon_loot)
        return group

    def rest(self) -> int | None:
        """Heilt Daisy an einem sicheren Rastplatz vollständig."""

        if self.over or not self.location.safe_haven:
            return None
        healed = self.player.heal(self.player.max_health)
        self.player.statuses.clear()
        return healed

    def discard_inventory_stack(self, item: str) -> int:
        """Entfernt einen vollständigen Gegenstandsstapel."""

        if self.discard_block_reason(item):
            return 0
        amount = self.player.inventory.count(item)
        self.player.inventory = [
            inventory_item for inventory_item in self.player.inventory if inventory_item != item
        ]
        return amount

    def discard_block_reason(self, item: str) -> str | None:
        if self.over:
            return "Das Abenteuer ist beendet."
        if not self.location.safe_haven:
            return "Das Inventar lässt sich nur an einem sicheren Ort ausmisten."
        if item in self.player.equipment.values():
            return "Ausgerüstete Gegenstände können nicht abgelegt werden."
        if item_definition(item).kind == "quest":
            return "Questgegenstände können nicht abgelegt werden."
        return None

    def run(self, input_fn: Input = input, output: Output = print) -> None:
        output("Das Abenteuer des Rache-Dackels")
        output("Daisy gegen Hubertus Snickers\n")

        if self.phase() == "story":
            self._run_story(input_fn, output)

        while self.phase() == "world":
            self._show_location(output)
            output(
                "\n1. Erkunden  2. Reisen  3. Inventar  4. Status  "
                "5. Speichern  6. Beenden  7. Dungeon  8. Rasten  9. Ausmisten"
                "  10. Ausrüstung  11. Team  12. Quest abgeben"
            )
            choice = input_fn("> ").strip()

            if choice == "1":
                self._explore(input_fn, output)
            elif choice == "2":
                self._travel_menu(input_fn, output)
            elif choice == "3":
                self._inventory_menu(input_fn, output)
            elif choice == "4":
                self._show_stats(output)
            elif choice == "5":
                self._save_safely(output)
            elif choice == "6":
                output("Daisy setzt ihr Abenteuer später fort.")
                return
            elif choice == "7":
                self._dungeon(input_fn, output)
            elif choice == "8":
                self._rest(output)
            elif choice == "9":
                self._discard_menu(input_fn, output)
            elif choice == "10":
                self._equipment_menu(input_fn, output)
            elif choice == "11":
                for member in self.party_summary():
                    output(member)
            elif choice == "12":
                self._quest_turn_in_menu(input_fn, output)
            else:
                output("Bitte wähle eine der angezeigten Nummern.")

        if self.finished:
            output("Das Abenteuer ist abgeschlossen.")
        elif not self.player.is_alive:
            output("\nDaisy wurde besiegt. Doch ein Rache-Dackel gibt niemals endgültig auf!")

    def _run_story(self, input_fn: Input, output: Output) -> None:
        engine = StoryEngine(self)
        while self.phase() == "story":
            node = engine.current
            choices = engine.available_choices
            if not choices:
                raise RuntimeError(f"Storyknoten ohne verfügbare Entscheidung: {node.id}")
            output(f"\n=== {node.title} ===")
            for paragraph in node.text:
                output(paragraph)
            for number, choice in enumerate(choices, start=1):
                output(f"{number}. {choice.label}")

            answer = input_fn("> ").strip()
            if not _valid_selection(answer, len(choices)):
                output("Bitte wähle eine der angezeigten Nummern.")
                continue
            selected = choices[int(answer) - 1]
            result = self.choose_story(selected.id)
            for message in result.messages:
                output(message)
            if result.enemy:
                self._battle(result.enemy, input_fn, output)

    def _show_location(self, output: Output) -> None:
        output(f"\n=== {self.location.name} ===")
        output(self.location.description)
        output(f"Ziel: {self.primary_objective()}")
        output(f"Gesundheit: {self.player.health}/{self.player.max_health}")

    def _show_stats(self, output: Output) -> None:
        victories = sum(self.player.defeated_enemies.values())
        visited = sum(location.visited for location in self.locations.values())
        output(f"\nLevel: {self.player.level}")
        output(f"EP: {self.player.experience}/{self.player.experience_for_next_level}")
        output(f"Besiegte Gegner: {victories}")
        output(f"Erkundete Orte: {visited}/{len(self.locations)}")
        if self.player.defeated_enemies:
            details = ", ".join(
                f"{name}: {count}" for name, count in self.player.defeated_enemies.items()
            )
            output(details)
        if self.story.quests:
            output("Quests:")
            for quest in self.quest_summary():
                output(quest)

    def _explore(self, input_fn: Input, output: Output) -> None:
        result = self.explore()
        for message in result.messages:
            output(message)
        if result.enemy:
            self._battle(result.enemy, input_fn, output)
        elif self.phase() == "story":
            self._run_story(input_fn, output)

    def _travel_menu(self, input_fn: Input, output: Output) -> None:
        connections = self.location.connections
        for number, name in enumerate(connections, start=1):
            output(f"{number}. {name}")
        choice = input_fn("Wohin? ").strip()
        if not _valid_selection(choice, len(connections)):
            output("Dieses Reiseziel gibt es nicht.")
            return
        destination = connections[int(choice) - 1]
        reason = self.travel_block_reason(destination)
        if reason:
            output(reason)
            return
        enemies = self.start_journey(destination)
        if self.phase() == "story":
            self._run_story(input_fn, output)
        elif enemies:
            output("Auf dem Weg lauert Daisy eine Gegnergruppe auf.")
            self._battle_group(enemies, input_fn, output)

    def _dungeon(self, input_fn: Input, output: Output) -> None:
        enemies = self.create_encounter_group(dungeon=True)
        if not enemies or not self.location.dungeon_name:
            output("An diesem Ort gibt es keinen zugänglichen Dungeon.")
            return
        output(f"Daisy betritt: {self.location.dungeon_name}")
        self._battle_group(enemies, input_fn, output)

    def _rest(self, output: Output) -> None:
        healed = self.rest()
        if healed is None:
            output("Daisy kann nur in einem sicheren Baumhaus rasten.")
            return
        output(f"Daisy ruht sich aus und heilt {healed} LP.")
        self._save_safely(output)

    def _save_safely(self, output: Output) -> bool:
        from .persistence import save_game

        try:
            save_game(self)
        except (OSError, TypeError, ValueError) as error:
            output(f"Speichern fehlgeschlagen: {error}")
            return False
        output("Spielstand gespeichert.")
        return True

    def _discard_menu(self, input_fn: Input, output: Output) -> None:
        if not self.location.safe_haven:
            output("Das Inventar lässt sich nur an einem sicheren Baumhaus ausmisten.")
            return
        stacks = [
            item for item in Counter(self.player.inventory) if not self.discard_block_reason(item)
        ]
        if not stacks:
            output("Daisy hat keine ablegbaren Gegenstände.")
            return
        for number, item in enumerate(stacks, start=1):
            output(f"{number}. {item} ({self.player.inventory.count(item)}×)")
        choice = input_fn("Welchen Stapel zurücklassen? ").strip()
        if not _valid_selection(choice, len(stacks)):
            output("Dieser Stapel existiert nicht.")
            return
        item = stacks[int(choice) - 1]
        amount = self.discard_inventory_stack(item)
        output(f"{amount}× {item} zurückgelassen.")

    def _inventory_menu(self, input_fn: Input, output: Output) -> None:
        if not self.player.inventory:
            output("Daisys Inventar ist leer.")
            return
        output(f"Inventar ({len(self.player.inventory)}/{self.player.inventory_capacity}):")
        for summary in self.inventory_summary():
            output(summary)
        if self.player.health < self.player.max_health and self.available_consumables():
            item = self._choose_consumable(input_fn, output, allow_cancel=True)
            if item:
                healed = self.player.use_consumable(item)
                output(f"{item}: Daisy erhält {healed} Gesundheit zurück.")

    def _choose_consumable(
        self,
        input_fn: Input,
        output: Output,
        *,
        allow_cancel: bool = False,
    ) -> str | None:
        consumables = self.available_consumables()
        if not consumables:
            output("Daisy besitzt kein verwendbares Heilitem.")
            return None
        for number, item in enumerate(consumables, start=1):
            output(f"{number}. {item} – heilt {item_definition(item).healing} LP")
        prompt = "Heilitem (Enter zum Abbrechen): " if allow_cancel else "Heilitem: "
        choice = input_fn(prompt).strip()
        if allow_cancel and not choice:
            return None
        if not _valid_selection(choice, len(consumables)):
            output("Dieses Heilitem existiert nicht.")
            return None
        return consumables[int(choice) - 1]

    def _equipment_menu(self, input_fn: Input, output: Output) -> None:
        equipment = [
            item
            for item in dict.fromkeys(self.player.inventory)
            if item_definition(item).kind == "equipment"
        ]
        if not equipment:
            output("Daisy besitzt noch keine Ausrüstung.")
            return
        for number, item in enumerate(equipment, start=1):
            definition = item_definition(item)
            marker = " (angelegt)" if item in self.player.equipment.values() else ""
            output(
                f"{number}. {item}{marker} – Angriff +{definition.attack_bonus}, "
                f"Verteidigung +{definition.defense_bonus}"
            )
        choice = input_fn("Welche Ausrüstung anlegen? ").strip()
        if not _valid_selection(choice, len(equipment)):
            output("Diese Ausrüstung existiert nicht.")
            return
        item = equipment[int(choice) - 1]
        definition = item_definition(item)
        previous = self.player.equipment.get(definition.slot or "")
        self.player.equip(item)
        if previous and previous != item:
            output(f"Daisy wechselt {previous} gegen {item}.")
        else:
            output(f"Daisy legt {item} an.")

    def _quest_turn_in_menu(self, input_fn: Input, output: Output) -> None:
        turn_ins = self.available_quest_turn_ins()
        if not turn_ins:
            output("Hier kann gerade keine Quest abgegeben werden.")
            return
        for number, (_quest_id, quest) in enumerate(turn_ins, start=1):
            output(f"{number}. {quest.title} – {quest.objective_target} übergeben")
        choice = input_fn("Welche Quest abgeben? ").strip()
        if not _valid_selection(choice, len(turn_ins)):
            output("Diese Quest kann nicht abgegeben werden.")
            return
        quest_id, _quest = turn_ins[int(choice) - 1]
        for message in self.submit_quest(quest_id):
            output(message)
        if self.phase() == "story":
            self._run_story(input_fn, output)

    def _choose_attack(self, input_fn: Input, output: Output) -> Attack | None:
        for number, attack in enumerate(self.player.attacks, start=1):
            output(
                f"{number}. {attack.name} – {self.attack_preview(attack)} · {attack.description}"
            )
        choice = input_fn("Attacke: ").strip()
        if not _valid_selection(choice, len(self.player.attacks)):
            output("Unbekannte Attacke.")
            return None
        return self.player.attacks[int(choice) - 1]

    @staticmethod
    def _health_bar(enemy: Enemy, width: int = 20) -> str:
        ratio = enemy.health / max(1, enemy.max_health or enemy.health)
        filled = round(width * ratio)
        return f"[{'#' * filled}{'-' * (width - filled)}] {enemy.health}/{enemy.max_health}"

    def _battle(self, enemy: Enemy, input_fn: Input, output: Output) -> None:
        self._battle_group([enemy], input_fn, output)

    def _battle_group(
        self,
        enemies: list[Enemy],
        input_fn: Input,
        output: Output,
    ) -> None:
        active = [enemy for enemy in enemies if enemy.is_alive]
        output(f"\n{len(active)} Gegner greifen an!")
        while self.player.is_alive and active:
            output(f"Daisy: {self.player.health}/{self.player.max_health} LP")
            for number, enemy in enumerate(active, start=1):
                output(f"{number}. {enemy.name}: {self._health_bar(enemy)}")
            choice = input_fn("1. Angreifen  2. Heilitem  3. Fliehen\n> ").strip()
            if choice == "1":
                selected_attack = self._choose_attack(input_fn, output)
                if selected_attack is None:
                    continue
                target = active[0]
                if len(active) > 1:
                    target_choice = input_fn("Ziel: ").strip()
                    if not _valid_selection(target_choice, len(active)):
                        output("Dieses Ziel existiert nicht.")
                        continue
                    target = active[int(target_choice) - 1]
                damage = self.attack(target, attack=selected_attack)
                output(f"{selected_attack.name} verursacht {damage} Schaden.")
                if not self.player.is_alive:
                    break
                if not target.is_alive:
                    for message in self.complete_victory(target):
                        output(message)
                    active.remove(target)
            elif choice == "2":
                item = self._choose_consumable(input_fn, output)
                if item is None:
                    continue
                healed = self.player.use_consumable(item)
                output(f"{item}: Daisy heilt {healed} LP." if healed else "Heilung nicht nötig.")
                if not healed:
                    continue
            elif choice == "3":
                output("Daisy zieht sich zurück.")
                return
            else:
                output("Ungültige Auswahl.")
                continue

            for enemy in active:
                _result, message = self.resolve_enemy_action(enemy)
                output(message)
                if not self.player.is_alive:
                    break

        if active:
            return
        if self.activate_story_for_location():
            self._run_story(input_fn, output)


def main(input_fn: Input = input, output: Output = print) -> None:
    """Startet ein neues Spiel oder lädt den lokalen Spielstand."""

    from .persistence import DEFAULT_SAVE_FILE, load_with_backup, save_exists
    from .world import create_game

    while True:
        choice = (
            input_fn("1. Neues Spiel  2. Spiel laden\n> ").strip()
            if save_exists(DEFAULT_SAVE_FILE)
            else "1"
        )
        try:
            if choice == "2":
                game, recovered = load_with_backup(DEFAULT_SAVE_FILE)
                if recovered:
                    output("Die Rettungskopie (.bak) wurde geladen.")
            elif choice == "1":
                game = create_game()
            else:
                output("Bitte wähle 1 oder 2.")
                continue
        except (OSError, TypeError, ValueError, KeyError) as error:
            output(f"Das Abenteuer konnte nicht geladen werden: {error}")
            if choice != "2":
                return
            continue
        game.run(input_fn, output)
        return


if __name__ == "__main__":
    main()
