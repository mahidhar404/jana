from agent.models import Fallback, Generation
from agent.stub import StubModel


def test_fallback_returns_the_first_success() -> None:
    failing = StubModel([Generation("", "a", "remote", 1, error="429")], name="remote")
    working = StubModel(["{}"], name="local")
    result = Fallback([failing, working]).complete([{"role": "user", "content": "x"}])
    assert result.ok and result.provider == "stub"
    assert len(failing.calls) == 1 and len(working.calls) == 1


def test_fallback_returns_the_last_failure_when_all_fail() -> None:
    result = Fallback([StubModel(), StubModel()]).complete([])
    assert not result.ok and result.error == "no reply queued"
