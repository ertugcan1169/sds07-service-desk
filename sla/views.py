from django.contrib import messages
from django.shortcuts import redirect, render

from accounts.decorators import role_required
from accounts.models import User

from .forms import SLAPolicyForm
from .models import SLAPolicy


def _ensure_policies_exist():
    for priority, (resp_h, res_h) in SLAPolicy.DEFAULT_TARGETS.items():
        SLAPolicy.objects.get_or_create(
            priority=priority,
            defaults={"response_hours": resp_h, "resolution_hours": res_h},
        )


@role_required(User.Role.ADMIN)
def policy_list(request):
    _ensure_policies_exist()
    order = [
        SLAPolicy.Priority.CRITICAL,
        SLAPolicy.Priority.HIGH,
        SLAPolicy.Priority.MEDIUM,
        SLAPolicy.Priority.LOW,
    ]
    policies_by_prio = {p.priority: p for p in SLAPolicy.objects.all()}
    policies = [policies_by_prio[prio] for prio in order if prio in policies_by_prio]

    if request.method == "POST":
        forms = [SLAPolicyForm(request.POST, instance=p, prefix=p.priority) for p in policies]
        if all(f.is_valid() for f in forms):
            for f in forms:
                f.save()
            messages.success(
                request,
                "SLA policies updated. New deadlines apply to newly created or reprioritized tickets.",
            )
            return redirect("sla:policy_list")
        messages.error(request, "Please correct the errors below.")
    else:
        forms = [SLAPolicyForm(instance=p, prefix=p.priority) for p in policies]

    rows = list(zip(policies, forms))
    return render(request, "sla/policy_list.html", {"rows": rows})
