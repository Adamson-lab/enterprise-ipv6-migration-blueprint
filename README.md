# Enterprise IPv6 Migration Blueprint

Built and tested on Python 3.12.

Segment request validation, `.tfvars.json` compilation, OPA policy checks, monotonic lease fencing tokens, SHA-256 hash-chained audit logging, and Terraform IPv6 modules for enterprise estates.

## 1. Executive Summary

Moving an enterprise network straight to IPv6-only without testing dual-stack routing, DNS64/NAT64 reachability, and change windows breaks reachability across regional segments. This repository validates IPv6 `/64` segment requests, compiles deterministic variables under `generated/`, enforces OPA policies, guards cutover workers with fencing tokens, and writes hash-chained audit records.

## 2. Business Context

| Item | Statement |
| --- | --- |
| Problem | Uncoordinated IPv6 rollouts causing prefix overlap, stale worker race conditions, and missing audit trails |
| Stakeholders | Network engineering, cloud platform, security, operations, architecture review |
| Drivers | Predictable cutovers, monotonic takeover safety, verifiable audit history |
| Constraints | Requires `/64` IPv6 prefixes and UTC change windows with up to 15m incident grace locks |
| Verification baseline | Unit, seed/conflict, stale-token chaos, and benchmark checks run locally |

## 3. Architecture at a Glance

```mermaid
flowchart TB
    subgraph OperatorZone["Rollout Operator Edge"]
        Runner["Cutover Runner"]
    end

    subgraph ControlZone["IPv6 Cutover Control Plane"]
        API["FastAPI Server :8080"]
        Registry["SubnetLeaseRegistry"]
        Audit["HashChainedAudit"]
        API --> Registry
        Registry --> Audit
    end

    subgraph PolicyAndCloud["Policy and Cloud Services"]
        OPA["OPA :8181"]
        AWS["LocalStack EC2, S3 & STS :4566"]
    end

    subgraph ExecZone["Cutover Execution Plane"]
        Executor["EnterpriseIpv6Executor"]
    end

    Runner -->|"HTTP + HMAC-SHA256 :8080"| API
    API -->|"HTTP REST Rego Eval :8181"| OPA
    API --> Executor
    Executor -->|"check_token"| Registry
    Executor -->|"boto3 EC2 & S3 :4566"| AWS
```

## 4. Key Design Decisions

| ADR | Decision | Rejected alternative |
| --- | --- | --- |
| 0001 | Keep IPv4 alongside IPv6 during `dual-stack` and `nat64-dns64` rollouts | Immediate single-step IPv6-only cutover across all subnets |
| 0002 | Use monotonic fencing tokens per segment lease | Last-writer-wins route updates without token checks |
| 0003 | Chain SHA-256 hashes across audit records | Mutable log rows without digest verification |

## 5. Scope

- **In scope:** Segment request files under `requests/`, `.tfvars.json` generation under `generated/`, OPA allocation/window policies under `policies/`, Terraform modules/stacks under `infra/`, lease/audit Python code under `src/ipv6ctl/` and `ledger/`, and tests under `tests/`.
- **Out of scope:** Direct hardware router CLI pushes, multi-region live cloud applies without sandbox verification, and cross-process distributed consensus.

## 6. Quick Start

```bash
make validate
make compile
python3 -m unittest discover -s tests -p "test_*.py" -v
```

## 7. Repository Map

| Path | Content |
| --- | --- |
| `requests/` | Input IPv6 segment definitions |
| `schema/`, `config/`, `matrices/` | JSON Schema contract, estate defaults, and transition mode matrix |
| `generated/` | Compiled `.tfvars.json` files per segment |
| `infra/modules/`, `infra/stacks/` | Terraform IPv6 modules and stack wiring |
| `policies/` | OPA Rego allocation and UTC change-window policies |
| `src/ipv6ctl/`, `ledger/` | Lease registry, HMAC verification, EC2/S3 executor, and SHA-256 audit chain |
| `diagrams/`, `docs/`, `evidence/` | Mermaid diagrams, ADRs, runbooks, threat model, and test notes |
| `scripts/`, `tests/` | Preflight probe, compiler, seeder, and unit/chaos/benchmark suite |

## 8. Validation Status

| Check | Status |
| --- | --- |
| Request validation and compilation (`make validate && make compile`) | Tested locally |
| Unit, seed/conflict, stale-token chaos, and benchmark (`make test`) | Ran 5 tests in 0.070s (`OK`); `BENCH lease+check+audit (2000 ops): 49.52 ms (24.76 us/op)` |
| Live AWS S3/STS and OPA probes (`make doctor` with LocalStack + OPA running) | Requires running containers or AWS credentials |

## 9. Common Errors and Fixes

- `x s3 write/delete probe failed on bucket=...: An error occurred (AccessDenied) when calling the PutObject operation`: grant `s3:PutObject` and `s3:DeleteObject` on `IPV6_AUDIT_BUCKET` or verify `AWS_ENDPOINT_URL`.
- `x opa health check failed at http://localhost:8181`: start OPA or check that port `8181` is reachable.

## 10. Not Wired Yet

- No external database persisting `SubnetLeaseRegistry` or `HashChainedAudit` across processes.
- No live cloud VPC IPv6 prefix association, route-table push, or BGP session automation wired to production credentials.
- No pagination loop over `describe_vpcs` `NextToken`.

## 11. Roadmap and Contributing

See `ROADMAP.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, and `SECURITY.md`.

## 12. License

MIT.
