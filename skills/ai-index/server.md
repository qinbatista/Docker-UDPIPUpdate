# Address update receiver

`Server/UDPServer.py` owns the UDP listener, report authentication, allowed DNS record and update outcome. The public listener requires a runtime key and validates the signature, report age and order before checking DNS. The loopback listener supports unsigned reports. The receiver starts in the foreground so a bind failure exits the container.

The image contains the receiver code and dependencies. The deployment owns the report key and DNS updater configuration. Publish UDP `7010` from the bridge network to the intended host interface and verify DNS resolution from inside the running container. The [deployment guide](../../README.md#shared-forwarding-range) describes the shared forwarding range.
