# Address reporting client

`Client/UDPClient.py` selects a current public IPv4 from the configured HTTP or NAT-PMP WAN endpoint, the macOS gateway lookup, or the public IP services. Use `nat-pmp://<router-LAN-IPv4>` for Docker hosts that must observe the physical router. Requiring the WAN source suppresses public IP fallback through a VPN. The client signs the report when a runtime key is configured. The one-shot flag and the recurring client share the same send path.

Use `CLIENT_DOMAIN_NAME_OVERRIDE` for the DNS record and `SERVER_DOMAIN_NAME_OVERRIDE` for the UDP receiver. The client image packages the reporter and its requirements and defaults to `cn.qyp.life` and `la.qyp.life:7171/UDP`. The [deployment guide](../../README.md) documents the runtime overrides.
