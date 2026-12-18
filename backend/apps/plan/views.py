"""Module: plan / the API of the LC plan.
Scope: decisions D31, D32; docs/api/LC_PLAN_API.md
"""

from operator import itemgetter

from django.db import transaction
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.api import get_or_404
from apps.core.audit import history_for
from apps.core.auditlog import sentence
from apps.core.engines.commands import refuse
from apps.core.errors import InvalidTransition, ValidationFailed
from apps.core.names import display_name
from apps.core.roles import Area, can_change, can_view, require_change, require_view
from apps.core.values import record_id
from apps.plan import hooks
from apps.plan.answers import answer_change
from apps.plan.edit import change_line
from apps.plan.lines import line_named, live_lines
from apps.plan.locks import lock_plan, named_trades
from apps.plan.models import PlanChange, PlanVersion
from apps.plan.shapes import Page, change_view, columns_view, line_view, version_view, waiting_columns
from apps.plan.versions import map_columns, use_version, version_to_map
from apps.trades.models import Trade

# Most lines one request can link.
LINK_MAX = 50
# Versions shown on the screen.
VERSIONS_MAX = 100


def differences_of(item, trade: Trade, confirmed: bool, user) -> str:
    """Purpose:  Link one line to a trade.
    Inputs:   item - the line as sent; trade; confirmed - the user saw the differences; user.
    Output:   "" when linked; what differs when the user must confirm first.
    Errors:   NotFound; InvalidTransition when the line is locked.
    Security: none.
    Scope:    decisions D31, D42
    """
    # Like any other change: history, quote request and draft come with it.
    try:
        # Linked.
        change_line(line_named(item), {"trade": trade.pk}, user, confirmed)
    except InvalidTransition as error:  # failure path
        # Only this one is a question.
        if error.code != hooks.DIFFERS:
            # Any other stops the action.
            raise
        # The question.
        return error.message
    # Done.
    return ""


def chosen_lines(chosen) -> list:
    """Purpose:  Check the list of lines to link.
    Inputs:   chosen - as sent.
    Output:   the list.
    Errors:   ValidationFailed.
    Security: OWASP A04 - at most 50 lines.
    Scope:    decisions D31, D32
    """
    # A short list of ids.
    if not isinstance(chosen, list) or not 0 < len(chosen) <= LINK_MAX:
        # Plain message.
        raise ValidationFailed(code="LINES_INVALID", message="Choose the LC lines to link.")
    # Fine.
    return chosen


def link_lines(body: dict, user) -> str:
    """Purpose:  Action linkLines: link free lines to a trade.
    Inputs:   body - {trade, lines, confirm?}; user.
    Output:   sentence for the user.
    Errors:   ValidationFailed, NotFound; InvalidTransition when a line is locked or an approved quote does
              not fit.
    Security: none.
    Scope:    decisions D31, D42
    """
    # The trade.
    trade = get_or_404(Trade.objects.all(), record_id(body["trade"]))
    # The chosen lines.
    chosen = chosen_lines(body["lines"])
    # Each one; the questions of all of them together.
    questions = [differences_of(item, trade, is_confirmed(body), user) for item in chosen]
    # Something to confirm.
    if any(questions):
        # All differences.
        refuse(" ".join(filter(None, questions)), code=hooks.DIFFERS)
    # For the user.
    return f"{len(chosen)} LC lines linked to {trade}."


def is_confirmed(body: dict) -> bool:
    """Purpose:  Say whether the user saw the differences and confirmed.
    Inputs:   body - the request.
    Output:   True only for a real yes.
    Errors:   none.
    Security: none.
    Scope:    decisions D31, D32
    """
    # Exactly true.
    return body.get("confirm") is True


def edit_line(body: dict, user) -> str:
    """Purpose:  Action changeLine.
    Inputs:   body - {line, changes, confirm?}; user.
    Output:   sentence for the user.
    Errors:   see edit.change_line.
    Security: none.
    Scope:    decisions D31, D32
    """
    # The line and its new values.
    return change_line(line_named(body["line"]), body["changes"], user, is_confirmed(body))


# Action name: the right it needs, its required keys and its handler.
ACTIONS = {
    "changeLine": (Area.LC_PLAN, ("line", "changes"), edit_line),
    "linkLines": (Area.LC_PLAN, ("trade", "lines"), link_lines),
    "answerChange": (Area.LC_PLAN, ("change", "yes"), answer_change),
    "mapColumns": (Area.GO_AHEAD, ("version", "sheet", "columns"), map_columns),
    "useVersion": (Area.GO_AHEAD, ("version",), use_version),
}


