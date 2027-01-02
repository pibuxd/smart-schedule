"""The chat reads and changes the rules of several locations of the company at once ("ustaw we wszystkich lokalach
takie zasady jak w Bibicach", docs/plan.md 81 and 95).

The company's owner and the Grafikomat team in any location of the company, a manager in the locations they manage
(`may_use`, `locations_of`): the rights of the "Zasady" tab. That is checked when the assistant's tools are built,
when its plan is checked (worker) and once more when the plan is accepted. The model names locations; a name is only
ever looked up among those locations of the company the chat belongs to (`locations_of`), so no other company's
location can be reached, also by the team, whose account opens every company.

`check` turns the answer into the whole wanted list of rules of each location; `apply` saves it in "Zasady" for good,
all locations or none. A location whose rules changed since the plan was made is a 409.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any

from django.db.models import Q
from django.utils import timezone
from ninja.errors import HttpError

from apps.assistant import llm, readings
from apps.assistant.models import AssistantRuleSet
from apps.history.rules import tracked
from apps.rules.services import NUMBER_PARAMS
from apps.rules.words import Names, settings, signature
from apps.scheduling.models import SchedulePeriod
from apps.tenancy.context import TenantContext, has_access
from apps.tenancy.models import Location, LocationGroup, Role
from engine.rules_catalog import RULES, RULES_BY_CODE

EVERYWHERE = "*"
MAX_ENTRIES = 20
MAX_PREVIEWS = 10  # comparing with the last schedule runs the validator twice for each location
MANY_HARD = 3
MAX_MOVED = 4  # with more rules moved the plan writes the whole order instead
HANDOVER = "przejęcie oddanej zmiany bez zatwierdzania"

SAVED_NOTE = (
    "Zapiszę to na stałe w „Zasadach”. Gotowe grafiki się nie zmienią, nowe zasady liczą się od następnego układania."
)
STRICT_RULES_NOTE = " Zasady „bez wyjątków” generator nie złamie: gdy zabraknie ludzi, zmiana zostanie bez obsady."
NO_RIGHT = "„Zasady” na stałe zmienia przez asystenta właściciel firmy albo kierownik lokalu."
NOT_YOURS = "Nie prowadzisz już lokalu z tego planu. Nic nie zapisałem. Wyślij polecenie ponownie."
ONLY_PREVIEWED = "Porównanie z ostatnim grafikiem jest tylko dla pierwszych {count} lokali."
ONLY_YOURS = "„Wszystkie lokale” to tutaj lokale, które prowadzisz: {names}."
STALE = "Zasady lokalu {name} zmieniły się po przygotowaniu tego planu. Nic nie zapisałem. Wyślij polecenie ponownie."
GONE = "Lokalu z tego planu nie ma już w firmie albo jest w archiwum. Nic nie zapisałem. Wyślij polecenie ponownie."


@dataclass
class Changes:
    """The plan's changes of the locations' rules, and its words about them."""

    entries: list[dict[str, Any]] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    already: list[str] = field(default_factory=list)
    effects: list[str] = field(default_factory=list)
    # What the plan does not do although it was asked for, in the words of `notes`: the next message may ask about it.
    left_out: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    rejected: bool = False

    def refuse(self, text: str) -> None:
        if text not in self.reasons:
            self.reasons.append(text)
        self.rejected = True


def is_owner(ctx: TenantContext | None) -> bool:
    """The owner of the company, or the Grafikomat team while the account still is the team's."""
    return ctx is not None and ctx.role == Role.OWNER and has_access(ctx.membership)


def may_use(ctx: TenantContext | None) -> bool:
    """Whoever may change "Zasady" somewhere in this company: its owner, the team, a manager of a location."""
    return bool(locations_of(ctx))


def locations_of(ctx: TenantContext | None) -> list[Location]:
    """The live locations of this one company whose rules the person may change: all of them for the owner and the
    team, the managed ones for a manager, none for anybody else."""
    if ctx is None or not has_access(ctx.membership) or ctx.role not in (Role.OWNER, Role.MANAGER):
        return []
    return list(ctx.managed_locations().filter(archived_at__isnull=True).select_related("group").order_by("name"))


