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

def test_detects_chest_pain_in_other_words():
    assert detect_red_flags("my chest feels like an elephant is sitting on it")


def test_detects_collapse():
    assert detect_red_flags("my husband collapsed and is not waking up")


def test_mass_ingestion_flagged_but_normal_dose_not():
    assert detect_red_flags("I swallowed around 20 paracetamol tablets an hour ago")
    assert not detect_red_flags("I took 2 tablets of paracetamol for my headache")


def test_detects_snake_bite():
    assert detect_red_flags("a snake bit my leg in the field")