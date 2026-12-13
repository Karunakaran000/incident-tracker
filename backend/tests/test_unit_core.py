"""Dependency-free unit tests (stdlib only): run with
    python -m unittest discover -s tests -p "test_unit_*.py"
"""
import os
import sys
import time
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import permissions as perm  # noqa: E402
from app import security  # noqa: E402
from app.timeutil import aware  # noqa: E402
from app.workflow import OPEN_STATES, TRANSITIONS, can_transition  # noqa: E402
import pytest


class PasswordHashing(unittest.TestCase):
    def test_roundtrip_and_format(self):
        h = security.hash_password("correct horse battery")
        self.assertTrue(h.startswith("scrypt$"))
        self.assertTrue(security.verify_password("correct horse battery", h))
        self.assertFalse(security.verify_password("correct horse batterz", h))

    def test_salted_so_hashes_differ(self):
        self.assertNotEqual(security.hash_password("same-password-1"), security.hash_password("same-password-1"))

    def test_plaintext_not_in_hash(self):
        self.assertNotIn("hunter2hunter2", security.hash_password("hunter2hunter2"))

    def test_malformed_or_tampered_hash_is_rejected_not_crashing(self):
        for bad in ["", "plain", "scrypt$1$2", "bcrypt$a$b$c$d$e", "scrypt$99999999$8$3$AAAA$AAAA", "scrypt$x$8$3$AA==$AA=="]:
            self.assertFalse(security.verify_password("whatever-123456", bad), bad)

    def test_unicode_normalisation(self):
        h = security.hash_password("pass\u00e9word-1234")  # precomposed e-acute
        self.assertTrue(security.verify_password("passe\u0301word-1234", h))  # decomposed

    def test_needs_rehash(self):
        h = security.hash_password("another-password-1")
        self.assertFalse(security.needs_rehash(h))
        self.assertTrue(security.needs_rehash("scrypt$1024$8$1$AAAAAAAAAAAAAAAAAAAAAA==$" + "A" * 43 + "="))
        self.assertTrue(security.needs_rehash("garbage"))

    @pytest.mark.production_scrypt
    def test_scrypt_parameters_are_secure(self):
        self.assertEqual(security._N, 2**15)
        self.assertEqual(security._R, 8)
        self.assertEqual(security._P, 3)

        hashed = security.hash_password("timing-check-password")
        n, r, p, salt, digest = security._parse(hashed)

        self.assertEqual((n, r, p), (2**15, 8, 3))
        self.assertEqual(len(salt), 16)
        self.assertEqual(len(digest), 32)

class PasswordPolicy(unittest.TestCase):
    def bad(self, pw, email="", name=""):
        with self.assertRaises(ValueError):
            security.validate_password(pw, email, name)

    def test_rejections(self):
        self.bad("short1")
        self.bad("a" * 129)
        self.bad("aaaaaaaaaaaaaa")
        self.bad("password1234")
        self.bad("asha.kumar-2026!", email="asha.kumar@example.com")
        self.bad("meenakshi-secret-9", name="Meenakshi Iyer")

    def test_accepts_good_passphrase(self):
        security.validate_password("tangerine-orbit-77-lamp", "x@example.com", "Ravi")


class Tokens(unittest.TestCase):
    def test_tokens(self):
        a, b = security.new_token(), security.new_token()
        self.assertNotEqual(a, b)
        self.assertGreaterEqual(len(a), 40)
        self.assertEqual(len(security.hash_token(a)), 64)
        self.assertNotEqual(security.hash_token(a), a)
        self.assertTrue(security.tokens_equal(a, a))
        self.assertFalse(security.tokens_equal(a, b))
        self.assertFalse(security.tokens_equal("", a))


class Rbac(unittest.TestCase):
    def test_matrix(self):
        self.assertTrue(perm.has_permission("viewer", perm.INCIDENT_READ))
        self.assertTrue(perm.has_permission("viewer", perm.DASHBOARD_READ))
        self.assertFalse(perm.has_permission("viewer", perm.INCIDENT_WRITE))
        self.assertFalse(perm.has_permission("viewer", perm.USER_MANAGE))
        self.assertTrue(perm.has_permission("engineer", perm.INCIDENT_WRITE))
        self.assertFalse(perm.has_permission("engineer", perm.USER_MANAGE))
        for p in (perm.INCIDENT_READ, perm.INCIDENT_WRITE, perm.DASHBOARD_READ, perm.USER_MANAGE):
            self.assertTrue(perm.has_permission("admin", p))

    def test_unknown_role_has_nothing(self):
        self.assertEqual(perm.permissions_for("root"), frozenset())
        self.assertFalse(perm.has_permission("", perm.INCIDENT_READ))

    def test_roles_are_strictly_nested(self):
        self.assertLess(perm.permissions_for("viewer"), perm.permissions_for("engineer"))
        self.assertLess(perm.permissions_for("engineer"), perm.permissions_for("admin"))


class Workflow(unittest.TestCase):
    def test_transitions(self):
        self.assertTrue(can_transition("open", "acknowledged"))
        self.assertTrue(can_transition("resolved", "in_progress"))
        self.assertFalse(can_transition("open", "closed"))
        self.assertFalse(can_transition("closed", "open"))
        self.assertFalse(can_transition("nope", "open"))

    def test_closed_is_terminal_and_all_targets_exist(self):
        self.assertEqual(TRANSITIONS["closed"], [])
        for targets in TRANSITIONS.values():
            for t in targets:
                self.assertIn(t, TRANSITIONS)
        self.assertTrue(set(OPEN_STATES) <= set(TRANSITIONS))


class TimeUtil(unittest.TestCase):
    def test_aware(self):
        naive = datetime(2026, 1, 1, 12, 0)
        self.assertEqual(aware(naive).tzinfo, timezone.utc)
        self.assertIsNone(aware(None))
        already = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.assertIs(aware(already), already)


if __name__ == "__main__":
    unittest.main()