def context_lines(ctx: TenantContext | None) -> list[str]:
    """The locations the person may read and change from the chat, by name."""
    locations = locations_of(ctx)
    if not locations:
        return []
    title = (
        "Lokale firmy (pisze jej właściciel, punkt 11):"
        if is_owner(ctx)
        else "Twoje lokale (pisze ich kierownik; innych lokali firmy nie czyta i nie zmienia, punkt 11):"
    )
    lines = [title]
    for location in locations:
        group = f"grupa {location.group.name}" if location.group_id else "bez grupy"
        state = "włączone" if location.handover_without_approval else "wyłączone"
        lines.append(f"- {location.name} ({group}; {HANDOVER}: {state})")
    return lines


def catalog_lines() -> list[str]:
    """Every rule a location can use, for the part of the assistant that prepares `company_rules`."""
    lines = ["Katalog zasad (kod, nazwa, co można w niej ustawić):"]
    for rule in RULES:
        takes = [NUMBER_PARAMS[name][2] for name in rule.params if name in NUMBER_PARAMS]
        takes += [word for name, word in (("position", "stanowisko"), ("shift_type", "zmiana")) if name in rule.params]
        lines.append(f"- [{rule.code}] {rule.label}{f' ({", ".join(takes)})' if takes else ''}. {rule.description}")
    return lines


# ------------------------------------------------------------------------------------------------- lists of rules


def _scope(ctx: TenantContext, location: Location):
    from apps.rules.api import _Scope

    return _Scope(ctx, "location", location)


def current_items(ctx: TenantContext, location: Location) -> list:
    """The location's "Zasady" as they work now, the group's rules included (never the agreements of a period)."""
    from apps.assistant.services import _rule_items

    return _rule_items(_scope(ctx, location))


def copied(source: list, source_names: Names, target: list, names: Names) -> tuple[list, dict[str, list[str]]]:
    """The source's list for another location: its order, switches, numbers and "bez wyjątków". Positions and shifts
    are matched by name; a rule about one the location does not have stays there as it is (the second value: code ->
    what the location lacks, "stanowiska „Cukiernik”")."""
    own = {item.code: item for item in target}
    result, left_out = [], {}
    for item in source:
        kept = own[item.code].model_copy(deep=True)
        if not item.enabled:
            kept.enabled = kept.is_hard = False
            result.append(kept)
            continue
        params, lacking = dict(item.params), []
        for param, what in (("position", "stanowiska"), ("shift_type", "zmiany")):
            if params.get(param):
                label = source_names.label(param, params[param])
                params[param] = readings._lookup(label, getattr(names, param))
                if params[param] is None:
                    lacking.append(f"{what} „{label}”")
        if lacking:
            left_out[item.code] = lacking
            result.append(kept)
        else:
            result.append(item.model_copy(update={"params": params}))
    return result, left_out


