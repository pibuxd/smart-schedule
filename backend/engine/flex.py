"""Hours that may move ("Ułóż z widełkami", docs/plan.md section 97). Pure Python, no Django.

The manager gives the limits (`Flex`) when asking for such a schedule. The generator first arranges the usual hours.
Only when that leaves places empty, `expand` adds other hours for the shifts of those days, as variants of a group of
shifts that move together (`Slot.choice`, numbered like sets of shifts: 1 = the usual hours):

- a handover, where one shift ends when another starts, may move by up to `Flex.minutes`: both shifts change, so the day
  stays covered. The first start and the last end of the day never move;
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

# The most variants of one group of shifts (the nearest to the usual hours stay).
MOST_VARIANTS = 24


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
    """A moved shift is never longer than the location's rule about hours of work in a day allows."""
    limit = flex.longest
    for rule in problem.rules_for(location):
        if rule.code == "max_hours_per_day":
            limit = min(limit, round(float(rule.params["max_hours"]) * 60))
    return limit


def expand(problem: Problem, schedule: Mapping[str, str | None], flex: Flex, fixed: Collection[str]) -> Problem:
    """`problem` with other hours to choose from on the days where `schedule` leaves a place empty."""
    days = _by(problem.slots, lambda s: (s.location, s.date))
    holes = {(s.location, s.date) for s in problem.slots if s.id in schedule and schedule[s.id] is None}
    span = timedelta(minutes=flex.minutes)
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
            starts_at, ends_at = _by(kinds, lambda k: k[1]), _by(kinds, lambda k: k[2])
            handovers = sorted(t for t in ends_at if t in starts_at and t not in (opening, closing))
            parent = {kind: kind for kind in kinds}

            def find(kind: tuple, parent: dict = parent) -> tuple:
                while parent[kind] != kind:
                    kind = parent[kind]
                return kind

            for moment in handovers:  # shifts that meet at a handover move together
                linked = ends_at[moment] + starts_at[moment]
                for other in linked[1:]:
                    parent[find(other)] = find(linked[0])
            for index, members in enumerate(_by(kinds, find).values()):
                group = [s for kind in members for s in kinds[kind]]
                stays = any(s.id in fixed or s.staffing_set or not s.shift_type for s in group)
                variants = [] if stays else _variants(problem, group, members, handovers, opening, closing, flex, span)
                kept = []
                for changed in variants:
                    lengths = [
                        (finish - begin).total_seconds() / 60
                        for slot, begin, finish in changed
                        if (begin, finish) != (slot.start, slot.end)
                    ]
                    if all(flex.shortest <= length <= longest for length in lengths) and changed not in kept:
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
    members: list[tuple[str, datetime, datetime]],
    handovers: list[datetime],
    opening: datetime,
    closing: datetime,
    flex: Flex,
    span: timedelta,
) -> list[list[tuple[Slot, datetime, datetime]]]:
    """The hours the group may have, the usual ones first, then the nearest to them."""
    asked_starts, asked_ends = _asked(problem, group)
    own = [t for t in handovers if any(t in (kind[1], kind[2]) for kind in members)]
    moves: list[dict[datetime, timedelta]] = [{}]
    if own:
        options = []
        for moment in own:
            times = {moment}
            times |= {_snap(a, flex.step, up=True) for a in asked_starts}
            times |= {_snap(a, flex.step, up=False) for a in asked_ends}
            near = [t for t in times if abs(t - moment) <= span]
            options.append(sorted(near, key=lambda t, moment=moment: (abs(t - moment), t)))
        combos = sorted(
            product(*options), key=lambda c: sum(abs((t - m).total_seconds()) for t, m in zip(c, own, strict=True))
        )
        moves = [{m: t - m for m, t in zip(own, combo, strict=True)} for combo in combos]
    elif len(members) == 1 and members[0][1] != opening and members[0][2] != closing:
        _type, begin, finish = members[0]
        offsets = {timedelta(0)}
        offsets |= {_snap(a, flex.step, up=True) - begin for a in asked_starts}
        offsets |= {_snap(a, flex.step, up=False) - finish for a in asked_ends}
        inside = [o for o in offsets if abs(o) <= span and begin + o >= opening and finish + o <= closing]
        moves = [{begin: o, finish: o} for o in sorted(inside, key=lambda o: (abs(o), o))]
    none = timedelta(0)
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


__all__ = ["Flex", "expand", "longest_allowed", "moved_hours"]
