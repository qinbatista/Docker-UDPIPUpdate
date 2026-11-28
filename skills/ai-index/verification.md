# Verification

`Client/test_udp_client_ip_filter.py` covers IP selection, report prerequisites, and log fields. `Server/test_domain_update_decision.py` covers receiver decisions. The release workflow anonymously pulls the client candidate on AMD64 and ARM64 and checks that each sends a valid signed datagram using explicit runtime settings. For a live deployment, read the receiver log and authoritative DNS record.
