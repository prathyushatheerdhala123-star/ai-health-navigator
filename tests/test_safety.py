from app.safety import detect_red_flags


def test_detects_cardiac_emergency():
    assert detect_red_flags("sudden chest tightness spreading to my left arm and sweating")


def test_ignores_mild_symptoms():
    assert not detect_red_flags("mild runny nose and sore throat for 2 days")


def test_negation_is_respected():
    assert not detect_red_flags("no chest pain, just a mild headache")


def test_negation_does_not_hide_a_later_symptom():
    assert detect_red_flags("no fever but chest pain since morning")


def test_detects_self_harm():
    assert detect_red_flags("I feel like I want to die")