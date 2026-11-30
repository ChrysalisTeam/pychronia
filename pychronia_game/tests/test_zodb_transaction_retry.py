from unittest import TestCase, mock

import pymysql

from pychronia_game.common import AbnormalUsageError
from pychronia_game.datamanager import datamanager_tools
from pychronia_game.datamanager.datamanager_tools import zodb_transaction


class ZodbTransactionRetryTest(TestCase):
    """Stale RelStorage/PyMySQL connections must trigger a retry, not a 500."""

    def setUp(self):
        patchers = [
            mock.patch.object(datamanager_tools, "begin_transaction_with_autoreconnect"),
            mock.patch.object(datamanager_tools.transaction, "commit"),
            mock.patch.object(datamanager_tools.transaction, "abort"),
            mock.patch.object(datamanager_tools.time, "sleep"),  # keep tests fast
        ]
        (self.begin, self.commit, self.abort, _sleep) = [p.start() for p in patchers]
        for p in patchers:
            self.addCleanup(p.stop)

    def _make_func(self):
        calls = []

        @zodb_transaction
        def func():
            calls.append(1)
            return "result"

        return func, calls

    def test_no_error(self):
        func, calls = self._make_func()
        self.assertEqual(func(), "result")
        self.assertEqual(len(calls), 1)
        self.commit.assert_called_once()

    def test_already_closed_error_is_retried(self):
        # exact error seen in prod, raised by transaction.commit()
        self.commit.side_effect = [pymysql.err.Error("Already closed"), None]
        func, calls = self._make_func()
        self.assertEqual(func(), "result")
        self.assertEqual(len(calls), 2)  # function re-run on fresh connection
        self.abort.assert_called()  # failed transaction was cleaned up

    def test_persistent_connection_error_eventually_raises(self):
        self.commit.side_effect = pymysql.err.Error("Already closed")
        func, calls = self._make_func()
        with self.assertRaises(AbnormalUsageError):
            func()
        self.assertEqual(len(calls), 5)

    def test_unrelated_exception_is_not_swallowed(self):
        @zodb_transaction
        def func():
            raise ValueError("boom")

        with self.assertRaises(ValueError):
            func()
        self.abort.assert_called_once()