def differences(before: list, after: list, names: Names) -> list[str]:
    """What changes in one location, in plain words; empty when the generator would see no difference."""
    old = {item.code: item for item in before}
    on = [item for item in after if item.enabled]
    order_before = [i.code for i in before if i.enabled and any(i.code == j.code for j in on)]
    order_after = [i.code for i in on if old[i.code].enabled]
    # The fewest rules that explain the new order: the rest kept their order among themselves.
    blocks = SequenceMatcher(None, order_before, order_after, autojunk=False).get_matching_blocks()
    stayed = {code for block in blocks for code in order_after[block.b : block.b + block.size]}
    moved = {code for code in order_after if code not in stayed}
    reordered = len(moved) > MAX_MOVED
    places = {item.code: n for n, item in enumerate([i for i in before if i.enabled], start=1)}
    said = []
    for item in after:
        was, label = old[item.code], RULES_BY_CODE[item.code].label
        now = settings(item, names)
        if not item.enabled:
            if was.enabled:
                said.append(f"wyłączę „{label}”")
        elif not was.enabled:
            details = [f"{what}: {value}" for what, value in now.items()]
            details += ["bez wyjątków"] if item.is_hard else []
            details += [] if reordered else [f"miejsce {on.index(item) + 1} na liście"]
            said.append(f"włączę „{label}”" + (f" ({', '.join(details)})" if details else ""))
        else:
            then = settings(was, names)
            details = [f"{what}: {value} (teraz {then[what]})" for what, value in now.items() if value != then[what]]
            if item.is_hard != was.is_hard:
                details.append("bez wyjątków" if item.is_hard else "z wyjątkami (już nie „bez wyjątków”)")
            if item.code in moved and not reordered:
                details.append(f"miejsce {on.index(item) + 1} na liście (teraz {places[item.code]})")
            if details and item.is_hard and was.is_hard:
                # The model knows the rules of one location only: here the rule is strict, whatever it says of them all.
                details.append("zostaje bez wyjątków")
            if details:
                said.append(f"„{label}”: {', '.join(details)}")
    if reordered:
        order = ", ".join(f"{n}. {RULES_BY_CODE[item.code].label}" for n, item in enumerate(on, start=1))
        said.append(f"kolejność zasad: {order}")
    return said


# --------------------------------------------------------------------------------------------------- the plan


def _unknown(ctx: TenantContext, name: str, locations: list[Location]) -> str:
    listed = ", ".join(location.name for location in locations)
    if is_owner(ctx):
        return f"W tej firmie nie ma lokalu „{name.strip()[:80]}”. Lokale firmy: {listed}."
    return f"Nie prowadzisz lokalu „{name.strip()[:80]}”. Twoje lokale: {listed}."


# "W każdym moim lokalu", "wszędzie", "we wszystkich": the model may list the names instead of `EVERYWHERE`.
_EVERY_LOCATION = re.compile(
    r"\bwszystki\w*\s+(?:\w+\s+)?lokal|\bka[zż]d\w+\s+(?:\w+\s+)?lokal|\bwsz[eę]dzie\b|^\W*(?:we?\s+|dla\s+)?wszystki\w*\W*$",
    re.I,
)


