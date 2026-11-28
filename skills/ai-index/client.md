# Address reporting client

`Client/UDPClient.py` selects a current public IPv4 from the configured HTTP or NAT-PMP WAN endpoint, the macOS gateway lookup, or the public IP services. Use `nat-pmp://<router-LAN-IPv4>` to observe the physical router from Docker. Requiring the WAN source suppresses public IP fallback through a VPN. The one-shot flag and the recurring client use the same send path.

Supply the DNS record, UDP receiver, and shared key at runtime. Existing `_OVERRIDE` variables take precedence over the base domain settings. The public client image requires the key, logs to standard output, and uses UDP `7171` by default. The [deployment guide](../../README.md) owns the pull-and-start example and runtime settings.

`Client/MacUDPBridge.py` runs on a Docker Desktop Mac host when the VPN interferes with container DNS or NAT-PMP. It reads the WAN address and forwards signed datagrams on the physical interface. The container reaches its loopback services through `host.docker.internal`.
