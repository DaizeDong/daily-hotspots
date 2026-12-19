import json
import os
import unittest
import urllib.error
from unittest.mock import patch

import identity_sweep as sweep


@patch.dict(os.environ, {"BLIPBIRD_API_KEY": " new ", "TWITTERAPI_IO_TOKEN": "old"}, clear=True)
class IdentityTests(unittest.TestCase):
    def setUp(self):
        opener = patch("urllib.request.build_opener")
        self.open = opener.start().return_value.open
        self.addCleanup(opener.stop)

    def reply(self, body):
        self.open.return_value.__enter__.return_value.read.return_value = json.dumps(body).encode()

    def test_enabled_only_in_serial_and_parallel(self):
        user = {"userName": "alice", "statusesCount": 3}
        self.reply({"status": "success", "data": user})
        reader = sweep.load_reader()
        roster = [{"handle": h, "enabled": h != "off"} for h in ("alice", "alice_old", "off")]
        for workers in (1, 2):
            self.assertEqual(sweep.sweep(roster, reader, 0, 1, workers), {"alice": user, "alice_old": user})
        self.assertEqual(self.open.call_count, 4)
        for call in self.open.call_args_list:
            req = call.args[0]
            self.assertEqual(req.host, "api.blipbird.com")
            self.assertEqual(req.get_header("X-api-key"), "new")

    def test_only_explicit_not_found_counts_as_gone(self):
        reader = sweep.load_reader()
        self.reply({"status": "error", "msg": "user not found"})
        self.assertIsNone(sweep.fetch_one("alice", reader, 1))
        self.reply({"status": "error", "msg": "quota exceeded"})
        with self.assertRaises(RuntimeError):
            sweep.fetch_one("alice", reader, 1, retries=1)

    def test_410_aborts_instead_of_marking_a_handle_dead_or_retrying(self):
        os.environ["BLIPBIRD_API_KEY"] = " "
        self.open.side_effect = urllib.error.HTTPError("url", 410, "Gone", {}, None)
        with self.assertRaisesRegex(RuntimeError, "410"):
            sweep.fetch_one("alice", sweep.load_reader(), 1)
        self.open.assert_called_once()
        req = self.open.call_args.args[0]
        self.assertEqual(req.host, "api.twitterapi.io")
        self.assertEqual(req.get_header("X-api-key"), "old")

    def test_no_credential_in_repr_or_redirect(self):
        self.assertNotIn("new", repr(sweep.load_reader()))
        self.assertIsNone(sweep.NoRedirect().redirect_request(None, None, 302, "", {}, "url"))
