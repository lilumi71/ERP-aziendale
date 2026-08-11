"""Scoping dei permessi CRM: un "Direttore" vede tutta la pipeline, un
commerciale vede solo le opportunità a lui assegnate."""

DIRETTORE_GROUP_NAME = "Direttore"


def is_direttore(user):
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser:
        return True
    return user.groups.filter(name=DIRETTORE_GROUP_NAME).exists()
