"""Simuliert reguläre CLI-Partien. Start mit python -m tools.simulate_balance."""

from __future__ import annotations

import argparse
import random
from collections import Counter
from dataclasses import dataclass
from statistics import median

from daisy.game import Game
from daisy.world import create_game

FOREST = "Finsterwald"
HUT = "Rettungs-Hundehütte"
HERBS = "Heilkräuterhöhle"
CRYSTAL = "Kristallhöhle"
REALMS = ("Water-City", "Bootswacht", "Wolkenstadt", "Säuresumpf", "Feuerreich")
DUNGEONS = ("Grauholz", FOREST, CRYSTAL, HERBS, *REALMS)


@dataclass(frozen=True)
class Strategy:
    attack: str = "Sprung"
    flee_from: int | None = 1  # Gruppengröße auf Reisen, None = immer kämpfen
    equip: bool = True
    memory: bool = True
    early_queen: bool = False
    fight_willy: bool = False
    ending: str = "justice"


@dataclass
class Result:
    game: Game
    attacks: int = 0
    battle: str = ""
    size: int = 0
    entry_level: int = 0
    dungeon_won: bool = False


def route(strategy: Strategy, dungeon: str | None) -> list[str]:
    """Ortsnamen bedeuten Reisen, Ziffern sind Aktionen im Weltmenü."""
    steps = ["Grauholz", "Dorfmarkt"]
    if strategy.early_queen:
        steps.extend([FOREST, "1", "Dorfmarkt"])
    steps.extend(["1", FOREST])
    if not strategy.early_queen:
        steps.append("1")
    if strategy.equip:
        steps.append("10")
    if dungeon == CRYSTAL:
        steps.append(CRYSTAL)
    steps.extend(["Hundewacht", HUT])
    if dungeon == HERBS:
        steps.extend(["Hundewacht", HERBS])
    steps.extend(["12", "Hundewacht", FOREST])
    if strategy.memory:
        steps.extend(["Waldbaumhaus", FOREST])
    steps.extend(["Magierturm", FOREST, "Hundewacht"])
    for place in REALMS:
        steps.extend([place, "1"])
        if strategy.equip and place == "Wolkenstadt":
            steps.append("10")
    steps.extend(["Schlosstor", "Thronsaal"])
    if dungeon:
        # Im Finsterwald nach Brunos Beitritt, sonst vor dem örtlichen Boss.
        index = steps.index("Hundewacht") if dungeon == FOREST else steps.index(dungeon) + 1
        return [*steps[:index], "7", "6"]
    return steps


def simulate(
    seed: int, strategy: Strategy, dungeon: str | None = None, *, legacy: bool = False
) -> Result:
    """Nur Menüs bedienen, keine direkten Änderungen an Fortschritt oder Gegnern."""
    game = create_game()
    result = Result(game)
    steps = iter(route(strategy, dungeon))
    destination = ""
    victories = 0
    choices = {
        "final_choice": ("revenge", "justice", "mercy").index(strategy.ending) + 1,
        "willy_choice": 2 if strategy.fight_willy else 1,
        "kaltklinge_defeated": 2 if strategy.fight_willy else 1,
        "jack_backpack_memory": 2 if strategy.early_queen else 1,
        "leika_arrives": 2 if strategy.early_queen else 1,
    }

    def observe(line: str) -> None:
        if line.endswith(" Gegner greifen an!"):
            result.size = int(line.split()[0])

    def command(prompt: str) -> str:
        nonlocal destination, victories
        if prompt.startswith("Wohin"):
            return str(game.location.connections.index(destination) + 1)
        if prompt.startswith("1. Angreifen"):
            if (
                result.battle == "Reise"
                and strategy.flee_from is not None
                and result.size >= strategy.flee_from
            ):
                return "3"
            return "1"
        if prompt.startswith("Attacke"):
            result.attacks += 1
            return str([a.name for a in game.player.attacks].index(strategy.attack) + 1)
        if prompt.startswith(("Ziel", "Welche Quest")):
            return "1"
        if prompt.startswith("Welche Ausrüstung"):
            return "2" if game.current_location == "Wolkenstadt" else "1"
        if prompt != "> ":
            raise RuntimeError(f"Unbekannte Eingabe: {prompt}")
        if not game.story.complete:
            return str(choices.get(game.story.current_node, 1))
        if result.battle == "Dungeon":
            kills = sum(game.player.defeated_enemies.values()) - victories
            if game.current_location != dungeon or kills != result.size or not kills:
                raise RuntimeError(f"Unvollständiger Dungeon in {dungeon} (Seed {seed})")
            result.dungeon_won = True
        # Auf 1346595 benötigen Jack und die letzten Kämpfe noch „Erkunden“.
        if (
            legacy
            and game.current_location == HUT
            and "Jack" not in game.story.party
            and game.story.quests["gather_herbs_for_jack"].completed
        ):
            return "1"
        if (
            legacy
            and game.current_location in {"Schlosstor", "Thronsaal"}
            and game.location.enemy is not None
            and game.location.enemy.is_alive
        ):
            result.battle = "Boss"
            return "1"
        step = next(steps, None)
        if step is None:
            raise RuntimeError(f"Route endet vorzeitig in {game.current_location} (Seed {seed})")
        if step == "7":
            result.battle = "Dungeon"
            result.entry_level = game.player.level
            victories = sum(game.player.defeated_enemies.values())
        elif step == "1":
            result.battle = "Boss"
        elif not step.isdigit():
            destination = step
            result.battle = "Boss" if step in {"Schlosstor", "Thronsaal"} else "Reise"
            return "2"
        return step

    state = random.getstate()
    try:
        random.seed(seed)
        game.run(command, observe)
    finally:
        random.setstate(state)
    return result


def report(count: int, *, legacy: bool) -> None:
    for strategy in (
        Strategy(),
        Strategy(flee_from=3),
        Strategy(flee_from=None),
        Strategy(attack="Biss"),
        Strategy(attack="Kampfbellen"),
        Strategy(flee_from=None, memory=False),
        Strategy(flee_from=None, equip=False),
        Strategy(flee_from=None, attack="Biss"),
        Strategy(flee_from=None, attack="Kampfbellen"),
    ):
        runs = [simulate(seed, strategy, legacy=legacy) for seed in range(count)]
        wins = [r for r in runs if r.game.finished]
        losses = Counter((r.battle, r.size) for r in runs if not r.game.finished)
        print(strategy, len(wins), "Siege,", dict(losses), "Niederlagen")
        if wins:
            print(
                "Median der Angriffe:",
                median(r.attacks for r in wins),
                "Endlevel:",
                median(r.game.player.level for r in wins),
            )
    for place in DUNGEONS:
        runs = [simulate(seed, Strategy(), place, legacy=legacy) for seed in range(count)]
        print(
            place,
            "Level",
            {r.entry_level for r in runs},
            "Siege:",
            sum(r.dungeon_won for r in runs),
            "Niederlagen nach Größe:",
            dict(Counter(r.size for r in runs if not r.dungeon_won)),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=100)
    parser.add_argument("--legacy", action="store_true", help="CLI-Ablauf von 1346595")
    args = parser.parse_args()
    if args.seeds < 1:
        parser.error("--seeds muss positiv sein")
    report(args.seeds, legacy=args.legacy)
