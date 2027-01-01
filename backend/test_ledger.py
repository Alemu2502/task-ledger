"""Comprehensive unit, ACID rollback, idempotency, and race-condition tests."""

import asyncio
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient
import httpx

from backend.domain import DomainError, InsufficientFundsError, Money, Wallet
from backend.main import create_app

class TestTaskLedger(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self._db_path = str(Path(self._tmp_dir.name) / "test_ledger.db")
        self.app = create_app(db_path=self._db_path)
        self.client = TestClient(self.app)
        self.client.__enter__()

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        self._tmp_dir.cleanup()

    def test_oop_wallet_encapsulation_and_invariants(self) -> None:
        wallet = Wallet(wallet_id="w-1", owner="Alice", balance_cents=1000)
        wallet.debit(Money(400))
        self.assertEqual(wallet.balance_cents, 600)

        with self.assertRaises(InsufficientFundsError):
            wallet.debit(Money(700))

        with self.assertRaises(DomainError):
            Money(-50)

    def test_acid_atomicity_rolls_back_entire_batch_on_partial_failure(self) -> None:
        self.client.post("/api/v1/wallets", json={"wallet_id": "treasury", "owner": "Corp", "initial_balance_cents": 1000})
        self.client.post("/api/v1/wallets", json={"wallet_id": "alice", "owner": "Alice", "initial_balance_cents": 0})
        self.client.post("/api/v1/wallets", json={"wallet_id": "bob", "owner": "Bob", "initial_balance_cents": 0})

        res = self.client.post(
            "/api/v1/transfers/batch",
            headers={"Idempotency-Key": "idem-atomic-001"},
            json={
                "transfers": [
                    {"from_wallet_id": "treasury", "to_wallet_id": "alice", "amount_cents": 600},
                    {"from_wallet_id": "treasury", "to_wallet_id": "bob", "amount_cents": 600},
                ]
            },
        )
        self.assertEqual(res.status_code, 422)

        wallets = {w["wallet_id"]: w["balance_cents"] for w in self.client.get("/api/v1/wallets").json()["wallets"]}
        self.assertEqual(wallets["treasury"], 1000)
        self.assertEqual(wallets["alice"], 0)
        self.assertEqual(wallets["bob"], 0)

        ledger_page = self.client.get("/api/v1/ledger").json()
        self.assertEqual(ledger_page["entries"], [])
        self.assertEqual(ledger_page["total_count"], 0)

    def test_idempotency_replay_and_payload_conflict(self) -> None:
        self.client.post("/api/v1/wallets", json={"wallet_id": "src", "owner": "Src", "initial_balance_cents": 5000})
        self.client.post("/api/v1/wallets", json={"wallet_id": "dst", "owner": "Dst", "initial_balance_cents": 0})

        payload = {"transfers": [{"from_wallet_id": "src", "to_wallet_id": "dst", "amount_cents": 1000}]}

        first = self.client.post("/api/v1/transfers/batch", headers={"Idempotency-Key": "idem-key-999"}, json=payload)
        self.assertEqual(first.status_code, 201)
        self.assertFalse(first.json()["replayed"])

        replay = self.client.post("/api/v1/transfers/batch", headers={"Idempotency-Key": "idem-key-999"}, json=payload)
        self.assertEqual(replay.status_code, 200)
        self.assertTrue(replay.json()["replayed"])
        self.assertEqual(first.json()["batch_id"], replay.json()["batch_id"])

        conflict = self.client.post(
            "/api/v1/transfers/batch",
            headers={"Idempotency-Key": "idem-key-999"},
            json={"transfers": [{"from_wallet_id": "src", "to_wallet_id": "dst", "amount_cents": 2000}]},
        )
        self.assertEqual(conflict.status_code, 409)

        wallets = {w["wallet_id"]: w["balance_cents"] for w in self.client.get("/api/v1/wallets").json()["wallets"]}
        self.assertEqual(wallets["src"], 4000)
        self.assertEqual(wallets["dst"], 1000)

    def test_concurrent_race_condition_prevents_double_spend(self) -> None:
        """Fire 10 parallel requests trying to spend $10 from a wallet that only holds $10."""
        self.client.post("/api/v1/wallets", json={"wallet_id": "vault", "owner": "Vault", "initial_balance_cents": 1000})
        self.client.post("/api/v1/wallets", json={"wallet_id": "user", "owner": "User", "initial_balance_cents": 0})

        async def _fire_storm() -> list[int]:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="http://testserver",
            ) as async_client:
                tasks = [
                    async_client.post(
                        "/api/v1/transfers/batch",
                        headers={"Idempotency-Key": f"race-key-{idx:03d}"},
                        json={"transfers": [{"from_wallet_id": "vault", "to_wallet_id": "user", "amount_cents": 1000}]},
                    )
                    for idx in range(10)
                ]
                responses = await asyncio.gather(*tasks)
                return [r.status_code for r in responses]

        statuses = asyncio.run(_fire_storm())
        self.assertEqual(statuses.count(201), 1)
        self.assertEqual(statuses.count(422), 9)

        wallets = {w["wallet_id"]: w["balance_cents"] for w in self.client.get("/api/v1/wallets").json()["wallets"]}
        self.assertEqual(wallets["vault"], 0)
        self.assertEqual(wallets["user"], 1000)

if __name__ == "__main__":
    unittest.main(verbosity=2)
