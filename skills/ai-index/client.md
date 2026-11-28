# Address reporting client

`Client/UDPClient.py` selects a current public IPv4 from the configured WAN endpoint, the macOS gateway lookup, or the public IP services. It skips reporting if all eligible sources fail. It signs the report when a runtime key is configured. The one-shot flag and the recurring client share the same send path.

Use `CLIENT_DOMAIN_NAME_OVERRIDE` for the DNS record and `SERVER_DOMAIN_NAME_OVERRIDE` for the UDP receiver. The client image defaults to `la.qyp.life` for the receiver. The default UDP port is `7171`. The [deployment guide](../../README.md) documents the runtime overrides.
