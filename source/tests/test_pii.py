from billdecoder.pii import scrub


def test_cnic_removed():
    assert "42101-1234567-1" not in scrub("CNIC 42101-1234567-1 on file")


def test_long_digit_runs_removed():
    out = scrub("ref 0123456789012 and 12345678901")
    assert "0123456789012" not in out and "12345678901" not in out


def test_amounts_and_units_survive():
    text = "PKR 45,570.25 for 901 units, due 22 Sep 2026, PKR 3430"
    assert scrub(text) == text


def test_labelled_identifiers_removed():
    for t in ("Reference number: 12 3456 7890", "your account no. AB-123/45", "Consumer number 77-12",
              "Meter number: 5566"):
        out = scrub(t)
        assert "3456" not in out and "AB-123" not in out and "77-12" not in out and "5566" not in out


def test_meter_reading_words_survive():
    assert scrub("The meter reading rose by 151 units.") == "The meter reading rose by 151 units."
