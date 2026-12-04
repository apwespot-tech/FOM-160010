from collections.abc import Callable
import signal
from unittest import mock

import pytest

from finance_planner import scheduler as scheduler_module
from finance_planner.scheduler import Scheduler
from recurring.services import RuleRunResult

EMPTY_RESULT = RuleRunResult(checked_count=0, operation_count=0, failed_count=0)


def test_scheduler_applies_rules_at_start_and_stops_on_request(monkeypatch: pytest.MonkeyPatch) -> None:
    scheduler = Scheduler(tick_seconds=0)

    def apply_and_stop(should_stop: Callable[[], bool]) -> RuleRunResult:
        scheduler.request_stop(signal.SIGTERM, None)

        return EMPTY_RESULT

    apply_rules = mock.Mock(side_effect=apply_and_stop)
    close_old_connections = mock.Mock()
    connections = mock.Mock()
    monkeypatch.setattr(scheduler_module, "apply_due_rules", apply_rules)
    monkeypatch.setattr(scheduler_module, "close_old_connections", close_old_connections)
    monkeypatch.setattr(scheduler_module, "connections", connections)
    scheduler.run()

    # Устаревшее соединение заменяется перед прогоном, а после прогона все соединения закрываются явно.
    # Прогон получает способ спросить об остановке между правилами
    assert apply_rules.call_args.kwargs == {"should_stop": scheduler.should_stop}
    assert close_old_connections.call_count == 1
    assert connections.close_all.call_count == 1
    assert scheduler.is_stop_requested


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
    monkeypatch.setattr(scheduler_module, "close_old_connections", mock.Mock())
    monkeypatch.setattr(scheduler_module, "connections", mock.Mock())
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


def test_interrupted_run_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    scheduler = Scheduler(tick_seconds=0)
    logger = mock.Mock()

    def apply_and_stop(should_stop: Callable[[], bool]) -> RuleRunResult:
        scheduler.request_stop(signal.SIGTERM, None)

        return RuleRunResult(checked_count=1, operation_count=1, failed_count=0, is_interrupted=should_stop())

    monkeypatch.setattr(scheduler_module, "apply_due_rules", mock.Mock(side_effect=apply_and_stop))
    monkeypatch.setattr(scheduler_module, "close_old_connections", mock.Mock())
    monkeypatch.setattr(scheduler_module, "connections", mock.Mock())
    monkeypatch.setattr(scheduler_module, "logger", logger)
    scheduler.run()

    logged_messages = [logged_call.args[0] for logged_call in logger.info.call_args_list]

    # О сигнале пишет уже цикл после остановки, а не обработчик сигнала
    assert "Прогон прерван остановкой, остальные правила применятся при следующем запуске" in logged_messages
    assert "Получен сигнал %s" in logged_messages
