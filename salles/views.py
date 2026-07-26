from datetime import datetime

from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from rendezvous.services import get_available_salles

from .models import Salle
from .serializers import SalleSerializer


def first_error(errors):
    if isinstance(errors, dict):
        for value in errors.values():
            if isinstance(value, list) and value:
                return str(value[0])
            if isinstance(value, dict):
                return first_error(value)
            return str(value)
    return str(errors)


def parse_datetime_param(value):
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


@api_view(["GET", "POST", "PUT", "DELETE"])
def salles_api(request, pk=None):
    if request.method == "GET":
        if pk:
            try:
                salle = Salle.objects.get(pk=pk)
            except Salle.DoesNotExist:
                return Response({"error": "Salle introuvable."}, status=status.HTTP_404_NOT_FOUND)
            return Response(SalleSerializer(salle).data)

        salles = Salle.objects.all()
        return Response(SalleSerializer(salles, many=True).data)

    if request.method == "POST":
        serializer = SalleSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response({"error": first_error(serializer.errors), "fields": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    try:
        salle = Salle.objects.get(pk=pk)
    except Salle.DoesNotExist:
        return Response({"error": "Salle introuvable."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == "PUT":
        serializer = SalleSerializer(salle, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response({"error": first_error(serializer.errors), "fields": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    if request.method == "DELETE":
        salle.delete()
        return Response({"deleted": True})

    return Response({"error": "Methode non autorisee."}, status=status.HTTP_405_METHOD_NOT_ALLOWED)


@api_view(["GET"])
def salles_disponibles_api(request):
    date_heure = parse_datetime_param(request.GET.get("date_heure"))
    duree_minutes = int(request.GET.get("duree_minutes") or 30)
    type_salle_requis = request.GET.get("type_salle_requis")
    exclude_rdv_id = request.GET.get("exclude_rdv_id")

    if not date_heure:
        salles = Salle.objects.filter(etat=Salle.ETAT_DISPONIBLE)
        if type_salle_requis:
            salles = salles.filter(type_salle=type_salle_requis)
    else:
        salles = get_available_salles(
            date_heure=date_heure,
            duree_minutes=duree_minutes,
            type_salle_requis=type_salle_requis,
            exclude_rdv_id=exclude_rdv_id,
        )

    return Response(SalleSerializer(salles, many=True).data)