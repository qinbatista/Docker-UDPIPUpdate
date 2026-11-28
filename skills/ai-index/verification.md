# Verification

`Client/test_udp_client_ip_filter.py` covers IP selection, report prerequisites, and log fields. `Server/test_domain_update_decision.py` covers receiver decisions. Exercise signed reporting with an actual UDP socket and verify that an invalid signature, stale packet, replay, or unapproved record cannot trigger the updater. For a live deployment, read the receiver response log and authoritative DNS record.
