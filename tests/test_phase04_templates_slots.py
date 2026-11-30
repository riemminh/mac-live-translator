"""Slot parsers: strict and total. Anything not 100% unambiguous returns None."""

from decimal import Decimal

import pytest

from mac_live_translator.templates.slots import parse_data_unit, parse_duration_unit, parse_number, parse_unit
from mac_live_translator.templates.slots_time import parse_date, parse_time


@pytest.mark.parametrize("text,value,vi", [("0", 0, "0"), ("15", 15, "15"), ("3.5", Decimal("3.5"), "3.5"),
                                           ("0.25", Decimal("0.25"), "0.25"), ("five", 5, "5"), ("two", 2, "2"),
                                           ("twenty", 20, "20"), ("thirty-two", 32, "32")])
def test_number_roundtrip(text, value, vi):
    slot = parse_number(text)
    assert slot and slot.value == value and slot.vi == vi and slot.text == text


@pytest.mark.parametrize("text", ["1,000", "1.000", "3,5", "007", "1.", ".5", "-3", "3.555", "5 5", "", "fivety",
                                  "Five", "one", "zero", "twenty five", "1e3", "1234567890", "twenty-twenty"])
def test_number_rejects_ambiguous_or_malformed(text):
    assert parse_number(text) is None


def test_15_and_50_are_distinct():
    assert parse_number("15").vi != parse_number("50").vi


@pytest.mark.parametrize("text,vi", [("3 PM", "3 giờ chiều"), ("3:30 pm", "3 giờ 30 chiều"), ("3PM", "3 giờ chiều"),
                                     ("12 AM", "12 giờ đêm"), ("15:00", "15:00"), ("00:30", "00:30"),
                                     ("3 PM UTC", "3 giờ chiều UTC"), ("9:15 AM EST", "9 giờ 15 sáng EST"),
                                     ("15:00 UTC+7", "15:00 UTC+7"), ("3 PM GMT-5", "3 giờ chiều GMT-5")])
def test_time_localized(text, vi):
    slot = parse_time(text)
    assert slot and slot.vi == vi


@pytest.mark.parametrize("text", ["3", "3:30", "10:00", "09:00", "13 PM", "0 AM", "3:60 PM", "25:00", "3 Pm",
                                  "3 PM XYZ", "3 PM utc", "noon", "3 PM UTC+15", "3.30 PM"])
def test_time_rejects(text):
    assert parse_time(text) is None


def test_pm_and_am_stay_distinct():
    assert parse_time("3 PM").vi != parse_time("3 AM").vi


@pytest.mark.parametrize("text", ["March 5", "March 5th", "February 29", "Monday", "December 31st", "March 1st",
                                  "March 22nd", "March 23rd", "March 11th"])
def test_date_ok(text):
    assert parse_date(text) is not None


@pytest.mark.parametrize("text", ["03/04", "3-4", "3/4/2025", "March 5rd", "March 1th", "March 32", "February 30",
                                  "April 31", "Marchh 5", "march 5", "March", "5 March", "Monday March 5", "Funday, March 5", "March 0"])
def test_date_rejects(text):
    assert parse_date(text) is None


def test_units():
    assert parse_duration_unit("days").vi == "ngày" and parse_duration_unit("day").value == ("day", False)
    assert parse_duration_unit("days").value == ("day", True)
    assert parse_duration_unit("fortnights") is None and parse_duration_unit("Days") is None
    assert parse_data_unit("MB").vi == "MB" and parse_data_unit("mb") is None and parse_data_unit("bytes") is None
    assert parse_unit("kg").vi == "kg" and parse_unit("hours").vi == "giờ" and parse_unit("parsecs") is None
