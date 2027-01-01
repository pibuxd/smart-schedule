"""Copying rows before they are deleted, and putting them back.

`taken` reads everything a delete is about to take: the rows named and whatever goes with them (Django's own
collector, so it is exactly what `.delete()` would remove), plus the links other rows lose (`SET_NULL`). `Watch` notes
rows a deletion changes without deleting them. `put_back` inserts the copied rows with the ids they had; a row that
points at something gone meanwhile comes back without that link, or not at all when it cannot exist without it.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, time

from django.apps import apps
from django.core import serializers
from django.core.serializers.json import DjangoJSONEncoder
from django.db import DEFAULT_DB_ALIAS, connection, models
from django.db.models.deletion import Collector


def label(model) -> str:
    return model._meta.label_lower


class _Exact(DjangoJSONEncoder):
    """Django's encoder cuts a moment to milliseconds; a restored row has the very moment it had."""

    def default(self, o):
        if isinstance(o, datetime | time):
            return o.isoformat()
        return super().default(o)


def plain(value):
    """A field's value as JSON keeps it; `Field.to_python` reads it back."""
    return json.loads(json.dumps(value, cls=_Exact))


def _copied(model, pks) -> list[dict]:
    """Whole rows, read again: the collector loads only the columns it needs."""
    names = [f.name for f in model._meta.local_concrete_fields if not f.primary_key]
    rows = model._base_manager.filter(pk__in=pks).order_by("pk")
    return plain(serializers.serialize("python", rows, fields=names))


@dataclass
class Taken:
    rows: list[dict] = field(default_factory=list)
    # Links from rows that stay: {"model", "pk", "field", "was"}.
    nulled: list[dict] = field(default_factory=list)

    def ids(self, model) -> set[str]:
        return {str(row["pk"]) for row in self.rows if row["model"] == label(model)}

    def needs(self, *models_) -> list[str]:
        """Ids of rows of these models that the copied rows point at and that are not copied themselves."""
        have = {(row["model"], str(row["pk"])) for row in self.rows}
        wanted = set()
        for row in self.rows:
            for fk in links(apps.get_model(row["model"])):
                value = row["fields"].get(fk.name)
                outside = (label(fk.related_model), str(value)) not in have
                if value is not None and fk.related_model in models_ and outside:
                    wanted.add(str(value))
        return sorted(wanted)


def taken(groups: Iterable[Iterable[models.Model]]) -> Taken:
    """What deleting these rows takes, group after group in the order the caller deletes them (a group is rows of one
    model). Call it right before deleting, under the same locks."""
    collector = Collector(using=DEFAULT_DB_ALIAS, force_collection=True)
    for group in groups:
        rows = list(group)
        if rows:
            collector.collect(rows)
    gone: dict = defaultdict(set)
    for model, instances in collector.data.items():
        gone[model].update(obj.pk for obj in instances)
    for queryset in collector.fast_deletes:
        gone[queryset.model].update(queryset.values_list("pk", flat=True))
    result = Taken()
    for model, pks in gone.items():
        if pks:
            result.rows += _copied(model, pks)
    for (fk, _value), batches in collector.field_updates.items():
        model = fk.model
        pks = {obj.pk for batch in batches for obj in batch} - gone[model]
        for pk, was in model._base_manager.filter(pk__in=pks).values_list("pk", fk.attname):
            if was is not None:
                result.nulled.append({"model": label(model), "pk": str(pk), "field": fk.attname, "was": str(was)})
    return result


class Watch:
    """Rows a deletion changes besides deleting others (a status, a date): read before and after, so that restoring can
    set them back, and can tell when somebody has changed them again since."""

    def __init__(self) -> None:
        self._before: dict = {}

    def add(self, rows: Iterable[models.Model], *names: str) -> None:
        for obj in rows:
            self._before[(type(obj), obj.pk)] = {name: plain(getattr(obj, name)) for name in names}

    def changes(self) -> list[dict]:
        """{"model", "pk", "was", "now"} for each watched row that is still there and differs."""
        result = []
        by_model: dict = defaultdict(list)
        for model, pk in self._before:
            by_model[model].append(pk)
        for model, pks in by_model.items():
            for obj in model._base_manager.filter(pk__in=pks).order_by("pk"):
                was = self._before[(model, obj.pk)]
                now = {name: plain(getattr(obj, name)) for name in was}
                if now != was:
                    result.append({"model": label(model), "pk": str(obj.pk), "was": was, "now": now})
        return result


def every_field(model) -> list[str]:
    return [f.attname for f in model._meta.local_concrete_fields if not f.primary_key]


