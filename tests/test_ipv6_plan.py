import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ledger.audit_chain import HashChainedAudit
from scripts.compile_segments import compile_requests
from scripts.preflight import run_preflight
from scripts.seed_ipv6_estate import seed_estate_segments
from src.ipv6ctl.rollout import (
    EnterpriseIpv6Executor,
    StaleCutoverToken,
    SubnetLeaseConflict,
    SubnetLeaseRegistry,
    sign_cutover_request,
    verify_cutover_request,
)


class TestEnterpriseIpv6Plan(unittest.TestCase):
    def setUp(self) -> None:
        self.chain = HashChainedAudit()
        self.reg = SubnetLeaseRegistry(audit=self.chain, ttl_sec=25.0)
        self.fake_ec2 = MagicMock()
        self.fake_ec2.describe_vpcs.return_value = {"Vpcs": []}
        self.fake_s3 = MagicMock()
        self.exe = EnterpriseIpv6Executor(
            registry=self.reg,
            region="us-east-1",
            endpoint_url=None,
            bucket="test-ipv6-bucket",
            ec2_client=self.fake_ec2,
            s3_client=self.fake_s3,
        )

    def test_apply_cutover_and_verify_chain(self) -> None:
        t0 = 1764267000.0
        lease = self.reg.acquire("seg-lagos-core-01:2001:db8:1001::/64", "rollout-worker-1", now_utc=t0, grace_extension_sec=600.0)
        rec = self.exe.apply_cutover(
            segment_id="seg-lagos-core-01",
            ipv6_prefix="2001:db8:1001::/64",
            transition_mode="dual-stack",
            fencing_token=lease.fencing_token,
            now_utc=t0 + 1,
        )
        self.assertEqual(rec.fencing_token, 1)
        ok, msg = self.chain.verify()
        self.assertTrue(ok, msg)
        self.fake_s3.put_object.assert_called_once()

    def test_seed_compile_and_subnet_lease_conflict(self) -> None:
        seeded = seed_estate_segments(self.exe, self.reg, now_utc=1764267000.0)
        self.assertEqual(len(seeded), 3)
        ok, _ = self.chain.verify()
        self.assertTrue(ok)

        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            (tpath / "requests").mkdir()
            (tpath / "requests" / "seg-test.json").write_text(
                json.dumps({"segment_id": "seg-test", "ipv6_prefix": "2001:db8:1099::/64"})
            )
            compiled = compile_requests(tpath)
            self.assertEqual(compiled["compiled_count"], 1)
            self.assertTrue((tpath / "generated" / "seg-test.tfvars.json").exists())

        with self.assertRaises(SubnetLeaseConflict):
            self.reg.acquire("seg-lagos-core-01:2001:db8:1001::/64", "rollout-worker-2", now_utc=1764267002.0)

    def test_chaos_stale_token_rejected_after_failover(self) -> None:
        t0 = 1764267000.0
        stale = self.reg.acquire("seg-london-edge-02:2001:db8:1002::/64", "rollout-worker-1", now_utc=t0)
        # Worker-1 stalls past lease expiry and worker-2 takes over with a higher fencing token.
        fresh = self.reg.acquire("seg-london-edge-02:2001:db8:1002::/64", "rollout-worker-2", now_utc=t0 + 30)
        self.assertGreater(fresh.fencing_token, stale.fencing_token)

        with self.assertRaises(StaleCutoverToken):
            self.exe.apply_cutover(
                segment_id="seg-london-edge-02",
                ipv6_prefix="2001:db8:1002::/64",
                transition_mode="ipv6-only-edge",
                fencing_token=stale.fencing_token,
                now_utc=t0 + 31,
            )

    def test_hmac_and_preflight_no_live(self) -> None:
        secret = "ipv6-secret"
        body = b'{"segment_id":"seg-lagos-core-01","ipv6_prefix":"2001:db8:1001::/64"}'
        now = 1764267000
        sig = sign_cutover_request(secret, now, body)
        ok, _ = verify_cutover_request(secret, sig, str(now), body, now_unix=now)
        self.assertTrue(ok)
        self.assertEqual(run_preflight(live=False), 0)

    def test_bench_lease_and_audit(self) -> None:
        chain = HashChainedAudit()
        reg = SubnetLeaseRegistry(audit=chain, ttl_sec=30.0)
        base = 1764267000.0
        iters = 2000
        t0 = time.perf_counter()
        for i in range(iters):
            key = f"seg-{i % 8}:2001:db8:1001::/64"
            lease = reg.acquire(key, f"w-{i % 3}", now_utc=base + (i * 35.0))
            self.assertTrue(reg.check_token(key, lease.fencing_token, now_utc=base + (i * 35.0)))
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        ok, _ = chain.verify()
        self.assertTrue(ok)
        print(f"BENCH lease+check+audit ({iters} ops): {elapsed_ms:.2f} ms ({(elapsed_ms / iters) * 1000:.2f} us/op)")


if __name__ == "__main__":
    unittest.main()