def check(ctx: TenantContext | None, answers: list[llm.CompanyRules], text: str = "") -> Changes:
    """Worker: what accepting the answer would change, per location. Saves nothing. `text`: the manager's message."""
    from apps.assistant.services import MAX_ACTIONS, _changed_items, checked_rule_changes
    from apps.rules.api import RulesIn, _clean_items, _location_preview

    out = Changes()
    if not answers:
        return out
    if not may_use(ctx):
        out.refuse(NO_RIGHT)
        return out
    if len(answers) > MAX_ENTRIES or any(len(answer.rule_changes) > MAX_ACTIONS for answer in answers):
        out.refuse("Polecenie ma za dużo zmian. Podziel je na mniejsze części.")
        return out
    locations = locations_of(ctx)
    ids = {location.name: str(location.pk) for location in locations}
    by_id = {str(location.pk): location for location in locations}
    names: dict[str, Names] = {}
    before: dict[str, list] = {}
    wanted: dict[str, list] = {}
    handover: dict[str, bool] = {}

    def read(pk: str) -> None:
        if pk not in before:
            names[pk] = Names.of(ctx, by_id[pk])
            before[pk] = wanted[pk] = current_items(ctx, by_id[pk])
            handover[pk] = by_id[pk].handover_without_approval

    named: list[str] = []  # the locations the plan is about, in the order they were named
    sources: set[str] = set()  # and those it copies from
    for answer in answers:
        source = readings._lookup(answer.copy_from, ids)
        if answer.copy_from.strip() and source is None:
            out.refuse(_unknown(ctx, answer.copy_from, locations))
            continue
        targets = []
        for name in answer.locations:
            found = list(by_id) if name.strip() == EVERYWHERE else [readings._lookup(name, ids)]
            if found == [None]:
                out.refuse(_unknown(ctx, name, locations))
            else:
                targets += found
        targets = [pk for pk in dict.fromkeys(targets) if pk != source]
        if not targets and not out.rejected:
            out.refuse("Nie wiem, w których lokalach zmienić zasady. Napisz ich nazwy albo „we wszystkich lokalach”.")
        if source:
            read(source)
            sources.add(source)
        for pk in targets:
            read(pk)
            named.append(pk)
            where = by_id[pk].name
            if source:
                # What the source has now, not what an earlier part of this plan would make of it.
                wanted[pk], left_out = copied(before[source], names[source], wanted[pk], names[pk])
                handover[pk] = by_id[source].handover_without_approval
                for code, lacking in left_out.items():
                    # Exactly what is missing: "stanowiska albo zmiany" came back from the model as "ani" (31.12.2026).
                    out.left_out.append(
                        f"{where}: zasadę „{RULES_BY_CODE[code].label}” zostawię bez zmian, bo nie ma tam "
                        f"{' ani '.join(lacking)}."
                    )
            good = []
            for change in answer.rule_changes:
                # One rule at a time: a position this location does not have leaves out only this change here.
                one = checked_rule_changes(wanted[pk], [change.model_copy()], names[pk].position, names[pk].shift_type)
                if one.rejected:
                    out.left_out += [f"{where}: {note} Tej zmiany tam nie zapiszę." for note in one.notes]
                else:
                    good.append(change.model_copy())
            entries = checked_rule_changes(wanted[pk], good, names[pk].position, names[pk].shift_type).entries
            wanted[pk] = _changed_items(wanted[pk], entries)
            if answer.handover != "no_change":
                handover[pk] = answer.handover == "on"

    for pk in dict.fromkeys(named):
        location = by_id[pk]
        said = differences(before[pk], wanted[pk], names[pk])
        if handover[pk] != location.handover_without_approval:
            said.append(f"{'włączę' if handover[pk] else 'wyłączę'} „{HANDOVER[0].upper()}{HANDOVER[1:]}”")
        if not said:
            out.already.append(f"„Zasady” w lokalu {location.name}")
            continue
        try:
            rows = _clean_items(_scope(ctx, location), RulesIn(items=wanted[pk]))
        except HttpError as exc:
            out.refuse(f"{location.name}: tych zmian zasad nie da się zapisać. {exc.message}")
            continue
        out.lines.append(f"{location.name}: {'; '.join(said)}.")
        out.entries.append(
            {
                "location": pk,
                "before": {"rules": signature(before[pk]), "handover": location.handover_without_approval},
                "items": [item.model_dump(mode="json") for item in wanted[pk]],
                "handover": handover[pk],
            }
        )
        if len(out.entries) <= MAX_PREVIEWS and not out.rejected:
            effects, _ = _location_preview(_scope(ctx, location), location, rows)
            out.effects += [f"{location.name}: {line}" for line in effects]
    out.notes += out.left_out
    if not out.entries and not out.already and not out.rejected:
        out.rejected = True
        out.reasons += out.notes  # not one location can take the change
    if out.rejected:
        out.entries, out.lines, out.effects, out.already, out.left_out = [], [], [], [], []
    elif out.entries:
        from apps.assistant.services import SOFT_RULES_NOTE

        changed = {entry["location"]: _changed_codes(before[entry["location"]], entry) for entry in out.entries}
        # Of the rules the plan changes, where it changes them: the model may not say this (`own_words`).
        hard = {i.is_hard for pk, codes in changed.items() for i in wanted[pk] if i.enabled and i.code in codes}
        saved = SAVED_NOTE + (SOFT_RULES_NOTE if False in hard else "") + (STRICT_RULES_NOTE if True in hard else "")
        out.notes = [saved, *out.notes, *_warnings(ctx, by_id, before, wanted, changed)]
        everywhere = any(name.strip() == EVERYWHERE for answer in answers for name in answer.locations) or bool(
            len({*named, *sources}) == len(locations) and _EVERY_LOCATION.search(text)
        )
        if everywhere and ctx.qs(Location).filter(archived_at__isnull=True).count() > len(locations):
            # A manager's "wszędzie" is narrower than the company: the plan says which locations it means.
            out.notes.insert(1, ONLY_YOURS.format(names=", ".join(location.name for location in locations)))
        if len(out.entries) > MAX_PREVIEWS:
            out.notes.append(ONLY_PREVIEWED.format(count=MAX_PREVIEWS))
    return out


