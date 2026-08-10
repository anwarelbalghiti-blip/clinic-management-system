from django.contrib.auth import get_user_model
from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from accounts.models import ProfilUtilisateur

from .models import Bureau, LocationBureau, PaiementLocation
from .serializers import BureauSerializer, LocationBureauSerializer, PaiementLocationSerializer
from .services import location_dashboard_stats, send_contrat_created_email


def first_error(errors):
    if isinstance(errors, dict):
        for value in errors.values():
            if isinstance(value, list) and value:
                return str(value[0])
            return first_error(value)
    if isinstance(errors, list) and errors:
        return str(errors[0])
    return str(errors)


def request_user(request):
    account_id = request.GET.get("account_id") or request.data.get("account_id")
    if not account_id:
        return None
    return get_user_model().objects.filter(pk=account_id, is_active=True).first()


def role_of(user):
    if not user:
        return ""
    if user.is_superuser:
        return ProfilUtilisateur.ROLE_ADMIN
    profile = getattr(user, "profil_clinique", None)
    return profile.role if profile else ""


def medecin_of(user):
    return getattr(user, "fiche_medecin", None)


def is_admin(user):
    return role_of(user) == ProfilUtilisateur.ROLE_ADMIN


def is_medecin(user):
    return role_of(user) == ProfilUtilisateur.ROLE_MEDECIN


def forbidden():
    return Response({"error": "Acces refuse pour ce module."}, status=status.HTTP_403_FORBIDDEN)


@api_view(["GET"])
def dashboard_api(request):
    user = request_user(request)
    if not (is_admin(user) or is_medecin(user)):
        return forbidden()
    if is_medecin(user):
        medecin = medecin_of(user)
        contrats = LocationBureau.objects.filter(medecin=medecin, statut=LocationBureau.STATUT_ACTIF)
        paiements_retard = PaiementLocation.objects.filter(contrat__medecin=medecin, statut=PaiementLocation.STATUT_RETARD).count()
        return Response({
            "bureaux_disponibles": "-",
            "bureaux_occupes": "-",
            "contrats_actifs": contrats.count(),
            "revenus_mensuels": "-",
            "paiements_retard": paiements_retard,
        })
    return Response(location_dashboard_stats())


