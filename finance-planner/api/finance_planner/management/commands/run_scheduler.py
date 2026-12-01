from django.core.management.base import BaseCommand

from finance_planner.scheduler import Scheduler


class Command(BaseCommand):
    help = "Запускает планировщик: раз в час применяет периодические правила и завершается по SIGTERM"

    def handle(self, *args: object, **options: object) -> None:
        scheduler = Scheduler()
        scheduler.install_signal_handlers()
        scheduler.run()
