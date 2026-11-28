from dataclasses import dataclass
import hashlib
import json
from typing import Any


@dataclass(frozen=True)
class AuditRecord:
    seq: int
    prev_hash: str
    kind: str
    fencing_token: int
    payload_json: str
    record_hash: str


def chain_hash(seq: int, prev_hash: str, kind: str, fencing_token: int, payload_json: str) -> str:
    raw = f"{seq}|{prev_hash}|{kind}|{fencing_token}|{payload_json}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class HashChainedAudit:
    def __init__(self) -> None:
        self._entries: list[AuditRecord] = []

    def append(self, kind: str, fencing_token: int, payload: dict[str, Any]) -> AuditRecord:
        seq = len(self._entries) + 1
        prev_hash = self._entries[-1].record_hash if self._entries else "0" * 64
        payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        record_hash = chain_hash(seq, prev_hash, kind, fencing_token, payload_json)
        rec = AuditRecord(
            seq=seq,
            prev_hash=prev_hash,
            kind=kind,
            fencing_token=fencing_token,
            payload_json=payload_json,
            record_hash=record_hash,
        )
        self._entries.append(rec)
        return rec

    def verify(self) -> tuple[bool, str]:
        prev = "0" * 64
        for idx, rec in enumerate(self._entries, start=1):
            if rec.seq != idx:
                return False, f"sequence gap at {idx}"
            if rec.prev_hash != prev:
                return False, f"prev_hash mismatch at seq {rec.seq}"
            expected = chain_hash(rec.seq, rec.prev_hash, rec.kind, rec.fencing_token, rec.payload_json)
            if expected != rec.record_hash:
                return False, f"hash mismatch at seq {rec.seq}"
            prev = rec.record_hash
        return True, "ok"

    def entries(self) -> list[AuditRecord]:
        return list(self._entries)
