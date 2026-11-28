# Docker-UDPIPUpdate

The client reports an observed public IPv4 to a UDP receiver, and the receiver submits DNS updates. Use the [project AI index](skills/ai-index/SKILL.md) for source ownership and verification.

- For Docker host-loss recovery, follow `skills/docker-disaster-recovery/SKILL.md`; stage and verify Drive bundles before restoring runtime paths.
- Keep receiver provisioning, DNS update credentials and deployment overrides in their actual runtime owners. Verify a DNS change at the authoritative record when testing a live update.