def _changed_codes(before: list, entry: dict[str, Any]) -> set[str]:
    from apps.rules.api import RuleItemIn

    old = {row[0]: row for row in signature(before)}
    new = {row[0]: row for row in signature(RuleItemIn(**item) for item in entry["items"])}
    return {code for code in old.keys() | new.keys() if old.get(code) != new.get(code)}


def _warnings(ctx, by_id, before, wanted, changed: dict[str, set[str]]) -> list[str]:
    notes = []
    grouped = [by_id[pk].name for pk, codes in changed.items() if by_id[pk].group_id and codes]
    if grouped:
        notes.append(
            f"W grupie lokali: {', '.join(grouped)}. Zasady, które będą tam inne niż w grupie, staną się własnymi "
            "zasadami lokalu i późniejsza zmiana w grupie ich nie obejmie."
        )
    # What was agreed in the chat for a period counts before "Zasady" there.
    open_sets = (
        ctx.qs(AssistantRuleSet)
        .filter(location__in=list(changed), consumed_at__isnull=True)
        .filter(
            Q(period__isnull=True)
            | (Q(period__end__gte=timezone.localdate()) & ~Q(period__status=SchedulePeriod.Status.PUBLISHED))
        )
        .select_related("period")
        .order_by("period__start")
    )
    for row in open_sets:
        agreed = [
            f"„{RULES_BY_CODE[code].label}”"
            for code in row.changed_codes
            if code in changed[str(row.location_id)] and code in RULES_BY_CODE
        ]
        if agreed:
            when = f"na okres {row.period.start:%d.%m}–{row.period.end:%d.%m.%Y}" if row.period_id else "na nowy okres"
            notes.append(
                f"{by_id[str(row.location_id)].name}: „Ustalenia” {when} mają własne ustawienie: {', '.join(agreed)}. "
                "W tym okresie liczą się ustalenia."
            )

    def hard(items) -> int:
        return sum(1 for item in items if item.enabled and item.is_hard)

    strict = [by_id[pk].name for pk in changed if hard(wanted[pk]) >= MANY_HARD and hard(wanted[pk]) > hard(before[pk])]
    if strict:
        notes.append(
            f"Dużo zasad „bez wyjątków” będzie w: {', '.join(strict)}. Im więcej takich zasad, tym częściej zostaną "
            "zmiany bez obsady."
        )
    return notes


# Whether a rule has exceptions is said by the plan for each location; the model's one sentence about all of them was
# untrue on the real model (31.12.2026: "Zasada zostaje miękka… generator może zrobić wyjątek", strict in one of four).
# "z wyjątkiem Zabierzowa" is about a location and stays.
_ABOUT_EXCEPTIONS = re.compile(
    r"\bmiękk|\btward|\bwyjątk(?:i|ów|ami)\b|\bwyjątek\b|\bżyczeni|\bzabraknie\b|\bz?łam(?:a|i)", re.I
)
_EVERYTHING = re.compile(
    r"\bwszystkie zasady\b|\bcał\w+ list|\btak\w+ sam\w+|\btak samo\b|\bidentyczn|\bdokładnie tak", re.I
)


MIN_WORDS_LEFT = 8
# A short sentence still says what the plan does when it has one of these ("Ustawię wszędzie 5 dni.").
_SAYS_WHAT = re.compile(
    r"\bproponuj|\bustawi|\bzmieni[ęaćm]|\bw[łl][ąa]cz|\bwy[łl][ąa]cz|\bprzepis|\bskopiuj|\bzapisz|\bprzenios|\bdodam",
    re.I,
)


