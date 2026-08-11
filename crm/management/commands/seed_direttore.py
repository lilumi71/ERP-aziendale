from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from crm.permissions import DIRETTORE_GROUP_NAME


class Command(BaseCommand):
    help = (
        "Crea il gruppo '%s': chi vi appartiene vede l'intera pipeline CRM "
        "(non solo le proprie opportunità) e la dashboard Direzione. "
        "Aggiungi un utente al gruppo da /admin/auth/user/ o con "
        "'python manage.py shell'." % DIRETTORE_GROUP_NAME
    )

    def handle(self, *args, **options):
        gruppo, creato = Group.objects.get_or_create(name=DIRETTORE_GROUP_NAME)
        if creato:
            self.stdout.write(self.style.SUCCESS(f"Gruppo '{gruppo.name}' creato."))
        else:
            self.stdout.write(f"Gruppo '{gruppo.name}' già presente.")
