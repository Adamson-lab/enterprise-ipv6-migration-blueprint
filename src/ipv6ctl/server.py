from datetime import datetime, timezone
import json
import os
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
import httpx

from ledger.audit_chain import HashChainedAudit
from src.ipv6ctl.rollout import (
    EnterpriseIpv6Executor,
    StaleCutoverToken,
    SubnetLeaseConflict,
    SubnetLeaseRegistry,
    verify_cutover_request,
)

app = FastAPI(title="enterprise-ipv6-migration-blueprint", version="0.1.0")

AUDIT = HashChainedAudit()
REGISTRY = SubnetLeaseRegistry(audit=AUDIT, ttl_sec=25.0)


def _eval_opa(opa_url: str, opa_input: dict[str, Any]) -> tuple[bool, str]:
    base = opa_url.rstrip("/")
    with httpx.Client(timeout=3.0) as client:
        r1 = client.post(f"{base}/v1/data/ipv6/allocation", json={"input": opa_input})
        r1.raise_for_status()
        d1 = r1.json().get("result") or {}
        if not d1.get("allow", False):
            return False, d1.get("reason", "denied by IPv6 allocation policy")

        r2 = client.post(f"{base}/v1/data/ipv6/window", json={"input": opa_input})
        r2.raise_for_status()
        d2 = r2.json().get("result") or {}
        if not d2.get("allow", False):
            return False, d2.get("reason", "denied by cutover window policy")

        return True, d2.get("reason", "allowed")


@app.get("/healthz")
def healthz() -> dict[str, Any]:
    ok, msg = AUDIT.verify()
    return {
        "status": "ok" if ok else "degraded",
        "audit_status": msg,
        "utc_time": datetime.now(timezone.utc).isoformat(),
        "state": REGISTRY.snapshot(),
    }


@app.post("/v1/ipv6/cutovers")
async def cutover_ipv6_segment(
    request: Request,
    x_signature_256: str | None = Header(default=None, alias="X-Signature-256"),
    x_timestamp: str | None = Header(default=None, alias="X-Timestamp"),
) -> dict[str, Any]:
    raw_body = await request.body()
    secret = os.getenv("WEBHOOK_HMAC_SECRET", "local-dev-ipv6-migration-secret")
    valid, reason = verify_cutover_request(secret, x_signature_256, x_timestamp, raw_body)
    if not valid:
        raise HTTPException(status_code=401, detail={"error": reason})

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail={"error": "malformed json payload"})

    segment_id = str(payload.get("segment_id", "seg-lagos-core-01"))
    ipv6_prefix = str(payload.get("ipv6_prefix", "2001:db8:1001::/64"))
    transition_mode = str(payload.get("transition_mode", "dual-stack"))
    estate_tier = str(payload.get("estate_tier", "prod-core"))
    holder_id = str(payload.get("holder_id", "rollout-worker-1"))
    role = str(payload.get("operator_role", "net-arch"))
    grace_lock = payload.get("grace_lock") or {}
    grace_mins = int(grace_lock.get("extra_minutes", 0)) if grace_lock.get("active") else 0
    now_utc = datetime.now(timezone.utc)

    opa_url = os.getenv("OPA_URL", "http://localhost:8181")
    try:
        allowed, policy_reason = _eval_opa(
            opa_url,
            {
                "segment_id": segment_id,
                "ipv6_prefix": ipv6_prefix,
                "transition_mode": transition_mode,
                "estate_tier": estate_tier,
                "operator_role": role,
                "utc_hour": now_utc.hour,
                "grace_lock": grace_lock,
            },
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"error": f"opa check failed: {exc}"})

    if not allowed:
        raise HTTPException(status_code=403, detail={"error": policy_reason})

    subnet_key = f"{segment_id}:{ipv6_prefix}"
    try:
        lease = REGISTRY.acquire(
            subnet_key=subnet_key,
            holder_id=holder_id,
            now_utc=now_utc.timestamp(),
            grace_extension_sec=grace_mins * 60.0,
        )
    except SubnetLeaseConflict as exc:
        raise HTTPException(status_code=409, detail={"error": str(exc)})

    executor = EnterpriseIpv6Executor(
        registry=REGISTRY,
        region=os.getenv("AWS_REGION", "us-east-1"),
        endpoint_url=os.getenv("AWS_ENDPOINT_URL", "http://localhost:4566"),
        bucket=os.getenv("IPV6_AUDIT_BUCKET", "enterprise-ipv6-migration-audit"),
    )
    try:
        receipt = executor.apply_cutover(
            segment_id=segment_id,
            ipv6_prefix=ipv6_prefix,
            transition_mode=transition_mode,
            fencing_token=lease.fencing_token,
            now_utc=now_utc.timestamp(),
        )
    except StaleCutoverToken as exc:
        raise HTTPException(status_code=409, detail={"error": str(exc)})
    except ValueError as exc:
        raise HTTPException(status_code=400, detail={"error": str(exc)})
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"error": f"cutover failed: {exc}"})

    chain_ok, _ = AUDIT.verify()
    return {
        "status": "applied",
        "policy_reason": policy_reason,
        "fencing_token": lease.fencing_token,
        "audit_chain_valid": chain_ok,
        "cutover": {
            "segment_id": receipt.segment_id,
            "ipv6_prefix": receipt.ipv6_prefix,
            "transition_mode": receipt.transition_mode,
            "s3_bucket": receipt.s3_bucket,
            "s3_key": receipt.s3_key,
            "audit_hash": receipt.audit_hash,
        },
    }
