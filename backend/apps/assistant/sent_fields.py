"""What the model may read of the app's answers: a list of allowed fields, not of forbidden ones (docs/plan.md 90).

Every read of the assistant is an existing `GET /api/...` endpoint made for a screen (`tools.py`). Each field of its
answer is either in `SENT` or in `KEPT_BACK`, by the name of its schema. A field in neither never leaves the server, and
`tests/test_assistant_sent_fields.py` fails until somebody decides. So a new field of the API is a decision here:

- does the model need it to answer the person who may see it on the screen? Then `SENT`;
- is it a phone or account number, somebody's private matter or only something for the screen? Then `KEPT_BACK`.

A new kind of personal data in `SENT` also changes the privacy policy (CLAUDE.md, "Store release").
"""

import logging
import re
from functools import cache
from typing import Any

logger = logging.getLogger(__name__)

_SENT = {
    "AgreedRuleOut": "code label enabled is_hard details changed",
    "ArrangedOut": "start end",
    "AskedOut": "text question",
    "AvailabilityDayOut": "date state from_time to_time from_time_2 to_time_2 one_shift",
    "AvailabilityGridOut": "period employees",
    "AvailabilityPeriodOut": "id location_name start end status deadline editable assistant_reads",
    "AvailableOfferOut": "id shift offered_by_name away my_claim_id my_claim_status at_once",
    "CalendarMarksOut": "days lines status",
    "CandidateOut": (
        "employee_id name current possible can_force problems clash notes wish hours target_hours max_hours holes "
        "manager_rules employee_requests"
    ),
    "CannotMarkOut": "days from_time to_time hours windows prefer_days one_shift_days dropped whole_day own",
    "ChangeLineOut": "what before after",
    "ChangeRecordOut": "at title location_name changes by_name by_role via",
    # What the schedule said before overtime or a shorter shift (docs/plan.md 98).
    "ChangedFromOut": "start_time end_time difference_minutes by_manager",
    "ChangesOut": "items older_before",
    "DeletionOut": (
        "title location_name via deleted_by_name deleted_at expires_at can_restore restored_at restored_by_name"
    ),
    "DeletionsOut": "waiting earlier",
    "ClaimOut": "id employee_id name home_location_name status created_at problems",
    "ClosureOut": "id date note in_draft in_published",
    "CoworkerOut": "name position_name start_time end_time",
    "DaySetOut": "date staffing_set",
    "DayIn": "date state from_time to_time from_time_2 to_time_2 one_shift",
    "DaysOut": "start end",
    "EmployeeHoursOut": (
        "employee_id name home_location_name shifts total longer shorter by_location elsewhere pay supplements_pay "
        "unpriced_hours"
    ),
    "EmployeeOut": (
        "id first_name last_name position_ids experience position_experience max_hours_month "
        "target_hours_month target_fte is_active is_manager draft_shifts home_location_id home_location_name "
        "is_home published_shifts other_location_names invited invitation_id is_owner"
    ),
    "ExperiencedShortOut": "position_id position_name needed available day shift_name",
    "GridDayOut": "date state from_time to_time from_time_2 to_time_2 one_shift late by_manager",
    "GridEmployeeOut": "id name positions submitted_at submitted_by_manager days late_days",
    "GridPeriodOut": "id location_id location_name start end status deadline requested_at",
    "GroupOut": "id name",
    "HoursChangeOut": (
        "id status employee_id employee_name location_id location_name position_name date planned_start_time "
        "planned_end_time planned_hours start_time end_time hours difference_minutes reason by_manager created_at "
        "decided_at decided_by_name in_advance"
    ),
    "HoursProposalOut": (
        "date start_time end_time planned_start_time planned_end_time difference_minutes location_name "
        "position_name reason sent_status"
    ),
    "HoursReportOut": "month locations rows total pay supplements_pay unpriced_hours latest_month",
    "InstructionOut": "id text active",
    "InstructionsOut": (
        "assistant_enabled items rule_set_id period_id period_label period_requested consumed_at closed rules"
    ),
    "InvitationOut": "id location_id first_name last_name role status position_ids created_at decided_at",
    "JobHoursOut": "year month full three_quarters half",
    "LocationColumnOut": "id name",
    "LocationHoursOut": "location_id hours",
    "LocationOut": (
        "id name address group_id group_name schedule_period availability_deadline_days handover_without_approval "
        "leave_without_approval archived"
    ),
    "LocationSetupOut": "positions shift_types staffing spare_staffing day_sets exceptions closures arranged",
    "LocationSummaryOut": (
        "id name address group_id group_name schedule_period availability_deadline_days handover_without_approval "
        "leave_without_approval archived employees pending_invitations setup_missing period"
    ),
    "ManagerHoursChangesOut": "pending recent waiting",
    "ManagerOfferOut": "id status shift offered_by_name created_at decided_at claims auto_approved",
    "ManagerOffersOut": "offers waiting",
    "ManagerOverviewOut": "company_id company_name role subscription groups locations archived",
    # Without the person's own words (`KEPT_BACK`): the manager's assistant reads what the app understood.
    "ManagerRequestOut": (
        "id employee_id employee_name status summary employee_corrected unread_reason can_reread "
        "manager_priority manager_rejected created_at lasting carried_from ended ended_by"
    ),
    "ManagerShiftOut": "id version_id shift employee_id employee_name started offer_id changed_from hours_report",
    "MonthHoursOut": "month hours pay supplements_pay unpriced_hours",
    "MyAvailabilityOut": "period days submitted_at submitted_by_manager assistant_reads request_month",
    "MyCalendarOut": "start end days locked unpublished period submitted_at submitted_by_manager location_names",
    "MyRequestOut": (
        "id text status summary reply cannot_marks unmarked_days parts notes created_at hours_reports give_away "
        "take_shifts calendar_marks question waiting can_answer exchange lasting can_last carried_from ends_from "
        "ended_by ended closed"
    ),
    "MyScheduleOut": "home_location_name shifts recent published_until published months preparing",
    "MyShiftOut": (
        "id date start_at end_at start_time end_time hours location_name position_name shift_type_name away "
        "coworkers coworker_shifts offer_id offer_status handover_at_once changed_from report can_report hourly_rate "
        "pay supplements"
    ),
    "NamedOut": "id name",
    "NeededArrangedOut": "start end published staffed_hours unstaffed_hours unstaffed_shifts",
    "NeededHoursOut": (
        "location_name date_from date_to shifts hours by_position by_shift closed_days other_staffing_days "
        "shifts_without_hours days_with_spare_sets schedules"
    ),
    "NeededSumOut": "name shifts hours",
    "NotificationOut": "id kind text month created_at read",
    "NotificationsOut": "notifications unread",
    "OfferShiftOut": "date start_time end_time hours location_id location_name position_name shift_type_name",
    "PaySettingsOut": "positions supplements",
    "PeriodOut": (
        "id location_id start end status deadline availability_requested_at published_version_id latest_version_id "
        "latest_version_status active_run_id manual_changes missing_availability experienced_short"
    ),
    "PeriodSummaryOut": (
        "id start end status deadline availability_requested_at submitted missing late_days latest_version_id "
        "latest_version_status active_run_id manual_changes experienced_short"
    ),
    "PersonAvailabilityOut": "id name positions submitted_at submitted_by_manager days late_days locked arranged",
    "PersonalRateOut": "id valid_from hourly_rate employee_id position_id",
    "PositionLevel": "position_id experience",
    "PositionNameOut": "id name",
    "PositionOut": "id name employees",
    "PositionRatesOut": "position_id name rates",
    "PreparingOut": "location_name start end",
    "RateStepOut": "id valid_from hourly_rate",
    "RequestPartOut": "summary calendar_only can_last",
    "RuleItemOut": (
        "code label description good_practice enabled is_hard params param_names source group_value location_only"
    ),
    "RuleResultOut": "code label hard percent broken examples",
    "RuleValueOut": "position enabled is_hard params",
    "RulesOut": "scope scope_id name group positions shift_types items",
    "ScoresOut": (
        "holes slots manager_rules employee_requests stability_changes hard_violations unmeasured_rules "
        "unscored_requests is_complete is_valid notes"
    ),
    "ShiftExplanationOut": "shift summary reasons candidates history",
    "ShiftSupplementOut": "name start_time end_time hours amount",
    "ShiftToGiveOut": "date start_time end_time location_name position_name at_once status",
    "ShiftToTakeOut": "offer_id date start_time end_time location_name position_name offered_by_name at_once status",
    "ShiftTypeOut": "id name kind start_time end_time is_closing",
    "SlotEventOut": "at reason from_name to_name by_name",
    "SpareStaffingCellOut": "weekday staffing_set shift_type_id position_id count experienced start_time end_time",
    "StaffingCellOut": "weekday shift_type_id position_id count experienced start_time end_time",
    "StaffingExceptionOut": "id date shift_type_id position_id count experienced start_time end_time note",
    "SubscriptionOut": "is_active read_only ends_at days_left expiring_soon trial",
    "SubscriptionSummaryOut": "read_only read_only_message never_started trial days_left expiring_soon",
    "SupplementOut": (
        "id name start_time end_time weekdays kind value all_positions position_ids valid_from valid_until"
    ),
    "UnmetRequestOut": "employee_name text kind percent_kept",
    "VersionEmployeeOut": (
        "id name position_ids hours shifts target_hours max_hours active hours_elsewhere home_location_name "
        "hours_total job_fte job_hours hours_missing"
    ),
    "VersionOut": (
        "id number status created_at published_at editable period location_id location_name scores shifts employees "
        "positions hard_problems accepted_problems rules unmet_requests unmet_request_count notes history "
        "restorable deletes today changed_people not_joined with_flex flex_broken flex_broken_elsewhere"
    ),
    "VersionShiftOut": (
        "id date start_time end_time hours shift_type_id shift_type_name position_id position_name employee_id "
        "employee_name pinned manual borrowed wish problems past forced overridden changed_from hours_report "
        "own_hours moved_hours"
    ),
    "VersionSummaryOut": "id number status created_at published_at generated created_by_name restored_from",
    "WaitingHoursOut": "id start_time end_time hours difference_minutes reason",
    "WindowOut": "start end",
}