@api_view(["GET", "POST", "PUT", "DELETE"])
def bureaux_api(request, pk=None):
    user = request_user(request)
    if not (is_admin(user) or is_medecin(user)):
        return forbidden()

    if request.method == "GET":
        qs = Bureau.objects.all()
        if is_medecin(user):
            qs = qs.filter(contrats_location__medecin=medecin_of(user)).distinct()
        if pk:
            qs = qs.filter(pk=pk)
            if not qs.exists():
                return Response({"error": "Bureau introuvable."}, status=status.HTTP_404_NOT_FOUND)
            return Response(BureauSerializer(qs.first()).data)
        return Response(BureauSerializer(qs, many=True).data)

    if not is_admin(user):
        return forbidden()

    if request.method == "POST":
        data = request.data.copy()
        data.pop("account_id", None)
        serializer = BureauSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response({"error": first_error(serializer.errors), "fields": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    try:
        bureau = Bureau.objects.get(pk=pk)
    except Bureau.DoesNotExist:
        return Response({"error": "Bureau introuvable."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == "PUT":
        data = request.data.copy()
        data.pop("account_id", None)
        serializer = BureauSerializer(bureau, data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response({"error": first_error(serializer.errors), "fields": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    if request.method == "DELETE":
        if bureau.contrats_location.exists():
            return Response({"error": "Impossible de supprimer un bureau lie a un contrat."}, status=status.HTTP_400_BAD_REQUEST)
        bureau.delete()
        return Response({"deleted": True})

    return Response({"error": "Methode non autorisee."}, status=status.HTTP_405_METHOD_NOT_ALLOWED)



@api_view(["GET"])
def bureaux_disponibles_api(request):
    user = request_user(request)
    if not is_admin(user):
        return forbidden()

    date_debut = request.GET.get("date_debut")
    date_fin = request.GET.get("date_fin")
    exclude_location_id = request.GET.get("exclude_location_id")

    qs = Bureau.objects.exclude(etat=Bureau.ETAT_MAINTENANCE)

    if date_debut and date_fin:
        busy_locations = LocationBureau.objects.filter(
            statut=LocationBureau.STATUT_ACTIF,
            date_debut__lt=date_fin,
            date_fin__gt=date_debut,
        )
        if exclude_location_id:
            busy_locations = busy_locations.exclude(pk=exclude_location_id)

        busy_bureau_ids = busy_locations.values_list("bureau_id", flat=True)
        qs = qs.exclude(id__in=busy_bureau_ids)

    return Response(BureauSerializer(qs.distinct(), many=True).data)
@api_view(["GET", "POST", "PUT", "DELETE"])
def locations_api(request, pk=None):
    user = request_user(request)
    if not (is_admin(user) or is_medecin(user)):
        return forbidden()

    if request.method == "GET":
        qs = LocationBureau.objects.select_related("medecin", "bureau")
        if is_medecin(user):
            qs = qs.filter(medecin=medecin_of(user))
        if pk:
            qs = qs.filter(pk=pk)
            if not qs.exists():
                return Response({"error": "Contrat introuvable."}, status=status.HTTP_404_NOT_FOUND)
            return Response(LocationBureauSerializer(qs.first()).data)
        return Response(LocationBureauSerializer(qs, many=True).data)

    if not is_admin(user):
        return forbidden()

    if request.method == "POST":
        data = request.data.copy()
        data.pop("account_id", None)
        serializer = LocationBureauSerializer(data=data)
        if serializer.is_valid():
            location = serializer.save()
            if location.statut == LocationBureau.STATUT_ACTIF and location.bureau.etat == Bureau.ETAT_DISPONIBLE:
                location.bureau.etat = Bureau.ETAT_OCCUPE
                location.bureau.save(update_fields=["etat", "date_modification"])
            send_contrat_created_email(location)
            return Response(LocationBureauSerializer(location).data, status=status.HTTP_201_CREATED)
        return Response({"error": first_error(serializer.errors), "fields": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    try:
        location = LocationBureau.objects.get(pk=pk)
    except LocationBureau.DoesNotExist:
        return Response({"error": "Contrat introuvable."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == "PUT":
        data = request.data.copy()
        data.pop("account_id", None)
        serializer = LocationBureauSerializer(location, data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response({"error": first_error(serializer.errors), "fields": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    if request.method == "DELETE":
        if location.paiements.exists():
            return Response({"error": "Impossible de supprimer un contrat avec des paiements."}, status=status.HTTP_400_BAD_REQUEST)
        location.delete()
        return Response({"deleted": True})

    return Response({"error": "Methode non autorisee."}, status=status.HTTP_405_METHOD_NOT_ALLOWED)


@api_view(["GET", "POST", "PUT", "DELETE"])
def paiements_api(request, pk=None):
    user = request_user(request)
    if not (is_admin(user) or is_medecin(user)):
        return forbidden()

    if request.method == "GET":
        qs = PaiementLocation.objects.select_related("contrat", "contrat__medecin", "contrat__bureau")
        if is_medecin(user):
            qs = qs.filter(contrat__medecin=medecin_of(user))
        if pk:
            qs = qs.filter(pk=pk)
            if not qs.exists():
                return Response({"error": "Paiement introuvable."}, status=status.HTTP_404_NOT_FOUND)
            return Response(PaiementLocationSerializer(qs.first()).data)
        return Response(PaiementLocationSerializer(qs, many=True).data)

    if not is_admin(user):
        return forbidden()

    data = request.data.copy()
    data.pop("account_id", None)
    if request.method == "POST":
        serializer = PaiementLocationSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response({"error": first_error(serializer.errors), "fields": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    try:
        paiement = PaiementLocation.objects.get(pk=pk)
    except PaiementLocation.DoesNotExist:
        return Response({"error": "Paiement introuvable."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == "PUT":
        serializer = PaiementLocationSerializer(paiement, data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response({"error": first_error(serializer.errors), "fields": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    if request.method == "DELETE":
        paiement.delete()
        return Response({"deleted": True})

    return Response({"error": "Methode non autorisee."}, status=status.HTTP_405_METHOD_NOT_ALLOWED)


def _pdf_bytes(lines):
    text = "\\n".join(lines).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    content = f"BT /F1 12 Tf 50 780 Td 14 TL ({text}) Tj ET"
    objects = [
        "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj",
        "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj",
        "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj",
        "4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj",
        f"5 0 obj << /Length {len(content.encode('latin-1', errors='ignore'))} >> stream\n{content}\nendstream endobj",
    ]
    pdf = "%PDF-1.4\n"
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf.encode("latin-1")))
        pdf += obj + "\n"
    xref = len(pdf.encode("latin-1"))
    pdf += f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n"
    for offset in offsets[1:]:
        pdf += f"{offset:010d} 00000 n \n"
    pdf += f"trailer << /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF"
    return pdf.encode("latin-1", errors="ignore")


@api_view(["GET"])
def contrat_pdf_api(request, pk):
    user = request_user(request)
    if not (is_admin(user) or is_medecin(user)):
        return forbidden()
    qs = LocationBureau.objects.select_related("medecin", "bureau").filter(pk=pk)
    if is_medecin(user):
        qs = qs.filter(medecin=medecin_of(user))
    location = qs.first()
    if not location:
        return Response({"error": "Contrat introuvable."}, status=status.HTTP_404_NOT_FOUND)
    lines = [
        "Contrat de location de bureau",
        f"Medecin: {location.medecin}",
        f"Bureau: {location.bureau}",
        f"Date debut: {location.date_debut:%d/%m/%Y}",
        f"Date fin: {location.date_fin:%d/%m/%Y}",
        f"Montant mensuel: {location.montant_mensuel} MAD",
        f"Caution: {location.caution} MAD",
        f"Statut: {location.get_statut_display()}",
    ]
    response = HttpResponse(_pdf_bytes(lines), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="contrat-location-{location.id}.pdf"'
    return response
