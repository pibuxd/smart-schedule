"""Hours that may move ("Ułóż z widełkami", docs/plan.md section 97). Pure Python, no Django.

The manager gives the limits (`Flex`) when asking for such a schedule. The generator first arranges the usual hours.
Only when that leaves places empty, `expand` adds other hours for the shifts of those days, as variants of a group of
shifts that move together (`Slot.choice`, numbered like sets of shifts: 1 = the usual hours):

- a handover of a position may move by up to `Flex.minutes`: one shift ends when another starts, or a while later (an
  overlap, `_handovers`). Both shifts change by the same time, so the day stays covered and the overlap as long as it
  was. The first start and the last end of the day never move;
- a shift in the middle of the day, with no handover, may move whole, inside the day's hours.

Other hours are tried only at times somebody asked for in their availability of that day ("mogę od 15:00"), rounded to
`Flex.step`: every half hour everywhere would not fit the solver's memory (measured, section 97). Shifts that are
decided (pins, past days), written by hand or belonging to a day with several sets of shifts stay as they are.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Collection, Hashable, Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from itertools import product

from engine.problem import Problem, Slot
from engine.validator import ValidationReport

# Ordinary rules about people's time. Moved hours may break them only to fill a place, and as little as that takes ("no
# exceptions" rules hold anyway); the screen lists what they broke. Every other ordinary rule is scored as always.
FLEX_KEEP = frozenset(
    {
        "one_shift_a_day",
        "min_rest_between_shifts",
        "min_weekly_rest",
        "max_consecutive_days",
        "max_hours_per_day",
        "max_shifts_per_week",
        "personal_max_hours",
    }
)
# The most variants of one group of shifts (the nearest to the usual hours stay), and the most looked at to find them.
MOST_VARIANTS = 24
MOST_COMBINATIONS = 4096


@dataclass(frozen=True)
class Flex:
    """How far hours may move, in minutes. `together`: a handover moves on every position at once."""

    minutes: int
    shortest: int
    longest: int
    together: bool = False
    step: int = 30


def _by[T](items: Iterable[T], key: Callable[[T], Hashable]) -> dict:
    groups: dict = defaultdict(list)
    for item in items:
        groups[key(item)].append(item)
    return groups


def _snap(moment: datetime, step: int, up: bool) -> datetime:
    minutes = moment.hour * 60 + moment.minute
    snapped = -(-minutes // step) * step if up else minutes // step * step
    return moment.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(minutes=snapped)


def _asked(problem: Problem, slots: list[Slot]) -> tuple[set[datetime], set[datetime]]:
    """Local times at which somebody who could work these slots starts, or stops, being available that day."""
    day, location, zone = slots[0].date, slots[0].location, slots[0].start.tzinfo
    positions = {s.position for s in slots}
    starts: set[datetime] = set()
    ends: set[datetime] = set()
    for person in problem.employees:
        if not person.available or not person.works_in(location) or not positions & person.positions:
            continue
        entry = problem.availability_by_key.get((person.id, day))
        if entry is None or not entry.has_hours:
            continue
        for begin, finish in problem.availability_windows(entry):
            starts.add(begin.astimezone(zone))
            ends.add(finish.astimezone(zone))
    return starts, ends


def longest_allowed(problem: Problem, location: str, flex: Flex) -> int:
    """A moved shift is never longer than the location's rule about hours of work in a day allows when it is a "no
    exceptions" one. An ordinary one may be broken to fill a place, as in any arranging; the solver counts that."""
    limit = flex.longest
    for rule in problem.rules_for(location):
        if rule.code == "max_hours_per_day" and rule.hard:
            limit = min(limit, round(float(rule.params["max_hours"]) * 60))
    return limit


def _handovers(slots: Iterable[Slot]) -> list[tuple[datetime, datetime]]:
    """(start of the later shift, end of the earlier one) wherever one shift of a position hands over to another: at one
    moment, or with an overlap of at most half of the shorter shift. When more shifts are on at that time, each end
    goes with the nearest start, so a shift that only bridges two others is no handover."""
    hours = {(s.start, s.end) for s in slots}
    pairs = {
        (start, finish)
        for begin, finish in hours
        for start, end in hours
        if begin < start <= finish < end and 2 * (finish - start) <= min(finish - begin, end - start)
    }
    first_end = {start: min(e for s, e in pairs if s == start) for start, _ in pairs}
    last_start = {end: max(s for s, e in pairs if e == end) for _, end in pairs}
    return sorted((start, end) for start, end in pairs if first_end[start] == end and last_start[end] == start)


def _moments(unit: list[Slot]) -> list[frozenset[datetime]]:
    """The times of the day that move together: both ends of a handover, and the handovers that share one of them (on
    several positions, `Flex.together`). Where one position ends and another starts at once counts as well."""
    pairs = [pair for slots in _by(unit, lambda s: s.position).values() for pair in _handovers(slots)]
    pairs += [(t, t) for t in {s.start for s in unit} & {s.end for s in unit}]
    groups: list[frozenset[datetime]] = []
    for pair in pairs:
        linked = [group for group in groups if group & set(pair)]
        groups = [group for group in groups if group not in linked] + [frozenset(pair).union(*linked)]
    return sorted(groups, key=min)