# Never the numbers of phones and bank accounts, also when somebody asks for them. And what an employee wrote in a
# request never reaches the manager's assistant as written (docs/plan.md 94): the manager reads it on the screen.
_KEPT_BACK = {
    "ChangeRecordOut": "id kind location_id",
    "DeletionOut": "id kind location_id",
    # The weeks of "Godziny" are for the screen: the model asks for days with date_from and date_to.
    "EmployeeHoursOut": "bank_account by_week",
    # `can_…`: what the "Pracownicy" form may change, only the screen needs it.
    "EmployeeOut": "revision phone bank_account other_company can_change_account can_change_phone can_remove",
    # The model reads who has not accepted the invitation from the list of employees.
    "GridEmployeeOut": "invited",
    "HoursChangeOut": "assignment_id",
    "HoursProposalOut": "assignment_id",
    "HoursReportOut": "weeks",
    "InvitationOut": "phone deletion_id",
    # What became of a leave the person asked for in the chat says whether they have one (docs/plan.md 103).
    "LeaveAskOut": "days mark needs_approval status",
    # The first sentence and the order of "Lokale" (docs/plan.md 106); the model has every period of a location.
    "LocationSummaryOut": "next_period not_joined",
    "ManagerOfferOut": "assignment_id",
    "ManagerRequestOut": "text asked exchange",
    # Leave is a person's private matter (docs/plan.md 86): the model reads only "nie mogę" on those days.
    "MyCalendarOut": "leaves leave_askable leave_needs_approval",
    "MyLeaveOut": "id days status own_decision",
    "MyRequestOut": "leave_ask",
    "NotificationOut": "link path",
    "PersonAvailabilityOut": "leave invited",
    # Where a rule is broken and which shifts a request is about (docs/plan.md 106): the screen leads there. The model
    # has the number and the sentences (`examples`).
    "RuleBreachOut": "text employee_id shift_ids together",
    "RuleResultOut": "breaches",
    # Whether the percentages measure anything: the model has `unmeasured_rules`.
    "ScoresOut": "rules_measured requests_measured",
    "ShiftToGiveOut": "assignment_id",
    "UnmetRequestOut": "employee_id shift_ids together",
    "VersionShiftOut": "assignment_id",
    "WeekHoursOut": "start end hours",
}

