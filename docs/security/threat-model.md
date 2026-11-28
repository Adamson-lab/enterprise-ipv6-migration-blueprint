# Threat Model

Covers forged or replayed cutover webhooks (`X-Signature-256` + `X-Timestamp`), stale rollout workers after lease takeover (`StaleCutoverToken`), and out-of-window or non-`/64` mutations.
