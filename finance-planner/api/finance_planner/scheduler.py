import logging
import signal
import threading
import time
from types import FrameType

from django.db import close_old_connections

from recurring.services import apply_due_rules

logger = logging.getLogger(__name__)

# Цикл просыпается раз в минуту, чтобы быстро заметить сигнал остановки, а правила применяет раз в час:
# правило срабатывает не позже чем через час после полуночи владельца
TICK_SECONDS = 60
RULES_INTERVAL_SECONDS = 3600


class Scheduler:
    def __init__(self, tick_seconds: float = TICK_SECONDS, rules_interval_seconds: float = RULES_INTERVAL_SECONDS) -> None:
        self.tick_seconds = tick_seconds
        self.rules_interval_seconds = rules_interval_seconds
        self.stop_event = threading.Event()
        self.last_rules_run_at: float | None = None

    def install_signal_handlers(self) -> None:
        signal.signal(signal.SIGTERM, self.request_stop)
        signal.signal(signal.SIGINT, self.request_stop)

    def request_stop(self, signal_number: int, frame: FrameType | None) -> None:
        logger.info("Получен сигнал %s, планировщик завершает работу", signal_number)
        self.stop_event.set()

    def is_rules_run_due(self) -> bool:
        if self.last_rules_run_at is None:
            return True

        return time.monotonic() - self.last_rules_run_at >= self.rules_interval_seconds

    def run_rules(self) -> None:
        # За час простоя соединение с базой могло закрыться: Django заменяет устаревшие соединения перед прогоном
        close_old_connections()
        self.last_rules_run_at = time.monotonic()

        # Ошибка прогона пишется в журнал и не останавливает цикл: следующий прогон будет через час
        try:
            result = apply_due_rules()
        except Exception:
            logger.exception("Прогон периодических правил завершился ошибкой")

            return

        logger.info(
            "Прогон периодических правил: к применению %s, создано операций %s, с ошибкой %s",
            result.rule_count,
            result.operation_count,
            result.failed_count,
        )

    def run(self) -> None:
        logger.info("Планировщик запущен")

        while not self.stop_event.is_set():
            if self.is_rules_run_due():
                self.run_rules()

            self.stop_event.wait(self.tick_seconds)

        logger.info("Планировщик остановлен")
