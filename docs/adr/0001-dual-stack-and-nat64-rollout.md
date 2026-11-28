# ADR 0001: Dual-Stack and NAT64 Cutover Controls

Keep IPv4 running alongside IPv6 during `dual-stack` and `nat64-dns64` rollouts, require `/64` allocations, and gate cutovers with monotonic fencing tokens and UTC windows.
