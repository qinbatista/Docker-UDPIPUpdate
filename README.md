# UDP IP Update System

## Start the public client image

The client reports a freshly observed public IPv4 to your UDP receiver. It supports Linux AMD64 and ARM64. Set the DNS record you own, the receiver address, and the path of the receiver's shared 32-byte report key.

Save the following as `udpclient.env` and substitute your deployment values.

```dotenv
CLIENT_DOMAIN_NAME=vpn.example.net
SERVER_DOMAIN_NAME=receiver.example.net
UDP_REPORT_KEY_FILE=/run/udpipupdate/report.key
```

Keep the same private report key on both hosts. Change the bind-mount source to the absolute path of your key file. The receiver uses UDP port `7171` by default. Set `UDP_SERVER_PORT` in the client environment for a receiver on a different port.

```sh
docker pull qinbatista/udpclient:latest
docker run -d --name udpclient --restart unless-stopped --env-file ./udpclient.env --mount "type=bind,source=/absolute/path/report.key,target=/run/udpipupdate/report.key,readonly" qinbatista/udpclient:latest
docker logs udpclient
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

The bridge reads the router's WAN IPv4 over NAT-PMP and forwards the container's datagrams over the physical interface. It uses the router's DNS to resolve the receiver. Keep the bridge running with the container. Use these entries in `udpclient.env` alongside the DNS record and key settings.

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
docker run -d --name udpserver --restart unless-stopped --publish 7171:7171/udp --env-file ./udpserver.env --mount "type=bind,source=/absolute/path/report.key,target=/run/udpipupdate/report.key,readonly" qinbatista/udpserver:latest
```

Allow UDP `7171` to reach the receiver. The receiver verifies the report and submits a DNS update when the observed address differs.

## Image releases

The GitHub workflow publishes a client image tagged with the source commit, pulls both architecture variants anonymously, and checks that each sends a valid signed datagram before promoting the digest to `latest`. Receiver source changes also trigger the receiver image build.
