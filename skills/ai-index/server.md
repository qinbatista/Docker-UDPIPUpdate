# Address update receiver

`Server/UDPServer.py` receives the reported IPv4 and uses the DNS updater when the resolved record differs. The receiver owns the UDP listener, DNS checks and update outcome. Receiver provisioning and provider access are separate operational dependencies of the client. Preserve the existing report format and the receiver's runtime credential boundary.
