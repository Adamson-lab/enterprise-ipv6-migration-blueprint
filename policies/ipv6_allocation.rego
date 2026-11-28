package ipv6.allocation

import rego.v1

default allow := false
default reason := "denied: dual-stack mode, IPv6 /64 prefix, or estate scope not approved"

allow if {
	input.transition_mode in {"dual-stack", "ipv6-only-edge", "nat64-dns64"}
	startswith(input.ipv6_prefix, "2001:db8:")
	endswith(input.ipv6_prefix, "::/64")
	input.estate_tier in {"prod-core", "edge-ingress", "shared-services"}
}

reason := "allowed: IPv6 /64 allocation meets enterprise dual-stack migration rules" if {
	allow
}
