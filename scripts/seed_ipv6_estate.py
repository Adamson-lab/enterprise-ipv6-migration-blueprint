import json
import os
from pathlib import Path
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ledger.audit_chain import HashChainedAudit
from src.ipv6ctl.rollout import EnterpriseIpv6Executor, SubnetLeaseRegistry

INITIAL_SEGMENTS = [
    ("seg-lagos-core-01", "2001:db8:1001::/64", "dual-stack", "seed-worker-1"),
    ("seg-london-edge-02", "2001:db8:1002::/64", "ipv6-only-edge", "seed-worker-1"),
    ("seg-frankfurt-shared-03", "2001:db8:1003::/64", "nat64-dns64", "seed-worker-1"),
]


def seed_estate_segments(
    executor: EnterpriseIpv6Executor,
    registry: SubnetLeaseRegistry,
    now_utc: float = 1764267000.0,
) -> list[dict]:
    rows = []
    for idx, (seg_id, prefix, mode, holder) in enumerate(INITIAL_SEGMENTS, start=1):
        key = f"{seg_id}:{prefix}"
        lease = registry.acquire(subnet_key=key, holder_id=holder, now_utc=now_utc + idx)
        rec = executor.apply_cutover(
            segment_id=seg_id,
            ipv6_prefix=prefix,
            transition_mode=mode,
            fencing_token=lease.fencing_token,
            now_utc=now_utc + idx,
        )
        rows.append({
            "segment_id": rec.segment_id,
            "ipv6_prefix": rec.ipv6_prefix,
            "s3_key": rec.s3_key,
            "audit_hash": rec.audit_hash,
        })
    return rows


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    env_file = root / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

    chain = HashChainedAudit()
    reg = SubnetLeaseRegistry(audit=chain, ttl_sec=60.0)
    exe = EnterpriseIpv6Executor(
        registry=reg,
        region=os.getenv("AWS_REGION", "us-east-1"),
        endpoint_url=os.getenv("AWS_ENDPOINT_URL", "http://localhost:4566"),
        bucket=os.getenv("IPV6_AUDIT_BUCKET", "enterprise-ipv6-migration-audit"),
    )
    seeded = seed_estate_segments(exe, reg)
    print(json.dumps({"seeded": len(seeded), "chain_ok": chain.verify()[0], "segments": seeded}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
