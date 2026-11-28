# Address reporting client

`Client/UDPClient.py` resolves the public IPv4 from the configured WAN endpoint or public IP services. When those sources fail, it skips reporting. The DNS lookup supplies the resolved record for logging. Docker uses the client process's exit status and reports invalid destination configuration during startup.

Use `CLIENT_DOMAIN_NAME_OVERRIDE` for the DNS record and `SERVER_DOMAIN_NAME_OVERRIDE` for the UDP receiver. The client image defaults to `la.qyp.life` for the receiver. The default UDP port is `7171`. The [deployment guide](../../README.md) documents the runtime overrides.
