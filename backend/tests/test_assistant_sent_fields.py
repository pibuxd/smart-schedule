"""Every field of the answers the assistant reads is a decision: the model may read it, or it stays on the server
(docs/plan.md 90). A new field of the API fails here until it is on one of the two lists of `sent_fields.py`."""

import pytest

from apps.assistant import tools
from apps.assistant.sent_fields import KEPT_BACK, SENT, _schemas, answer_of, only_sent

READS = {tool.path for tool in (*tools.EMPLOYEE_TOOLS, *tools.OWNER_TOOLS)}
HOW = "Decide in apps/assistant/sent_fields.py: may the model read it (SENT), or does it stay here (KEPT_BACK)?"


def described_fields() -> tuple[dict[str, set[str]], set[tuple[str, str]]]:
    """Schema -> fields, for every answer the assistant reads; and the fields that are objects of any content."""
    schemas = _schemas()
    found, free = {}, set()

    def walk(node: dict, where: tuple[str, str]):
        for option in node.get("anyOf", []):
            walk(option, where)
        if "items" in node:
            walk(node["items"], where)
        elif "$ref" in node:
            name = node["$ref"].rsplit("/", 1)[-1]
            if name not in found and "properties" in schemas[name]:
                found[name] = set(schemas[name]["properties"])
                for field, about in schemas[name]["properties"].items():
                    walk(about, (name, field))
        elif node.get("type") == "object":
            free.add(where)

    for read in READS:
        assert answer_of(read), f"{read} is not a GET endpoint with a described answer"
        walk(answer_of(read), (read, ""))
    return found, free


def test_every_field_of_an_answer_is_decided():
    found, _ = described_fields()

    undecided = {
        f"{name}.{field}"
        for name, fields in found.items()
        for field in fields - SENT.get(name, frozenset()) - KEPT_BACK.get(name, frozenset())
    }
    assert undecided == set(), HOW


def test_the_lists_name_only_what_exists():
    found, _ = described_fields()

    for decided in (SENT, KEPT_BACK):
        gone = {f"{name}.{field}" for name, fields in decided.items() for field in fields - found.get(name, set())}
        assert gone == set(), "These fields are no longer in the API: take them off the list."
    both = {name: SENT.get(name, frozenset()) & fields for name, fields in KEPT_BACK.items()}
    assert {name: fields for name, fields in both.items() if fields} == {}


def test_only_the_parameters_of_rules_go_as_a_whole():
    """An object without described fields would let anything through."""
    _, free = described_fields()

    assert free == {("RuleItemOut", "params"), ("RuleValueOut", "params")}


@pytest.mark.parametrize("fields", list(SENT.values()))
def test_no_number_of_a_phone_or_an_account_is_ever_sent(fields):
    assert not {field for field in fields if "phone" in field or "account" in field or "email" in field}


def test_a_field_nobody_decided_about_stays_on_the_server():
    person = {"id": "1", "first_name": "Ewa", "phone": "+48600000000", "bank_account": "PL00", "diet": "wegańska"}

    assert only_sent("/api/locations/{location_id}/employees", [person]) == [{"id": "1", "first_name": "Ewa"}]
    note = {"id": "2", "link": "/x", "new": {"a": 1}}
    news = only_sent("/api/me/notifications", {"unread": 1, "notifications": [note]})
    assert news == {"unread": 1, "notifications": [{"id": "2"}]}
    assert only_sent("/api/nothing", {"name": "Ewa"}) is None
