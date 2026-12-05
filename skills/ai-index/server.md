# Address update receiver

`Server/UDPServer.py` owns the UDP listener, report authentication, allowed DNS record and update outcome. The public listener requires a runtime key and validates the signature, report age and order before checking DNS. The loopback listener supports unsigned reports. The receiver starts in the foreground so a bind failure exits the container.

The `aws-ddns-server` image logs to standard output. Set `UDP_SERVER_LOG_FILE` to an absolute path under a mounted directory to keep a file log. The deployment owns the report key and DNS updater configuration. Publish UDP `7010` and verify reports from the intended client. The [deployment guide](../../README.md#shared-forwarding-range) describes the shared forwarding range.