def own_words(reply: str, changes: Changes) -> str:
    """The model's reply to a plan about the locations' rules without what only the app knows of each location:
    whether a rule has exceptions there and, when a part was left out, that everything was copied."""

    def drop(sentence: str) -> bool:
        return bool(_ABOUT_EXCEPTIONS.search(sentence) or (changes.left_out and _EVERYTHING.search(sentence)))

    kept = readings.without(reply, drop)
    # What is left of a cut reply may say nothing ("To zmiana „Zasad” na stałe."): then the app's own sentence.
    thin = len(re.findall(r"\w+", kept)) < MIN_WORDS_LEFT and not _SAYS_WHAT.search(kept)
    return "" if kept != reply and thin else kept


# ---------------------------------------------------------------------------------------------------- saving


def apply(ctx: TenantContext, plan: dict[str, Any]) -> None:
    """Save the accepted plan: every location or none (inside the caller's transaction, which holds the company)."""
    entries = plan.get("company_rules") or []
    if not entries:
        return
    if not may_use(ctx):
        raise HttpError(403, NO_RIGHT)
    ids = [entry["location"] for entry in entries]
    # `no_key`: other people's rows that only point at these locations do not wait for the plan.
    live = ctx.qs(Location).filter(pk__in=ids, archived_at__isnull=True)
    rows = live.order_by("pk").select_for_update(no_key=True)
    locations = {str(location.pk): location for location in rows}
    if set(locations) != set(ids):
        raise HttpError(409, GONE)
    # Read after the lock: a manager taken off one of the locations since the plan was made saves none of it.
    if set(locations) - {str(pk) for pk in ctx.managed_locations().values_list("pk", flat=True)}:
        raise HttpError(403, NOT_YOURS)
    # A group's rules are these locations' rules too: nobody changes them between the comparison and the save.
    groups = {location.group_id for location in locations.values() if location.group_id}
    list(ctx.qs(LocationGroup).filter(pk__in=groups).order_by("pk").select_for_update(no_key=True))
    with tracked(ctx, *locations.values()):
        for entry in entries:
            location = locations[entry["location"]]
            now = {"rules": signature(current_items(ctx, location)), "handover": location.handover_without_approval}
            if now != entry["before"]:
                raise HttpError(409, STALE.format(name=location.name))
            save(ctx, location, entry["items"])
            if entry["handover"] != location.handover_without_approval:
                location.handover_without_approval = entry["handover"]
                location.save(update_fields=["handover_without_approval"])


def save(ctx: TenantContext, location: Location, items: list[dict[str, Any]]) -> None:
    """The location's rules become exactly `items`. In a group it keeps following the group wherever that gives the
    same list: first only the rules that differ from the group become its own, then also those it changed before or
    changes now, and at last whatever the order needs."""
    from apps.rules.api import RuleItemIn, RulesIn, _rules_out, save_rules

    wanted = [RuleItemIn(**item) for item in items]
    by_code = {item.code: item for item in wanted}
    differs, touched = set(), set()
    for now in _rules_out(_scope(ctx, location)).items:
        item, group = by_code[now.code], now.group_value
        if group is None or signature([item]) != _group_signature(now.code, group):
            differs.add(now.code)
        if now.source == "location" or signature([item]) != signature([now]):
            touched.add(now.code)
    for own in (differs, differs | touched, None):
        save_rules(
            _scope(ctx, location), RulesIn(items=wanted, local_overrides=sorted(own) if own is not None else None)
        )
        if signature(current_items(ctx, location)) == signature(wanted):
            return
    raise HttpError(409, STALE.format(name=location.name))


def _group_signature(code: str, group) -> list[list]:
    from apps.rules.api import RuleItemIn

    return signature([RuleItemIn(code=code, enabled=group.enabled, is_hard=group.is_hard, params=group.params)])
