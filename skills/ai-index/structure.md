# Structure

Keep WAN discovery and UDP sending in the client. Keep report authentication, DNS comparison, and provider updates in the server. Keep direct IPv4 requests and scheduling in the direct reporter. Each Dockerfile packages its own entry point. Use the [recovery skill](../docker-disaster-recovery/SKILL.md) for host-loss procedures.
