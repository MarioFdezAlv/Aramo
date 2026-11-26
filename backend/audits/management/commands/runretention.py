"""Run in a dedicated supervised container, never in a web request."""
import time
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import close_old_connections


class Command(BaseCommand):
    help = 'Aplica retención cada hora. Solo activar tras configurar la política pública.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true')

    def handle(self, *args, **options):
        while True:
            close_old_connections()
            call_command('purge_expired', apply=True, stdout=self.stdout)
            Path('/tmp/retention-heartbeat').touch()
            if options['once']:
                return
            time.sleep(3600)