class Taking:
    """What one deletion takes, gathered while it goes on: rows copied right before they are deleted (`take`), rows it
    changes and keeps (`changing`) and rows it makes (`making`). A caller that cannot tell beforehand which rows go
    may copy more: `payload` keeps only the ones that are gone by then."""

    def __init__(self) -> None:
        self._rows: dict = {}
        self._nulled: list[dict] = []
        self._watch = Watch()
        self._made: list[tuple] = []

    def take(self, *groups: Iterable[models.Model]) -> None:
        got = taken(groups)
        for row in got.rows:
            self._rows.setdefault((row["model"], str(row["pk"])), row)
        self._nulled += [link for link in got.nulled if link not in self._nulled]

    def changing(self, rows: Iterable[models.Model], *names: str) -> None:
        rows = list(rows)
        if rows:
            self._watch.add(rows, *(names or every_field(type(rows[0]))))

    def making(self, rows: Iterable[models.Model]) -> None:
        self._made += [(type(obj), obj.pk) for obj in rows]

    def gone(self) -> Taken:
        """The copied rows that are deleted by now, and the links that are empty by now."""
        by_model: dict = defaultdict(list)
        for name, pk in self._rows:
            by_model[name].append(pk)
        there = set()
        for name, pks in by_model.items():
            found = apps.get_model(name)._base_manager.filter(pk__in=pks).values_list("pk", flat=True)
            there |= {(name, str(pk)) for pk in found}
        result = Taken(rows=[row for key, row in self._rows.items() if key not in there])
        for link in self._nulled:
            model = apps.get_model(link["model"])
            if model._base_manager.filter(pk=link["pk"], **{f"{link['field']}__isnull": True}).exists():
                result.nulled.append(link)
        return result

    def payload(self, **state) -> dict:
        gone = self.gone()
        made: dict = defaultdict(list)
        for model, pk in self._made:
            made[model].append(pk)
        return {
            "rows": gone.rows,
            "nulled": gone.nulled,
            "changed": self._watch.changes(),
            "made": [row for model, pks in made.items() for row in _copied(model, pks)],
            "state": plain(state),
        }


def unmake(made: list[dict]) -> None:
    """Rows a deletion made go again, where nobody has changed them since."""
    for row in made:
        model = apps.get_model(row["model"])
        now = _copied(model, [row["pk"]])
        if now and now[0]["fields"] == row["fields"]:
            model._base_manager.filter(pk=row["pk"]).delete()


def set_back(changes: list[dict]) -> list[dict]:
    """Give the watched rows the values they had. A row that is gone, or that somebody has changed since the deletion,
    is left as it is and returned: the newer change wins."""
    left = []
    for change in changes:
        model = apps.get_model(change["model"])
        obj = model._base_manager.filter(pk=change["pk"]).first()
        if obj is None or any(plain(getattr(obj, name)) != value for name, value in change["now"].items()):
            left.append(change)
            continue
        for name, value in change["was"].items():
            setattr(obj, name, model._meta.get_field(name).to_python(value))
        models.Model.save_base(obj, raw=True, update_fields=list(change["was"]))
    return left


def relink(nulled: list[dict]) -> None:
    """Links that the deletion emptied point at the restored rows again, where the row is still there and nobody has
    linked it to something else."""
    for link in nulled:
        model = apps.get_model(link["model"])
        fk = next(f for f in model._meta.concrete_fields if f.attname == link["field"])
        target = fk.related_model._base_manager.filter(pk=link["was"])
        if target.exists():
            model._base_manager.filter(pk=link["pk"], **{f"{fk.attname}__isnull": True}).update(
                **{fk.attname: link["was"]}
            )


def links(model) -> list:
    return [f for f in model._meta.local_concrete_fields if f.is_relation and (f.many_to_one or f.one_to_one)]


@dataclass
class Back:
    """Rows ready to insert, after the ones that cannot come back were taken out."""

    rows: list[models.Model]
    # Rows left out because what they cannot exist without is gone (model label -> how many).
    dropped: Counter = field(default_factory=Counter)
    # Rows that come back without a link: (row, the foreign key's attname).
    emptied: list[tuple[models.Model, str]] = field(default_factory=list)

    def of(self, model) -> list:
        return [row for row in self.rows if type(row) is model]

    def insert(self) -> None:
        for obj in self.rows:
            # As they were: no validation of ours, no dates set to now, never over a row that is there.
            models.Model.save_base(obj, raw=True, force_insert=True)
        # Foreign keys are checked at commit; ask now, while the caller can still say why it did not work.
        connection.check_constraints()


def loaded(rows: list[dict], company_id, emptied: Iterable[dict] = ()) -> Back:
    """The copied rows as model instances, without the ones that point at rows gone since: an optional link comes back
    empty, a row that needs the link is left out, and so is whatever needed that row. `emptied`: links that were taken
    out of the copy already, because the person deleted their account ({"model", "pk", "field"})."""
    objs = [item.object for item in serializers.deserialize("python", rows)]
    for obj in objs:
        if getattr(obj, "company_id", company_id) != company_id:
            raise ValueError("A copied row belongs to another company.")
    back = Back(rows=objs)
    by_key = {(label(type(obj)), str(obj.pk)): obj for obj in objs}
    for link in emptied:
        if (obj := by_key.get((link["model"], link["pk"]))) is not None:
            back.emptied.append((obj, link["field"]))
    while True:
        here = {(type(obj), obj.pk) for obj in back.rows}
        outside: dict = defaultdict(set)
        for obj in back.rows:
            for fk in links(type(obj)):
                value = getattr(obj, fk.attname)
                if value is not None and (fk.related_model, value) not in here:
                    outside[fk.related_model].add(value)
        there = {
            (model, pk)
            for model, pks in outside.items()
            for pk in model._base_manager.filter(pk__in=pks).values_list("pk", flat=True)
        }
        kept = []
        for obj in back.rows:
            lost = False
            for fk in links(type(obj)):
                value = getattr(obj, fk.attname)
                target = (fk.related_model, value)
                if value is None or target in here or target in there:
                    continue
                if fk.null:
                    setattr(obj, fk.attname, None)
                    back.emptied.append((obj, fk.attname))
                else:
                    lost = True
            if lost:
                back.dropped[label(type(obj))] += 1
            else:
                kept.append(obj)
        if len(kept) == len(back.rows):
            return back
        back.rows = kept
