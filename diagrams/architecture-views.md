# Architecture Views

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

```mermaid
sequenceDiagram
    autonumber
    participant R as Cutover Runner
    participant S as FastAPI Server :8080
    participant O as OPA :8181
    participant L as SubnetLeaseRegistry
    participant E as EnterpriseIpv6Executor

    R->>S: POST /v1/ipv6/cutovers
    S->>S: verify_cutover_request
    alt Invalid HMAC or stale timestamp
        S-->>R: 401 Unauthorized
    else Signature valid
        par Allocation and window evaluation
            S->>O: POST /v1/data/ipv6/allocation
            S->>O: POST /v1/data/ipv6/window
        end
        alt Policy denied
            S-->>R: 403 Forbidden
        else Policy allowed
            critical Lease acquisition
                S->>L: acquire(subnet_key, holder_id)
            option Active conflict
                S-->>R: 409 Conflict
            end
            S->>E: apply_cutover(fencing_token)
            alt Stale or expired token
                E-->>S: StaleCutoverToken
                S-->>R: 409 Conflict
            else Valid token
                E-->>S: CutoverReceipt
                S-->>R: 200 OK
            end
        end
    end
```
