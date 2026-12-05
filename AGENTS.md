# AWS DDNS

The client reports a public IPv4 to the UDP server on port 7010. The server applies DNS updates through AWS Lambda. The direct reporter calls a host's AWS Lambda endpoint over IPv4. Use the [project AI index](skills/ai-index/SKILL.md) for source ownership and verification.

- For Docker host-loss recovery, follow `skills/docker-disaster-recovery/SKILL.md`; stage and verify Drive bundles before restoring runtime paths.
- Keep receiver provisioning, DNS update credentials and deployment overrides in their actual runtime owners. Verify a DNS change at the authoritative record when testing a live update.
