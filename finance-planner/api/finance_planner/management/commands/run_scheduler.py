from django.core.management.base import BaseCommand

from finance_planner.scheduler import Scheduler


class Command(BaseCommand):
    help = "Запускает планировщик: раз в час проверяет курсы Банка России и применяет периодические правила, по SIGTERM завершается"

    def handle(self, *args: object, **options: object) -> None:
        scheduler = Scheduler()
        scheduler.install_signal_handlers()
        scheduler.run()
