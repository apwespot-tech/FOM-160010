import logging
import signal
import time
from types import FrameType

from django.db import close_old_connections, connections

from recurring.services import apply_due_rules

logger = logging.getLogger(__name__)

# Правила применяются раз в час, а интервал отсчитывается от начала прошлого прогона. Поэтому операция за новый день
# появляется обычно в течение часа после полуночи владельца, а после прогона с ошибкой следующая попытка будет через час
TICK_SECONDS = 60
RULES_INTERVAL_SECONDS = 3600
# Пауза между проверками идёт короткими отрезками: так остановка по сигналу не ждёт конца минуты
SLEEP_SLICE_SECONDS = 1


class Scheduler:
    def __init__(self, tick_seconds: float = TICK_SECONDS, rules_interval_seconds: float = RULES_INTERVAL_SECONDS) -> None:
        self.tick_seconds = tick_seconds
        self.rules_interval_seconds = rules_interval_seconds
        self.is_stop_requested = False
        self.received_signal: int | None = None
        self.last_rules_run_at: float | None = None

    def install_signal_handlers(self) -> None:
        signal.signal(signal.SIGTERM, self.request_stop)
        signal.signal(signal.SIGINT, self.request_stop)

    def request_stop(self, signal_number: int, frame: FrameType | None) -> None:
        # Обработчик только ставит признак и запоминает сигнал, а пишет о нём уже цикл. threading.Event.set() здесь мог бы ждать
        # блокировку, которую держит тот же поток внутри Event.wait(), а запись в журнал могла бы прервать запись основного
        # потока в тот же поток вывода и упасть, не поставив признак
        self.is_stop_requested = True
        self.received_signal = signal_number

    def should_stop(self) -> bool:
        return self.is_stop_requested

    def is_rules_run_due(self) -> bool:
        if self.last_rules_run_at is None:
            return True

        return time.monotonic() - self.last_rules_run_at >= self.rules_interval_seconds

    def run_rules(self) -> None:
        # За час простоя соединение с базой могло закрыться, поэтому Django заменяет устаревшие соединения перед прогоном.
        # После прогона соединение закрывается явно: срок CONN_MAX_AGE в 60 секунд за короткий прогон не истекает,
        # и close_old_connections оставил бы его висеть без дела до следующего часа
        close_old_connections()
        self.last_rules_run_at = time.monotonic()

        # Ошибка прогона пишется в журнал и не останавливает цикл: следующий прогон будет через час
        try:
            result = apply_due_rules(should_stop=self.should_stop)
        except Exception:
            logger.exception("Прогон периодических правил завершился ошибкой")

            return
        finally:
            connections.close_all()

        logger.info(
            "Прогон периодических правил: проверено правил %s, создано операций %s, с ошибкой %s",
            result.checked_count,
            result.operation_count,
            result.failed_count,
        )

        if result.is_interrupted:
            logger.info("Прогон прерван остановкой, остальные правила применятся при следующем запуске")

    def sleep_until_next_tick(self) -> None:
        deadline = time.monotonic() + self.tick_seconds

        while not self.is_stop_requested:
            remaining_seconds = deadline - time.monotonic()

            if remaining_seconds <= 0:
                break

            time.sleep(min(SLEEP_SLICE_SECONDS, remaining_seconds))

    def run(self) -> None:
        logger.info("Планировщик запущен")

        while not self.is_stop_requested:
            if self.is_rules_run_due():
                self.run_rules()

            self.sleep_until_next_tick()

        if self.received_signal is not None:
            logger.info("Получен сигнал %s", self.received_signal)

        logger.info("Планировщик остановлен")
