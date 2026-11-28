package ipv6.window

import rego.v1

default allow := false
default reason := "denied: IPv6 cutover outside UTC maintenance window without active grace lock"

# Allow off-window cutovers up to 15 minutes during an active incident with an approved role.
grace_window if {
	input.grace_lock.active == true
	count(input.grace_lock.incident_id) >= 4
	input.grace_lock.extra_minutes <= 15
	input.operator_role in {"net-arch", "incident-lead"}
}

allow if {
	grace_window
}

allow if {
	not grace_window
	input.operator_role in {"net-arch", "incident-lead", "cutover-bot"}
	input.utc_hour >= 1
	input.utc_hour <= 23
}

reason := "allowed via active 15m incident grace window" if {
	allow
	grace_window
}

reason := "allowed within UTC IPv6 cutover window" if {
	allow
	not grace_window
}
