# AWS DDNS

| Container | Purpose |
| --- | --- |
| `aws-ddns-client` | Sends its observed public IPv4 to the server on UDP 7010. |
| `aws-ddns-server` | Validates the signed report and calls AWS Lambda when the DNS record needs an update. |
| `aws-ddns-report` | Calls an AWS Lambda endpoint directly to update this host's public IPv4. |

## Start the public client image

The client reports a freshly observed public IPv4 to your UDP receiver. It supports Linux AMD64 and ARM64. Set the DNS record you own, the receiver address, and the path of the receiver's shared 32-byte report key.

The client sends a report at startup and at the start of each hour by default. The server listens continuously on UDP 7010 and calls AWS when the reported IPv4 differs from DNS. The client also checks receiver reachability hourly. `UPDATE_INTERVAL_SECONDS`, `UPDATE_ALIGN_INTERVAL`, and `PING_INTERVAL_SECONDS` control the client schedule.

Save the following as `udpclient.env` and substitute your deployment values.

```dotenv
CLIENT_DOMAIN_NAME=vpn.example.net
SERVER_DOMAIN_NAME=receiver.example.net
UDP_REPORT_KEY_FILE=/run/udpipupdate/report.key
```

Keep the same private report key on both hosts. Change the bind-mount source to the absolute path of your key file. The client and receiver use UDP port `7010` by default. Update an existing `UDP_SERVER_PORT` override to match the deployed receiver.

```sh
docker pull qinbatista/aws-ddns-client:latest
docker run -d --name aws-ddns-client --restart unless-stopped --env-file ./udpclient.env --mount "type=bind,source=/absolute/path/report.key,target=/run/udpipupdate/report.key,readonly" qinbatista/aws-ddns-client:latest
docker logs aws-ddns-client
```

For a one-shot check, run the same image with the same environment and mount, and append `python3 /UDPClient.py --once` after the image name. A successful exit confirms the datagram was sent. Confirm the received report and DNS result at the receiver. Existing `CLIENT_DOMAIN_NAME_OVERRIDE` and `SERVER_DOMAIN_NAME_OVERRIDE` values take precedence over their base runtime variables.

### Select the WAN address source

The client can read a router endpoint or use the built-in public IP services. Set `WAN_IP_SOURCE_URL=nat-pmp://192.168.1.1` to ask a NAT-PMP-capable gateway, using its actual LAN address. Set `WAN_IP_SOURCE_REQUIRED=1` to skip reporting when the configured source cannot supply a public IPv4.

For a native client, install the dependencies in `Client/requirements.txt`. On macOS, `WAN_IP_SOURCE_URL=dns-sd://gateway` selects the router's reported WAN IPv4. Use `python3 Client/UDPClient.py --once` on macOS and Linux, or `py -3 Client/UDPClient.py --once` on Windows.

### Docker Desktop with a VPN on macOS

Run the bridge on the Mac host if Docker Desktop receives synthetic DNS answers or cannot reach the physical gateway. Use the actual interface, gateway, and receiver address.

```sh
python3 Client/MacUDPBridge.py --interface en0 --gateway 192.168.1.1 --receiver receiver.example.net
```

The bridge reads the router's WAN IPv4 over NAT-PMP and forwards the container's datagrams over the physical interface. It listens on loopback UDP `7010` and forwards reports to the receiver on UDP `7010`. It uses the router's DNS to resolve the receiver. Keep the bridge running with the container. Use these entries in `udpclient.env` alongside the DNS record and key settings.

```dotenv
SERVER_DOMAIN_NAME_OVERRIDE=host.docker.internal
WAN_IP_SOURCE_URL=http://host.docker.internal:15351/wan-ip
WAN_IP_SOURCE_REQUIRED=1
NO_PROXY=host.docker.internal
```

Use a user LaunchAgent for the bridge and enable Docker Desktop's sign-in startup if these services should resume after sign-in.

## Start a receiver

Generate a 32-byte report key and provision it privately on both hosts. Set `UDP_REPORT_DOMAIN` to the single record the receiver may update. The receiver's private environment also contains `IPV4_DOMAIN_UPDATE_LAMBDA`, `SERVER_DOMAIN_NAME`, and `UDP_REPORT_KEY_FILE`. Set `UDP_REPORT_KEY_FILE=/run/udpipupdate/report.key` and bind mount the same key read-only.

```sh
docker run -d --name aws-ddns-server --restart unless-stopped --publish 7010:7010/udp --env-file ./udpserver.env --mount "type=bind,source=/absolute/path/report.key,target=/run/udpipupdate/report.key,readonly" qinbatista/aws-ddns-server:latest
```

Allow UDP `7010` to reach the receiver. The receiver verifies the report and submits a DNS update when the observed address differs.

To receive reports for more than one DNS record, give each client a distinct report key. Set `UDP_REPORT_CLIENT_KEYS_FILE` to a privately mounted JSON file such as `{"host.example.net":"/run/aws-ddns/host.key"}`, and mount each referenced 32-byte key read-only. An existing `UDP_REPORT_DOMAIN` and `UDP_REPORT_KEY_FILE` pair can remain configured alongside the additional hostnames.

Keep the report key and AWS Lambda endpoint in the server's private runtime configuration. To keep a file log, mount its parent directory and set `UDP_SERVER_LOG_FILE` to the path inside that directory.

## Start a direct reporter

Set `AWS_LAMBDA` in a private environment file to the HTTPS Lambda endpoint for this host's record. The default is an IPv4 request at startup and at the start of each hour. A host with an existing curl configuration can mount it read-only and set `AWS_DDNS_CURL_CONFIG` to its container path in place of `AWS_LAMBDA`. Set `AWS_DDNS_HTTP_METHOD=POST` for an endpoint that expects POST.

```sh
docker run -d --name aws-ddns-report --restart unless-stopped --env-file ./aws-ddns-report.env qinbatista/aws-ddns-report:latest
docker logs aws-ddns-report
```

Set `AWS_DDNS_INTERVAL_SECONDS` to change the interval and `AWS_DDNS_ALIGN_INTERVAL=0` to wait a full interval between requests. Use `--once` as the image command for one request. To keep a rotating file log, mount its parent directory and set `AWS_DDNS_LOG_FILE` to the path inside that directory.

### Shared forwarding range

Use this port plan when the VPN and the IP update receiver share a single TCP/UDP `7000–7010` forwarding rule.

| Port | Protocol | Purpose |
| --- | --- | --- |
| `7000–7003` | TCP and UDP | Existing VPN allocation. |
| `7004–7009` | TCP and UDP | Reserved for future services. |
| `7010` | UDP | Authenticated public IPv4 reports to the DNS update receiver. |
| `7010` | TCP | Reserved for a future service. |

## Image releases

The GitHub workflow publishes all three images tagged with the same source commit for Linux AMD64 and ARM64. It pulls both client variants anonymously and checks that each sends a valid signed datagram before promoting the release to `latest`.
