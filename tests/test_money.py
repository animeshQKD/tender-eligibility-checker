"""Amounts as tenders write them (money.py, copied unchanged from project 4)."""
from decimal import Decimal

import pytest

from money import find_amounts, supports


@pytest.mark.parametrize("text, rupees, marked", [
    ("500 Lakh (s)", 50_000_000, True),               # GeM: "Minimum Average Annual Turnover ... 500 Lakh (s)"
    ("1 Lakh (s)", 100_000, True),
    ("Rs. 1.25 Lakhs", 125_000, True),
    ("₹ 2,50,000", 250_000, True),
    ("Rs. 40,00,000/-", 4_000_000, True),
    ("INR 3.5 crore", 35_000_000, True),
    ("Rs.15 Cr.", 150_000_000, True),
    ("EMD Amount 120000", 120_000, False),            # a bare number: not marked as an amount
])
def test_tender_amounts(text, rupees, marked):
    a = find_amounts(text)
    assert len(a) == 1, a
    assert (a[0].rupees, a[0].marked) == (Decimal(rupees), marked)


def test_a_percentage_is_a_bare_number():
    a = find_amounts("50% of the estimated cost")
    assert len(a) == 1 and a[0].rupees == 50 and not a[0].marked


def test_lakh_and_digits_are_the_same_amount():
    assert supports(find_amounts("₹50 lakh")[0], find_amounts("Rs. 50,00,000")[0])
    assert not supports(find_amounts("₹50 lakh")[0], find_amounts("Rs. 49,50,000")[0])
    assert supports(find_amounts("about ₹49.5 lakh")[0], find_amounts("Rs. 49,48,000")[0])
