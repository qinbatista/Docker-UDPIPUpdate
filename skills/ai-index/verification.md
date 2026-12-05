# Verification

`Client/test_udp_client_ip_filter.py` covers IP selection, report prerequisites, and log fields. `Server/test_domain_update_decision.py` covers receiver decisions. The release workflow anonymously pulls both client architectures and checks that each sends a valid signed datagram. For a live server, verify an authenticated report and the authoritative DNS record. For a live direct reporter, verify the Lambda response and authoritative DNS record for its host.
