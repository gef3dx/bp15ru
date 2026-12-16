"""Ensure the dashboard role groups exist."""

from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from dashboard.permissions import ROLE_GROUPS


class Command(BaseCommand):
    help = "Ensure dashboard role groups exist: admin, editor, viewer."

    def handle(self, *args, **options):
        for name in ROLE_GROUPS:
            group, created = Group.objects.get_or_create(name=name)
            state = "created" if created else "already exists"
            self.stdout.write(f"{name}: {state}")
