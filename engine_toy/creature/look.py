"""The creature's look: twenty independent categories, drawn together so they go together.

The library (look_library.json) holds the options, the rules and the content modes. Any category can be
locked while the rest are rerolled:

    look = LookLibrary().draw(seed=7, mode="everyday")
    look = LookLibrary().draw(seed=8, locks={"hairstyle": look["hairstyle"]})

A rule is a pair of categories: `when` one holds these options, the other holds `only` (or `never`) those.
Rules bind both ways, so locking a pose restricts the bottoms as surely as locking the bottoms restricts it.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

LIBRARY = Path(__file__).with_name("look_library.json")


class LookConflict(ValueError):
    """The locks cannot all hold at once."""


class LookLibrary:
    def __init__(self, path=LIBRARY):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.categories = data["categories"]
        self.order = data["draw_order"]
        self.groups = data["groups"]
        self.modes = {name: self._expand_all(mode["never"]) for name, mode in data["modes"].items()}
        self.rules = []
        for rule in data["rules"]:
            (when, held), = self._expand_all(rule["when"]).items()
            kind = "only" if "only" in rule else "never"
            (other, options), = self._expand_all(rule[kind]).items()
            allowed = set(options) if kind == "only" else set(self.options(other)) - set(options)
            self.rules.append((when, frozenset(held), other, frozenset(allowed), rule["why"]))

    def _expand_all(self, choices):
        out = {}
        for category, options in choices.items():
            flat = [x for o in options for x in (self.groups[o[1:]] if o.startswith("@") else [o])]
            for option in flat:
                self.check(category, option)
            out[category] = flat
        return out

    def options(self, category):
        return self.categories[category]["options"]

    def check(self, category, option):
        if category not in self.categories:
            raise KeyError(f"{category!r} is not a look category; they are {', '.join(self.categories)}")
        if option not in self.options(category):
            raise KeyError(f"{option!r} is not a {category} option")

    def problems(self, look):
        """Why these choices do not go together: one line per broken rule."""
        return [f"{when} {look[when]!r} with {other} {look[other]!r}: {why}"
                for when, held, other, allowed, why in self.rules
                if look.get(when) in held and look.get(other) is not None and look[other] not in allowed]

    def draw(self, seed=None, *, mode=None, locks=None, without=()):
        """One look. `locks` are kept as they are, `without` leaves optional categories out."""
        rng = random.Random(seed)
        locks = dict(locks or {})
        for category, option in locks.items():
            self.check(category, option)
        for category in without:
            if not self.categories[category]["optional"]:
                raise ValueError(f"{category} is not optional")
        if mode is not None and mode not in self.modes:
            raise KeyError(f"{mode!r} is not a mode; they are {', '.join(self.modes)}")
        if clashes := self.problems(locks):
            raise LookConflict("; ".join(clashes))
        barred = self.modes[mode] if mode else {}
        domains = {}
        for category in self.order:
            if category in without and category not in locks:
                continue
            # a lock is the owner's word: it outranks the mode
            domains[category] = ([locks[category]] if category in locks else
                                 [o for o in self.options(category) if o not in barred.get(category, ())])
        found = self._search(domains, {}, rng)
        if found is None:
            raise LookConflict(f"no look satisfies {locks}" + (f" in {mode} mode" if mode else ""))
        return {category: found[category] for category in self.categories if category in found}

    def _narrow(self, domains, category, option):
        """The other categories' options once this one is settled, or None when one has none left."""
        out = dict(domains)
        for when, held, other, allowed, _ in self.rules:
            if when == category and option in held and other in out:
                out[other] = [o for o in out[other] if o in allowed]
            elif other == category and option not in allowed and when in out:
                out[when] = [o for o in out[when] if o not in held]
        return out if all(out.values()) else None

    def _search(self, domains, chosen, rng):
        left = [c for c in domains if c not in chosen]
        if not left:
            return chosen
        category = next((c for c in left if len(domains[c]) == 1), left[0])
        for option in rng.sample(domains[category], len(domains[category])):
            narrowed = self._narrow({**domains, category: [option]}, category, option)
            if narrowed is not None:
                found = self._search(narrowed, {**chosen, category: option}, rng)
                if found is not None:
                    return found
        return None


def concept(look):
    """The look as a photo concept, one line per part."""
    has = look.get
    lines = [("Hairstyle", has("hairstyle"))]
    outfit = f"{has('garment')} in {has('fabric').lower()}, {has('neckline').lower()}, {has('sleeves').lower()}"
    if has("bottoms") and has("bottoms") != "Not visible / unspecified" and "dress" not in has("garment").lower():
        outfit += f"; {has('bottoms').lower()}"
    lines += [("Outfit", f"{outfit}. {has('palette')}"), ("Accessories", has("accessories")), ("Makeup", has("makeup")),
              ("Expression", has("expression")), ("Pose", has("pose")),
              ("Place", ", ".join(x for x in (has("setting"), has("background"), has("season")) if x)),
              ("Mood", has("mood")),
              ("Photography", ", ".join(x for x in (has("style"), has("lighting"), has("camera_angle"),
                                                    has("framing"), has("treatment")) if x))]
    return "\n".join(f"{label}: {text}" for label, text in lines if text)