SENT = {schema: frozenset(fields.split()) for schema, fields in _SENT.items()}
KEPT_BACK = {schema: frozenset(fields.split()) for schema, fields in _KEPT_BACK.items()}


@cache
def _schemas() -> dict[str, dict]:
    from config.api import api

    return api.get_openapi_schema()["components"]["schemas"]


@cache
def answer_of(path: str) -> dict:
    """The schema of what `GET path` answers, from the API's own description ({} when there is no such endpoint).
    `path` as in `ApiTool`: with `{placeholders}`."""
    from config.api import api

    asked = re.sub(r"\{\w+\}", "x", path)
    for template, operations in api.get_openapi_schema()["paths"].items():
        if "get" in operations and re.fullmatch(re.sub(r"\{\w+\}", "[^/]+", template), asked):
            content = operations["get"]["responses"][200].get("content", {})
            return content.get("application/json", {}).get("schema", {})
    return {}


def only_sent(path: str, body: Any) -> Any:
    """What `GET path` answered, with only the fields the model may read."""
    if not (schema := answer_of(path)):
        logger.error("assistant read %s has no described answer", path)
        return None
    return _filtered(body, schema)


def _filtered(value: Any, schema: dict) -> Any:
    if not isinstance(value, dict | list):
        return value
    # "X or null": at most one of the options holds fields.
    options = schema.get("anyOf") or [schema]
    schema = next((option for option in options if "$ref" in option or "items" in option), options[0])
    if isinstance(value, list):
        return [_filtered(item, schema.get("items") or {}) for item in value]
    if "$ref" not in schema:
        return value  # an object without described fields, allowed as a whole (the parameters of a rule)
    name = schema["$ref"].rsplit("/", 1)[-1]
    fields = _schemas()[name].get("properties", {})
    allowed = SENT.get(name, frozenset()) & fields.keys()
    return {key: _filtered(item, fields[key]) for key, item in value.items() if key in allowed}
