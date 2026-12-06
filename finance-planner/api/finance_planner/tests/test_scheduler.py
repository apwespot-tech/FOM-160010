from collections.abc import Callable
import signal
from unittest import mock

from django.db import OperationalError
import pytest

from currencies.cbr_client import RateFormatError, RateSourceError
from finance_planner import scheduler as scheduler_module
from finance_planner.scheduler import Scheduler
from recurring.services import RuleRunResult

EMPTY_RESULT = RuleRunResult(checked_count=0, operation_count=0, failed_count=0)


@pytest.fixture
def quiet_database(monkeypatch: pytest.MonkeyPatch) -> mock.Mock:
    connections = mock.Mock()
    monkeypatch.setattr(scheduler_module, "close_old_connections", mock.Mock())
    monkeypatch.setattr(scheduler_module, "connections", connections)
    monkeypatch.setattr(scheduler_module, "connection", mock.Mock())

    return connections


@pytest.fixture
def no_rates(monkeypatch: pytest.MonkeyPatch) -> mock.Mock:
    load_rates = mock.Mock(return_value=0)
    monkeypatch.setattr(scheduler_module, "load_missing_rates", load_rates)

    return load_rates


def test_scheduler_loads_rates_then_applies_rules_and_stops_on_request(monkeypatch: pytest.MonkeyPatch, quiet_database: mock.Mock) -> None:
    scheduler = Scheduler(tick_seconds=0)
    run_order = []

    def load_rates(should_stop: Callable[[], bool]) -> int:
        run_order.append("rates")

        return 54

    def apply_and_stop(should_stop: Callable[[], bool]) -> RuleRunResult:
        run_order.append("rules")
        scheduler.request_stop(signal.SIGTERM, None)

        return EMPTY_RESULT

    load_missing_rates = mock.Mock(side_effect=load_rates)
    apply_rules = mock.Mock(side_effect=apply_and_stop)
    monkeypatch.setattr(scheduler_module, "load_missing_rates", load_missing_rates)
    monkeypatch.setattr(scheduler_module, "apply_due_rules", apply_rules)
    scheduler.run()

    # Курсы загружаются раньше правил, чтобы операция правила в валюте нашла курс на свою дату. Оба прогона получают способ
    # спросить об остановке, а после каждого соединения с базой закрываются явно
    assert run_order == ["rates", "rules"]
    assert load_missing_rates.call_args.kwargs == {"should_stop": scheduler.should_stop}
    assert apply_rules.call_args.kwargs == {"should_stop": scheduler.should_stop}
    assert quiet_database.close_all.call_count == 2
    assert scheduler.is_stop_requested


@pytest.mark.parametrize(
    ("error", "log_method"),
    [
        (RateSourceError("Банк России не ответил"), "warning"),
        (RateFormatError("Неожиданный курс"), "error"),
        (RuntimeError("база недоступна"), "exception"),
    ],
    ids=["bank-unavailable", "unexpected-answer", "unexpected-error"],
)
def test_failed_rates_load_is_logged_and_rules_still_run(
    monkeypatch: pytest.MonkeyPatch,
    quiet_database: mock.Mock,
    error: Exception,
    log_method: str,
) -> None:
    scheduler = Scheduler(tick_seconds=0)
    logger = mock.Mock()

    def apply_and_stop(should_stop: Callable[[], bool]) -> RuleRunResult:
        scheduler.request_stop(signal.SIGTERM, None)

        return EMPTY_RESULT

    apply_rules = mock.Mock(side_effect=apply_and_stop)
    monkeypatch.setattr(scheduler_module, "load_missing_rates", mock.Mock(side_effect=error))
    monkeypatch.setattr(scheduler_module, "apply_due_rules", apply_rules)
    monkeypatch.setattr(scheduler_module, "logger", logger)
    scheduler.run()

    assert getattr(logger, log_method).call_count == 1
    assert apply_rules.call_count == 1


@pytest.mark.usefixtures("quiet_database", "no_rates")
def test_failed_run_is_logged_and_the_loop_goes_on(monkeypatch: pytest.MonkeyPatch) -> None:
    # Журнал finance_planner не передаёт записи корневому, поэтому проверяется сам вызов журнала, а не перехват pytest
    scheduler = Scheduler(tick_seconds=0, rules_interval_seconds=0)
    logger = mock.Mock()
    results = [RuntimeError("база недоступна"), EMPTY_RESULT]

    def fail_then_stop(should_stop: Callable[[], bool]) -> RuleRunResult:
        outcome = results.pop(0)

        if isinstance(outcome, Exception):
            raise outcome

        scheduler.request_stop(signal.SIGTERM, None)

        return outcome

    monkeypatch.setattr(scheduler_module, "apply_due_rules", mock.Mock(side_effect=fail_then_stop))
    monkeypatch.setattr(scheduler_module, "logger", logger)
    scheduler.run()

    assert results == []
    assert logger.exception.call_args.args == ("Прогон периодических правил завершился ошибкой",)


def test_rules_run_waits_for_its_interval(monkeypatch: pytest.MonkeyPatch) -> None:
    scheduler = Scheduler(rules_interval_seconds=3600)
    monkeypatch.setattr(scheduler_module.time, "monotonic", mock.Mock(return_value=1000.0))
    scheduler.last_rules_run_at = 1000.0 - 3599

    assert scheduler.is_rules_run_due() is False

    scheduler.last_rules_run_at = 1000.0 - 3600

    assert scheduler.is_rules_run_due() is True


