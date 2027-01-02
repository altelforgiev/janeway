from django.contrib import messages
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

from journal.models import Issue
from security.decorators import editor_user_required, has_journal

from plugins.bte_cover_credit.forms import IssueCoverCreditForm
from plugins.bte_cover_credit.models import IssueCoverCredit


def _rows(journal, bound_issue_id=None, bound_form=None):
    issues = (
        Issue.objects.filter(journal=journal)
        .select_related("issue_type")
        .prefetch_related(
            Prefetch(
                "bte_cover_credit",
                queryset=IssueCoverCredit.objects.all(),
            )
        )
        .order_by("-date", "-pk")
    )
    rows = []
    for issue in issues:
        credit = getattr(issue, "bte_cover_credit", None)
        if bound_issue_id == issue.pk and bound_form is not None:
            form = bound_form
        else:
            form = IssueCoverCreditForm(instance=credit)
        # unique field ids/labels when several forms are on one page
        form.prefix = "issue{0}".format(issue.pk)
        rows.append({"issue": issue, "credit": credit, "form": form})
    return rows


@require_http_methods(["GET", "POST"])
@has_journal
@editor_user_required
def manager(request):
    """List the journal's issues, one cover-credit form per issue."""
    if request.method == "POST":
        try:
            issue_id = int(request.POST.get("issue_id") or 0)
        except (TypeError, ValueError):
            issue_id = 0
        issue = get_object_or_404(Issue, pk=issue_id, journal=request.journal)
        credit = IssueCoverCredit.objects.filter(issue=issue).first()
        form = IssueCoverCreditForm(request.POST, instance=credit)
        form.prefix = "issue{0}".format(issue.pk)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.issue = issue
            obj.save()
            messages.add_message(
                request,
                messages.SUCCESS,
                _("Cover photo credit saved for %(issue)s.")
                % {"issue": issue.display_title},
            )
            return redirect(request.path)
        rows = _rows(request.journal, issue.pk, form)
    else:
        rows = _rows(request.journal)

    return render(
        request,
        "bte_cover_credit/manager.html",
        {"rows": rows},
    )
