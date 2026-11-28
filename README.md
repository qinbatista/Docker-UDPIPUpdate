# UDP IP Update System

## Client deployment

The client reports the observed public IPv4 to `la.qyp.life:7171/udp` for the `cn.qyp.life` DNS record. Set these variables in the client runtime.

```text
CLIENT_DOMAIN_NAME_OVERRIDE=cn.qyp.life
SERVER_DOMAIN_NAME_OVERRIDE=la.qyp.life
UDP_REPORT_KEY_FILE=/run/udpipupdate/report.key
```

Install Python dependencies from `Client/requirements.txt` for a native client. On macOS, set `WAN_IP_SOURCE_URL=dns-sd://gateway` and `WAN_IP_SOURCE_REQUIRED=1` to use the router's reported WAN address. Other deployments can supply a router endpoint URL or use the existing public IP services. The client skips sending when it cannot observe a valid public IPv4.

Use `WAN_IP_SOURCE_URL=nat-pmp://192.168.10.1` in a container to query the physical gateway directly. Substitute the router's LAN IPv4 address for other deployments. Set `WAN_IP_SOURCE_REQUIRED=1` so the client skips the report if the router does not reply. The router must accept NAT-PMP address queries from the container's host network path.

```bash
docker run -d --name udpclient --restart unless-stopped \
  --env CLIENT_DOMAIN_NAME_OVERRIDE=cn.qyp.life \
  --env SERVER_DOMAIN_NAME_OVERRIDE=la.qyp.life \
  --env WAN_IP_SOURCE_URL=nat-pmp://192.168.10.1 \
  --env WAN_IP_SOURCE_REQUIRED=1 \
  --env UDP_REPORT_KEY_FILE=/run/udpipupdate/report.key \
  --mount "type=bind,source=$PWD/report.key,target=/run/udpipupdate/report.key,readonly" \
  qinbatista/udpclient:latest
```

Use `python3 Client/UDPClient.py --once` for a single report on macOS or Linux. On Windows use `py -3 Client/UDPClient.py --once` with a supported WAN source. A successful exit confirms the client sent a datagram. Check the receiver log and the authoritative DNS record for the result.

### Docker Desktop with a VPN on macOS

If Docker Desktop gets synthetic DNS answers or fails to reach the router's NAT-PMP service, run the bridge on the Mac host. Use the physical interface and its router address.

```bash
python3 Client/MacUDPBridge.py --interface en0 --gateway 192.168.10.1
```

The bridge reads the router's WAN IPv4 over NAT-PMP and forwards the container's UDP packets to `la.qyp.life:7171` over the physical interface. It uses the router's DNS to resolve the receiver. Both bridge listeners bind to the Mac's loopback address. Keep the bridge running with the container. To start after sign-in, run the bridge as a user LaunchAgent and enable Docker Desktop's sign-in startup.

```bash
docker run -d --name udpclient --restart unless-stopped \
  --env CLIENT_DOMAIN_NAME_OVERRIDE=cn.qyp.life \
  --env SERVER_DOMAIN_NAME_OVERRIDE=host.docker.internal \
  --env WAN_IP_SOURCE_URL=http://host.docker.internal:15351/wan-ip \
  --env WAN_IP_SOURCE_REQUIRED=1 \
  --env NO_PROXY=host.docker.internal \
  --env UDP_REPORT_KEY_FILE=/run/udpipupdate/report.key \
  --mount "type=bind,source=$PWD/report.key,target=/run/udpipupdate/report.key,readonly" \
  qinbatista/udpclient:latest
```

## Receiver deployment

Generate a 32-byte report key and provision it privately on both hosts. The receiver uses `UDP_REPORT_KEY_FILE` to read the key and `UDP_REPORT_DOMAIN=cn.qyp.life` to limit signed reports to that record. An unsigned receiver accepts loopback traffic for local use.

On the Linux Docker host, put `IPV4_DOMAIN_UPDATE_LAMBDA`, `SERVER_DOMAIN_NAME`, `UDP_REPORT_DOMAIN`, and `UDP_REPORT_KEY_FILE` in a private runtime environment file. Set the key path inside the container to `/run/udpipupdate/report.key`. Bind mount the key read-only. Cloud credentials and the updater URL belong in runtime configuration.

```bash
docker run -d --name udpserver --restart unless-stopped --publish 7171:7171/udp \
  --env-file ./udpserver.env \
  --mount "type=bind,source=$PWD/report.key,target=/run/udpipupdate/report.key,readonly" \
  qinbatista/udpserver:latest
```

Docker bridge networking publishes UDP 7171 to the host. Add the intended host address before the published port to restrict the binding to one interface. The host firewall and WAN gateway must pass UDP 7171. A signed report triggers the updater when the record differs. The receiver logs a matching record without making a redundant write.
