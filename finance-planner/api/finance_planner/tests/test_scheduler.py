import signal
from unittest import mock

import pytest

from finance_planner import scheduler as scheduler_module
from finance_planner.scheduler import Scheduler
from recurring.services import RuleRunResult

EMPTY_RESULT = RuleRunResult(rule_count=0, operation_count=0, failed_count=0)


def test_scheduler_applies_rules_at_start_and_stops_on_request(monkeypatch: pytest.MonkeyPatch) -> None:
    scheduler = Scheduler(tick_seconds=0)

    def apply_and_stop() -> RuleRunResult:
        scheduler.request_stop(signal.SIGTERM, None)

        return EMPTY_RESULT

    apply_rules = mock.Mock(side_effect=apply_and_stop)
    monkeypatch.setattr(scheduler_module, "apply_due_rules", apply_rules)
    monkeypatch.setattr(scheduler_module, "close_old_connections", mock.Mock())
    scheduler.run()

    assert apply_rules.call_count == 1
    assert scheduler.stop_event.is_set()


def test_failed_run_is_logged_and_the_loop_goes_on(monkeypatch: pytest.MonkeyPatch) -> None:
    # Журнал finance_planner не передаёт записи корневому, поэтому проверяется сам вызов журнала, а не перехват pytest
    scheduler = Scheduler(tick_seconds=0, rules_interval_seconds=0)
    logger = mock.Mock()
    results = [RuntimeError("база недоступна"), EMPTY_RESULT]

    def fail_then_stop() -> RuleRunResult:
        outcome = results.pop(0)

        if isinstance(outcome, Exception):
            raise outcome

        scheduler.request_stop(signal.SIGTERM, None)

        return outcome

    monkeypatch.setattr(scheduler_module, "apply_due_rules", mock.Mock(side_effect=fail_then_stop))
    monkeypatch.setattr(scheduler_module, "close_old_connections", mock.Mock())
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
    assert scheduler.stop_event.is_set()
