"""No external provider or secrets are needed by the shop journal."""
import os
import unittest
from unittest.mock import patch

from shippop import SandboxError
import journal

ITEM = dict(ref="SHOP-014", kind="phone", amount=15000, fee=1100, cost=125, discount=100)


class EntryChecks(unittest.TestCase):
    def test_explicit_opt_in(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(SandboxError, "journal_disabled"):
                journal.dispatch(None, 1, False, 1, {"action": "journal_add", "item": ITEM})

    def test_reject_extra_details_and_bad_amounts(self):
        for changes in (dict(phone="test"), dict(customer="test"), dict(cost=-1), dict(amount=0),
                        dict(amount=True), dict(fee=10.1), dict(fee=1_000_000_000),
                        dict(ref="=FORMULA"), dict(ref="0811111111"), dict(ref="Z" * 33),
                        dict(discount=1101), dict(kind="unknown")):
            with self.subTest(changes=changes), self.assertRaises(SandboxError):
                journal.validate({**ITEM, **changes})

    def test_parcel_discount_can_use_sale_and_fee(self):
        journal.validate(dict(ITEM, kind="FLE", discount=16100))
        with self.assertRaises(SandboxError):
            journal.validate(dict(ITEM, kind="FLE", discount=16101))

    def test_day_and_cursor_checked_before_sql(self):
        for body in [{}, {"day": "2025-02-29"}, {"day": "2026-01-11", "after": 10}]:
            with self.assertRaises(SandboxError):
                journal.day_page(None, 1, False, 1, body)