def changes_now() -> list[dict]:
    """Purpose:  The change list of the version in use.
    Inputs:   none.
    Output:   rows of the Change shape.
    Errors:   none.
    Security: none.
    Scope:    decision D31
    """
    # With what each row shows.
    rows = PlanChange.objects.filter(version__status=PlanVersion.Status.IN_USE).select_related(
        "line__supplier", "line__trade__supplier", "line__nomination"
    )
    # Shape.
    return [change_view(change) for change in rows]


def plan_view(user) -> dict:
    """Purpose:  The whole LC plan for the screen.
    Inputs:   user - who asks.
    Output:   versions, lines, changes and the column question.
    Errors:   none.
    Security: the sample rows of a file go only to users who may choose the columns.
    Scope:    decisions D31, D32
    """
    # What every line needs.
    page = Page(user)
    # Versions, newest first.
    versions = PlanVersion.objects.select_related("extraction")[:VERSIONS_MAX]
    # Changes of the version in use.
    changes = changes_now()
    # The screen.
    return {
        "versions": [version_view(version) for version in versions],
        "lines": [line_view(line, page) for line in live_lines()],
        "changes": changes,
        "openQuestions": len(list(filter(None, map(itemgetter("question"), changes)))),
        "columns": waiting_columns() if can_change(user, Area.GO_AHEAD) else None,
    }


@api_view(["GET"])
def plan(request: Request) -> Response:
    """Purpose:  GET /api/plan.
    Inputs:   request - the signed-in user.
    Output:   the plan.
    Errors:   AccessDenied.
    Security: OWASP A01 - needs the plan view right.
    Scope:    decision D31
    """
    # View right.
    require_view(request.user, Area.LC_PLAN)
    # Whole plan.
    return Response(plan_view(request.user))


@api_view(["GET"])
def version_columns(request: Request, pk: int) -> Response:
    """Purpose:  GET /api/plan/versions/{id}/columns: the sample rows and the column choice of a version.
    Inputs:   request; pk - the version.
    Output:   the Columns shape.
    Errors:   AccessDenied; NotFound; InvalidTransition for an older version.
    Security: OWASP A01 - needs the right to choose the columns.
    Scope:    decision D43
    """
    # Their right.
    require_change(request.user, Area.GO_AHEAD)
    # The waiting version, or the one in use.
    return Response(columns_view(version_to_map(pk)))


@api_view(["GET"])
def line_detail(request: Request, pk: int) -> Response:
    """Purpose:  GET /api/plan/lines/{id}: one line with its history.
    Inputs:   request; pk - the line.
    Output:   the line and its history, newest first.
    Errors:   AccessDenied; NotFound.
    Security: OWASP A01 - needs the plan view right; quote values also need the financing view right.
    Scope:    decision D32
    """
    # View right.
    require_view(request.user, Area.LC_PLAN)
    # The line.
    line = line_named(pk)
    # Quote values are for those who may see the financing.
    financing = can_view(request.user, Area.FINANCING)
    # Who did what and when.
    history = [
        {
            "t": entry.created_at.isoformat(timespec="minutes"),
            "who": display_name(entry.actor) or "System",
            "what": sentence(entry, financing),
        }
        for entry in history_for([line]).order_by("-created_at", "-pk")[:200]
    ]
    # Both.
    return Response(line_view(line, Page(request.user)) | {"history": history})


@api_view(["POST"])
def plan_action(request: Request) -> Response:
    """Purpose:  POST /api/plan/actions: run one action on the plan.
    Inputs:   request - body with type and the action's keys.
    Output:   the plan after it, with the action's message.
    Errors:   ValidationFailed for an unknown action or a missing key; AccessDenied; the action's own.
    Security: OWASP A01 - each action names the right it needs; all or nothing.
    Scope:    decisions D31, D32
    """
    # An object with a known action.
    body = request.data if isinstance(request.data, dict) else {}
    # Right, keys and handler.
    area, needed, handler = ACTIONS.get(str(body.get("type", "")), (None, (), None))
    # Unknown, or incomplete.
    if handler is None or any(key not in body for key in needed):
        # Plain message.
        raise ValidationFailed(
            code="PLAN_ACTION_INVALID", message="This action is not known or not complete."
        )
    # Right for this action.
    require_change(request.user, area)
    # All or nothing.
    with transaction.atomic():
        # Nobody else changes the plan or these trades now.
        lock_plan(*named_trades(body))
        # Run it.
        message = handler(body, request.user)
        # One quote request for all lines that became complete.
        hooks.run_finished(request.user)
    # New state.
    return Response(plan_view(request.user) | {"message": message})
