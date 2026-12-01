from django.core.management.base import BaseCommand

from recurring.services import apply_due_rules


class Command(BaseCommand):
    help = "Применяет наступившие плановые даты всех включённых периодических правил"

    def handle(self, *args: object, **options: object) -> None:
        result = apply_due_rules()
        summary = f"Проверено правил: {result.checked_count}, создано операций: {result.operation_count}, с ошибкой: {result.failed_count}"

        self.stdout.write(summary)
