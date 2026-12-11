import logging
import signal
import time
from types import FrameType

from django.db import close_old_connections, connection, connections, OperationalError

from currencies.cbr_client import RateFormatError, RateSourceError
from currencies.services import load_missing_rates
from recurring.services import apply_due_rules

logger = logging.getLogger(__name__)

# Правила применяются раз в час, а интервал отсчитывается от начала прошлого прогона. Поэтому операция за новый день
# появляется обычно в течение часа после полуночи владельца, а после прогона с ошибкой следующая попытка будет через час
TICK_SECONDS = 60
RULES_INTERVAL_SECONDS = 3600
# Курсы тоже проверяются раз в час: Банк России публикует курсы на завтра днём, и операции нового дня должны найти их уже
# загруженными. Пока курсы актуальны, проверка в банк не обращается, а после отказа банка повтор будет при следующей проверке
RATES_INTERVAL_SECONDS = 3600
# Пауза между проверками идёт короткими отрезками: так остановка по сигналу не ждёт конца минуты
SLEEP_SLICE_SECONDS = 1
DATABASE_RETRY_SECONDS = 5


def is_interval_over(last_run_at: float | None, interval_seconds: float) -> bool:
    if last_run_at is None:
        return True

    return time.monotonic() - last_run_at >= interval_seconds


class Scheduler:
    def __init__(
        self,
        tick_seconds: float = TICK_SECONDS,
        rules_interval_seconds: float = RULES_INTERVAL_SECONDS,
        rates_interval_seconds: float = RATES_INTERVAL_SECONDS,
    ) -> None:
        self.tick_seconds = tick_seconds
        self.rules_interval_seconds = rules_interval_seconds
        self.rates_interval_seconds = rates_interval_seconds
        self.is_stop_requested = False
        self.received_signal: int | None = None
        self.last_rules_run_at: float | None = None
        self.last_rates_run_at: float | None = None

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
        return is_interval_over(self.last_rules_run_at, self.rules_interval_seconds)

    def is_rates_run_due(self) -> bool:
        return is_interval_over(self.last_rates_run_at, self.rates_interval_seconds)

    def load_rates(self) -> int:
        # Ошибка загрузки пишется в журнал и не останавливает цикл. Дни, загруженные до ошибки, остаются, а операции
        # остальных дней фиксируют последний сохранённый курс
        try:
            return load_missing_rates(should_stop=self.should_stop)
        except RateSourceError as error:
            logger.warning("Курсы загружены не полностью, повтор при следующей проверке: %s", error)
        except RateFormatError as error:
            logger.error("Ответ Банка России не разобран, повтор при следующей проверке: %s", error)
        except Exception:
            logger.exception("Загрузка курсов завершилась ошибкой, повтор при следующей проверке")

        return 0

    def run_rates(self) -> None:
        close_old_connections()
        self.last_rates_run_at = time.monotonic()

        try:
            saved_count = self.load_rates()
        finally:
            connections.close_all()

        # Проверка без новых курсов идёт каждый час и в журнал не пишется
        if saved_count > 0:
            logger.info("Загружены курсы Банка России, новых строк %s", saved_count)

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

    def pause(self, seconds: float) -> None:
        deadline = time.monotonic() + seconds

        while not self.is_stop_requested:
            remaining_seconds = deadline - time.monotonic()

            if remaining_seconds <= 0:
                break

            time.sleep(min(SLEEP_SLICE_SECONDS, remaining_seconds))

    def sleep_until_next_tick(self) -> None:
        self.pause(self.tick_seconds)

    @staticmethod
    def is_database_ready() -> bool:
        try:
            connection.ensure_connection()
        except OperationalError:
            return False

        return True

    def wait_for_database(self) -> None:
        # После перезагрузки сервера Docker поднимает контейнеры с restart: unless-stopped без учёта depends_on, и база может
        # стартовать позже планировщика. Первые прогоны ждут её: иначе они упали бы, а повторились только через час
        has_waited = False

        while not self.is_stop_requested:
            if self.is_database_ready():
                break

            if not has_waited:
                logger.warning("База пока недоступна, планировщик ждёт её")
                has_waited = True

            self.pause(DATABASE_RETRY_SECONDS)

        if has_waited and not self.is_stop_requested:
            logger.info("База доступна, планировщик начинает прогоны")

    def run(self) -> None:
        logger.info("Планировщик запущен")
        self.wait_for_database()

        while not self.is_stop_requested:
            # Курсы проверяются раньше правил: операция правила по счёту в валюте фиксирует последний курс с датой не позже
            # плановой, и курс, который банк уже установил на эту дату, должен успеть загрузиться
            if self.is_rates_run_due():
                self.run_rates()

            if not self.is_stop_requested and self.is_rules_run_due():
                self.run_rules()

            self.sleep_until_next_tick()

        if self.received_signal is not None:
            logger.info("Получен сигнал %s", self.received_signal)

        logger.info("Планировщик остановлен")
