from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render

from consultations.forms import ConsultationForm
from consultations.models import Consultation
from medecins.forms import MedecinForm
from medecins.models import Medecin
from patients.forms import PatientForm
from patients.models import Patient
from rendezvous.forms import RendezVousForm
from rendezvous.models import RendezVous
from salles.forms import SalleForm
from salles.models import Salle


ROLE_HOME = {
    "admin": "admin_dashboard",
    "reception": "reception_dashboard",
    "medecin": "medecin_dashboard",
}


def _role(request):
    if not request.user.is_authenticated:
        return ""
    if request.user.is_superuser:
        return "admin"
    return getattr(getattr(request.user, "profil_clinique", None), "role", "")


def _role_required(request, *roles):
    role = _role(request)
    return request.user.is_superuser or role in roles


def _redirect_role(request):
    return redirect(ROLE_HOME.get(_role(request), "login_page"))


def login_page(request):
    if request.user.is_authenticated:
        return _redirect_role(request)
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        user_obj = User.objects.filter(email=email).first() or User.objects.filter(username=email).first()
        username = user_obj.username if user_obj else email
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return _redirect_role(request)
        messages.error(request, "Email ou mot de passe incorrect.")
    return render(request, "auth/login.html")


def logout_page(request):
    logout(request)
    return redirect("login_page")


@login_required
def dashboard(request):
    return _redirect_role(request)


def _stats():
    return {
        "patients_count": Patient.objects.count(),
        "medecins_count": Medecin.objects.count(),
        "rendezvous_count": RendezVous.objects.count(),
        "consultations_count": Consultation.objects.count(),
        "salles_count": Salle.objects.count(),
        "rdv_planifies": RendezVous.objects.filter(statut="planifie").count(),
        "rdv_confirmes": RendezVous.objects.filter(statut="confirme").count(),
    }


@login_required
def admin_dashboard(request):
    if not _role_required(request, "admin"):
        return _redirect_role(request)
    return render(request, "admin_app/dashboard.html", _stats())


@login_required
def reception_dashboard(request):
    if not _role_required(request, "reception", "admin"):
        return _redirect_role(request)
    return render(request, "reception_app/dashboard.html", _stats())


@login_required
def medecin_dashboard(request):
    if not _role_required(request, "medecin", "admin"):
        return _redirect_role(request)
    return render(request, "medecin_app/dashboard.html", _stats())


def _columns(model):
    names = []
    for field in model._meta.fields:
        if field.name not in ("id", "date_creation", "date_modification"):
            names.append(field.name)
    return names[:7]


def _cell(obj, name):
    if hasattr(obj, f"get_{name}_display"):
        return getattr(obj, f"get_{name}_display")()
    return getattr(obj, name)


@login_required
def crud_list(request, role, module):
    model, form_class, title, base, prefix, allowed = CRUD[module]
    if not _role_required(request, *allowed):
        return _redirect_role(request)
    q = request.GET.get("q", "").strip()
    objects = model.objects.all()
    if q:
        from django.db.models import Q
        query = Q()
        for field in ("nom", "prenom", "email", "telephone", "motif", "statut", "specialite"):
            if any(f.name == field for f in model._meta.fields):
                query |= Q(**{f"{field}__icontains": q})
        if query:
            objects = objects.filter(query)
    columns = _columns(model)
    rows = [{"object": obj, "cells": [_cell(obj, col) for col in columns]} for obj in objects[:200]]
    return render(
        request,
        "forms/list.html",
        {
            "base_template": base,
            "title": title,
            "rows": rows,
            "columns": columns,
            "create_url": f"{prefix}_{module}_create",
            "edit_url": f"{prefix}_{module}_edit",
            "delete_url": f"{prefix}_{module}_delete",
            "q": q,
        },
    )


@login_required
def crud_create(request, role, module):
    model, form_class, title, base, prefix, allowed = CRUD[module]
    if not _role_required(request, *allowed):
        return _redirect_role(request)
    form = form_class(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{title} ajoute.")
        return redirect(f"{prefix}_{module}_list")
    return render(request, "forms/form.html", {"base_template": base, "title": f"Nouveau - {title}", "form": form})


@login_required
def crud_edit(request, role, module, pk):
    model, form_class, title, base, prefix, allowed = CRUD[module]
    if not _role_required(request, *allowed):
        return _redirect_role(request)
    obj = get_object_or_404(model, pk=pk)
    if isinstance(obj, Consultation) and obj.terminee:
        messages.error(request, "Cette consultation terminee est en lecture seule.")
        return redirect(f"{prefix}_{module}_list")
    form = form_class(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"{title} modifie.")
        return redirect(f"{prefix}_{module}_list")
    return render(request, "forms/form.html", {"base_template": base, "title": f"Modifier - {title}", "form": form, "object": obj})


@login_required
def crud_delete(request, role, module, pk):
    model, form_class, title, base, prefix, allowed = CRUD[module]
    if not _role_required(request, *allowed):
        return _redirect_role(request)
    obj = get_object_or_404(model, pk=pk)
    if isinstance(obj, RendezVous) and obj.archived:
        messages.error(request, "Ce rendez-vous est archive et en lecture seule.")
        return redirect(f"{prefix}_{module}_list")
    if isinstance(obj, Consultation) and obj.terminee:
        messages.error(request, "Cette consultation terminee ne peut pas etre supprimee.")
        return redirect(f"{prefix}_{module}_list")
    if request.method == "POST":
        obj.delete()
        messages.success(request, f"{title} supprime.")
        return redirect(f"{prefix}_{module}_list")
    return render(request, "forms/confirm_delete.html", {"base_template": base, "title": f"Supprimer - {title}", "object": obj})


CRUD = {
    "patients": (Patient, PatientForm, "Patients", "admin_app/base.html", "admin", ("admin",)),
    "medecins": (Medecin, MedecinForm, "Medecins", "admin_app/base.html", "admin", ("admin",)),
    "rendezvous": (RendezVous, RendezVousForm, "Rendez-vous", "admin_app/base.html", "admin", ("admin",)),
    "salles": (Salle, SalleForm, "Salles", "admin_app/base.html", "admin", ("admin",)),
    "consultations": (Consultation, ConsultationForm, "Consultations", "admin_app/base.html", "admin", ("admin",)),
    "reception_patients": (Patient, PatientForm, "Patients", "reception_app/base.html", "reception", ("reception", "admin")),
    "reception_rendezvous": (RendezVous, RendezVousForm, "Rendez-vous", "reception_app/base.html", "reception", ("reception", "admin")),
    "medecin_patients": (Patient, PatientForm, "Patients", "medecin_app/base.html", "medecin", ("medecin", "admin")),
    "medecin_rendezvous": (RendezVous, RendezVousForm, "Rendez-vous", "medecin_app/base.html", "medecin", ("medecin", "admin")),
    "medecin_consultations": (Consultation, ConsultationForm, "Consultations", "medecin_app/base.html", "medecin", ("medecin", "admin")),
}
