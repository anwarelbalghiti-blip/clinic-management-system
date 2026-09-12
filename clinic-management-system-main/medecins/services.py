from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from accounts.models import ProfilUtilisateur


def normalize_email(value):
    return (value or "").strip().lower()


def normalize_text(value):
    return (value or "").strip()


def validate_medecin_account_data(medecin, password=None, require_password=False):
    errors = {}
    email = normalize_email(medecin.email)

    if not email:
        errors["email"] = "Email obligatoire pour creer le compte du medecin."

    if require_password and not password:
        errors["password"] = "Mot de passe obligatoire pour un nouveau medecin."

    if email:
        from .models import Medecin

        duplicates = Medecin.objects.filter(email__iexact=email)
        if medecin.pk:
            duplicates = duplicates.exclude(pk=medecin.pk)
        if duplicates.exists():
            errors["email"] = "Cet email est deja utilise par un autre medecin."

    return errors


def sync_medecin_user(medecin, password=None, require_password=False):
    errors = validate_medecin_account_data(medecin, password=password, require_password=require_password)
    if errors:
        return None, errors

    User = get_user_model()
    email = normalize_email(medecin.email)

    username_match = User.objects.filter(username__iexact=email).first()
    email_match = User.objects.filter(email__iexact=email).first()
    user = medecin.user or username_match or email_match

    if username_match and email_match and username_match.pk != email_match.pk:
        return None, {"email": "Conflit: cet email existe sur deux comptes utilisateurs differents."}

    if medecin.user and user and medecin.user_id != user.pk:
        return None, {"email": "Cette fiche medecin est liee a un autre compte utilisateur."}

    created = user is None
    if created:
        user = User(username=email)

    user.username = email
    user.email = email
    user.first_name = normalize_text(medecin.prenom)
    user.last_name = normalize_text(medecin.nom)
    user.is_active = bool(medecin.actif)

    if password:
        user.set_password(password)
    elif created:
        return None, {"password": "Mot de passe obligatoire pour un nouveau compte utilisateur."}

    try:
        with transaction.atomic():
            user.save()
            ProfilUtilisateur.objects.update_or_create(
                user=user,
                defaults={
                    "role": ProfilUtilisateur.ROLE_MEDECIN,
                    "telephone": medecin.telephone,
                    "actif": medecin.actif,
                },
            )

            changed_fields = []
            normalized_nom = normalize_text(medecin.nom)
            normalized_prenom = normalize_text(medecin.prenom)
            if medecin.email != email:
                medecin.email = email
                changed_fields.append("email")
            if medecin.nom != normalized_nom:
                medecin.nom = normalized_nom
                changed_fields.append("nom")
            if medecin.prenom != normalized_prenom:
                medecin.prenom = normalized_prenom
                changed_fields.append("prenom")
            if medecin.user_id != user.pk:
                medecin.user = user
                changed_fields.append("user")
            if changed_fields:
                medecin.save(update_fields=changed_fields)
    except IntegrityError as exc:
        return None, {"email": f"Impossible de creer le compte utilisateur: {exc}"}

    return user, {}