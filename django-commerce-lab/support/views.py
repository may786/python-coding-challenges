from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from .forms import ResolveForm, TicketForm
from .models import Ticket


@login_required
@require_http_methods(["GET", "POST"])
def create_ticket(request):
    form = TicketForm(request.POST if request.method == "POST" else None, customer=request.user)
    if request.method == "POST" and form.is_valid():
        ticket = form.save(commit=False)
        ticket.customer = request.user
        ticket.save()
        messages.success(request, "Support request created.")
        return redirect("support:detail", pk=ticket.pk)
    return render(request, "support/create.html", {"form": form})


@login_required
@require_GET
def tickets(request):
    page = Paginator(Ticket.objects.filter(customer=request.user), 20).get_page(request.GET.get("page"))
    return render(request, "support/list.html", {"page": page})


@login_required
@require_GET
def ticket_detail(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk, customer=request.user)
    return render(request, "support/detail.html", {"ticket": ticket})


@staff_member_required
@require_GET
def staff_queue(request):
    page = Paginator(Ticket.objects.filter(status=Ticket.Status.OPEN).select_related("customer", "order"), 20).get_page(request.GET.get("page"))
    return render(request, "support/staff.html", {"page": page})


@staff_member_required
@require_POST
def resolve_ticket(request, pk):
    get_object_or_404(Ticket, pk=pk)
    form = ResolveForm(request.POST)
    if form.is_valid():
        updated = Ticket.objects.filter(pk=pk, status=Ticket.Status.OPEN).update(
            response=form.cleaned_data["response"], status=Ticket.Status.RESOLVED)
        if updated:
            messages.success(request, "Ticket resolved.")
        else:
            messages.error(request, "Ticket is already resolved.")
    else:
        messages.error(request, "Provide a response of at most 2,000 characters.")
    return redirect("support:staff")