def test_rates_check_waits_for_its_interval(monkeypatch: pytest.MonkeyPatch) -> None:
    # Интервал один и после удачной проверки, и после отказа банка: следующая проверка через час
    interval_seconds = scheduler_module.RATES_INTERVAL_SECONDS
    scheduler = Scheduler()
    monkeypatch.setattr(scheduler_module.time, "monotonic", mock.Mock(return_value=100000.0))

    assert scheduler.is_rates_run_due() is True

    scheduler.last_rates_run_at = 100000.0 - (interval_seconds - 1)

    assert scheduler.is_rates_run_due() is False

    scheduler.last_rates_run_at = 100000.0 - interval_seconds

    assert scheduler.is_rates_run_due() is True


@pytest.mark.usefixtures("quiet_database")
@pytest.mark.parametrize(("saved_count", "info_count"), [(0, 0), (54, 1)], ids=["nothing-new", "new-rates"])
def test_rates_check_is_logged_only_when_it_saves_rates(monkeypatch: pytest.MonkeyPatch, saved_count: int, info_count: int) -> None:
    # Часовая проверка без новых курсов идёт молча, иначе журнал заполнился бы одинаковыми строками
    scheduler = Scheduler()
    logger = mock.Mock()
    monkeypatch.setattr(scheduler_module, "load_missing_rates", mock.Mock(return_value=saved_count))
    monkeypatch.setattr(scheduler_module, "logger", logger)
    scheduler.run_rates()

    assert logger.info.call_count == info_count


def test_signal_handlers_stop_the_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    installed_handlers = {}

    def record_handler(signal_number: int, handler: object) -> None:
        installed_handlers[signal_number] = handler

    monkeypatch.setattr(scheduler_module.signal, "signal", record_handler)
    scheduler = Scheduler()
    scheduler.install_signal_handlers()
    installed_handlers[signal.SIGTERM](signal.SIGTERM, None)

    assert set(installed_handlers) == {signal.SIGTERM, signal.SIGINT}
    assert scheduler.should_stop()
    assert scheduler.received_signal == signal.SIGTERM


def test_pause_ends_soon_after_stop_request(monkeypatch: pytest.MonkeyPatch) -> None:
    # Пауза идёт отрезками по секунде, поэтому сигнал посреди минутной паузы останавливает цикл почти сразу
    scheduler = Scheduler(tick_seconds=60)

    def sleep_and_receive_signal(seconds: float) -> None:
        scheduler.request_stop(signal.SIGTERM, None)

    sleep = mock.Mock(side_effect=sleep_and_receive_signal)
    monkeypatch.setattr(scheduler_module.time, "sleep", sleep)
    scheduler.sleep_until_next_tick()

    assert sleep.call_args_list == [mock.call(1)]


@pytest.mark.usefixtures("quiet_database")
def test_stop_during_rates_load_skips_the_rules(monkeypatch: pytest.MonkeyPatch) -> None:
    scheduler = Scheduler(tick_seconds=0)

    def load_and_stop(should_stop: Callable[[], bool]) -> int:
        scheduler.request_stop(signal.SIGTERM, None)

        return 0

    apply_rules = mock.Mock(return_value=EMPTY_RESULT)
    monkeypatch.setattr(scheduler_module, "load_missing_rates", mock.Mock(side_effect=load_and_stop))
    monkeypatch.setattr(scheduler_module, "apply_due_rules", apply_rules)
    scheduler.run()

    apply_rules.assert_not_called()


@pytest.mark.usefixtures("quiet_database", "no_rates")
def test_interrupted_run_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    scheduler = Scheduler(tick_seconds=0)
    logger = mock.Mock()

    def apply_and_stop(should_stop: Callable[[], bool]) -> RuleRunResult:
        scheduler.request_stop(signal.SIGTERM, None)

        return RuleRunResult(checked_count=1, operation_count=1, failed_count=0, is_interrupted=should_stop())

    monkeypatch.setattr(scheduler_module, "apply_due_rules", mock.Mock(side_effect=apply_and_stop))
    monkeypatch.setattr(scheduler_module, "logger", logger)
    scheduler.run()

    logged_messages = [logged_call.args[0] for logged_call in logger.info.call_args_list]

    # О сигнале пишет уже цикл после остановки, а не обработчик сигнала
    assert "Прогон прерван остановкой, остальные правила применятся при следующем запуске" in logged_messages
    assert "Получен сигнал %s" in logged_messages


def test_first_runs_wait_for_the_database(monkeypatch: pytest.MonkeyPatch) -> None:
    # После перезагрузки сервера база может подняться позже планировщика: он ждёт её, а не теряет первый прогон
    scheduler = Scheduler()
    connection = mock.Mock()
    connection.ensure_connection.side_effect = [OperationalError("база ещё стартует"), OperationalError("база ещё стартует"), None]
    logger = mock.Mock()
    pause = mock.Mock()
    monkeypatch.setattr(scheduler_module, "connection", connection)
    monkeypatch.setattr(scheduler_module, "logger", logger)
    monkeypatch.setattr(scheduler, "pause", pause)
    scheduler.wait_for_database()

    assert connection.ensure_connection.call_count == 3
    assert pause.call_args_list == [mock.call(scheduler_module.DATABASE_RETRY_SECONDS)] * 2
    assert logger.warning.call_count == 1
    assert logger.info.call_args.args == ("База доступна, планировщик начинает прогоны",)


def test_stop_request_ends_the_wait_for_the_database(monkeypatch: pytest.MonkeyPatch) -> None:
    scheduler = Scheduler()
    connection = mock.Mock()
    connection.ensure_connection.side_effect = OperationalError("базы нет")

    def pause_and_receive_signal(seconds: float) -> None:
        scheduler.request_stop(signal.SIGTERM, None)

    monkeypatch.setattr(scheduler_module, "connection", connection)
    monkeypatch.setattr(scheduler, "pause", pause_and_receive_signal)
    scheduler.wait_for_database()

    assert connection.ensure_connection.call_count == 1
    assert scheduler.is_stop_requested
