# UDP IP Update System

## Client deployment

New client images built from this source send reports to `la.qyp.life:7171/udp` and updates `cn.qyp.life` by default. For an explicit runtime configuration, set both overrides in the router's container project:

```text
CLIENT_DOMAIN_NAME_OVERRIDE=cn.qyp.life
SERVER_DOMAIN_NAME_OVERRIDE=la.qyp.life
```

The receiving host must run the UDP update server on port 7171 and have working access to the DNS updater. The client logs the observed public IPv4 separately from the DNS record returned by its resolver. It skips sending when it cannot observe a public IPv4. Set `WAN_IP_SOURCE_URL` and `WAN_IP_SOURCE_REQUIRED=1` when a router endpoint is the authoritative source.

## Server Start Command
```bash
docker rm -f udpserver && docker pull --platform linux/arm64 qinbatista/udpserver && docker run -d --platform linux/arm64 --name udpserver --restart=always -p 7171:7171/udp -e IP_MONITOR_INTERVAL_MINUTES=1 -e SERVER_DOMAIN_NAME=timov4.qyp.life qinbatista/udpserver
```

The client now sends UDP IP updates every interval (default: 1 minute), and the server checks local DNS first: if the domain already points to that IP it skips updating, otherwise it keeps uploading until DNS matches.