def expand(problem: Problem, schedule: Mapping[str, str | None], flex: Flex, fixed: Collection[str]) -> Problem:
    """`problem` with other hours to choose from on the days where `schedule` leaves a place empty."""
    days = _by(problem.slots, lambda s: (s.location, s.date))
    holes = {(s.location, s.date) for s in problem.slots if s.id in schedule and schedule[s.id] is None}
    out: list[Slot] = []
    for (location, day), all_slots in days.items():
        if (location, day) not in holes:
            out.extend(all_slots)
            continue
        longest = longest_allowed(problem, location, flex)
        opening, closing = min(s.start for s in all_slots), max(s.end for s in all_slots)
        units = [all_slots] if flex.together else list(_by(all_slots, lambda s: s.position).values())
        for number, unit in enumerate(units):
            kinds: dict[tuple[str, datetime, datetime], list[Slot]] = _by(
                unit, lambda s: (s.shift_type, s.start, s.end)
            )
            handovers = [times for times in _moments(unit) if not times & {opening, closing}]
            parent = {kind: kind for kind in kinds}

            def find(kind: tuple, parent: dict = parent) -> tuple:
                while parent[kind] != kind:
                    kind = parent[kind]
                return kind

            for times in handovers:  # shifts that meet at a handover move together
                linked = [kind for kind in kinds if times & {kind[1], kind[2]}]
                for other in linked[1:]:
                    parent[find(other)] = find(linked[0])
            for index, members in enumerate(_by(kinds, find).values()):
                group = [s for kind in members for s in kinds[kind]]
                stays = any(s.id in fixed or s.staffing_set or not s.shift_type for s in group)
                own = [times for times in handovers if any(times & {kind[1], kind[2]} for kind in members)]
                kept = []
                for changed in [] if stays else _variants(problem, group, own, opening, closing, flex):
                    lengths = [
                        (finish - begin).total_seconds() / 60
                        for slot, begin, finish in changed
                        if (begin, finish) != (slot.start, slot.end)
                    ]
                    inside = all(begin >= opening and finish <= closing for _slot, begin, finish in changed)
                    if inside and all(flex.shortest <= length <= longest for length in lengths) and changed not in kept:
                        kept.append(changed)
                kept = kept[:MOST_VARIANTS]
                if len(kept) <= 1:
                    out.extend(group)
                    continue
                choice = f"{day}|{number}|{index}"
                for n, changed in enumerate(kept, 1):
                    out.extend(
                        replace(
                            slot,
                            id=slot.id if n == 1 else f"{slot.id}#{n}",
                            place_key="" if n == 1 else slot.id,
                            staffing_set=n,
                            choice=choice,
                            start=begin,
                            end=finish,
                        )
                        for slot, begin, finish in changed
                    )
    return replace(problem, slots=tuple(out))


def _variants(
    problem: Problem,
    group: list[Slot],
    own: list[frozenset[datetime]],
    opening: datetime,
    closing: datetime,
    flex: Flex,
) -> list[list[tuple[Slot, datetime, datetime]]]:
    """The hours the group may have, the usual ones first, then the nearest to them. `own`: the handovers that its
    shifts meet at; a start moves to where somebody's hours begin, an end to where they stop."""
    asked_starts, asked_ends = _asked(problem, group)
    none, span = timedelta(0), timedelta(minutes=flex.minutes)

    def offsets(starts: Iterable[datetime], ends: Iterable[datetime]) -> list[timedelta]:
        found = {none}
        found |= {_snap(a, flex.step, up=True) - start for a in asked_starts for start in starts}
        found |= {_snap(a, flex.step, up=False) - end for a in asked_ends for end in ends}
        return sorted((o for o in found if abs(o) <= span), key=lambda o: (abs(o), o))

    moves: list[dict[datetime, timedelta]] = [{}]
    hours = {(s.start, s.end) for s in group}
    if own:
        most = max(2, int(MOST_COMBINATIONS ** (1 / len(own))))
        options = [offsets({s for s, _ in hours} & times, {e for _, e in hours} & times)[:most] for times in own]
        combos = sorted(product(*options), key=lambda combo: sum(abs(o.total_seconds()) for o in combo))
        moves = [{t: o for times, o in zip(own, combo, strict=True) for t in times} for combo in combos]
    elif len(hours) == 1:
        [(begin, finish)] = hours
        if begin != opening and finish != closing:
            moves = [{begin: o, finish: o} for o in offsets([begin], [finish])]
    return [[(s, s.start + move.get(s.start, none), s.end + move.get(s.end, none)) for s in group] for move in moves]


def moved_hours(
    problem: Problem, usual: Problem, schedule: Mapping[str, str | None]
) -> dict[str, tuple[datetime, datetime]]:
    """Slot key -> the hours of the places of `schedule` that differ from those in `usual`."""
    hours = {slot.id: (slot.start, slot.end) for slot in usual.slots}
    return {
        slot.key: (slot.start, slot.end)
        for slot in problem.slots
        if slot.choice and slot.id in schedule and (slot.start, slot.end) != hours[slot.key]
    }


def broken_with_moved(report: ValidationReport, location: str, moved: Collection[str]) -> tuple[list[str], list[str]]:
    """What a schedule with moved hours breaks of the ordinary rules in `FLEX_KEEP`, the most important rule first
    (Polish sentences): by the shifts that moved (`moved`: their slot ids), and by the others. The others count too: a
    place filled by moving hours may cost somebody a short rest on a shift that stayed as it was."""
    rules = [m for m in report.rules if m.location == location and m.code in FLEX_KEEP and not m.hard]
    found = [v for m in sorted(rules, key=lambda m: m.rank) for v in m.violations]
    keys = set(moved)
    here = dict.fromkeys(v.message for v in found if keys & set(v.slots or v.counted))
    return list(here), list(dict.fromkeys(v.message for v in found if v.message not in here))


__all__ = ["FLEX_KEEP", "Flex", "broken_with_moved", "expand", "longest_allowed", "moved_hours"]
