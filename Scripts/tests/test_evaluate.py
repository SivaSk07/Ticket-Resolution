from app.config import MAX_AGENT_STEPS
from scripts.evaluate import gate_of, wilson


def test_wilson_interval_contains_the_rate():
    low, high = wilson(40, 50)
    assert low < 0.8 < high


def test_wilson_handles_empty_input():
    assert wilson(0, 0) == (0.0, 0.0)


def test_gate_names():
    assert gate_of("Possible prompt injection in ticket text", 0) == "input gate"
    assert gate_of("Best match score 0.3 is below the minimum 0.5", 0) == "confidence gate"
    assert gate_of("Action 'x' is not allowed", 0) == "policy gate"
    assert gate_of("", 0) == "model"
    assert gate_of("", MAX_AGENT_STEPS) == "step limit"