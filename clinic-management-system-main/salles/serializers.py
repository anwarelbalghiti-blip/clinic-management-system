from rest_framework import serializers

from .models import Salle


class SalleSerializer(serializers.ModelSerializer):
    type_salle_label = serializers.CharField(source="get_type_salle_display", read_only=True)
    etat_label = serializers.CharField(source="get_etat_display", read_only=True)

    class Meta:
        model = Salle
        fields = [
            "id",
            "nom",
            "type_salle",
            "type_salle_label",
            "capacite",
            "etat",
            "etat_label",
            "notes",
        ]

    def validate_nom(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("Le nom ou numero de salle est obligatoire.")
        return value

    def validate_capacite(self, value):
        if value < 1:
            raise serializers.ValidationError("La capacite doit etre au minimum 1.")
        return value