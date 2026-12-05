#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import hmac
import ipaddress
import json
import os
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import requests


DEFAULT_UPDATE_INTERVAL_SECONDS = 3600


class UDPClient:
    def __init__(self, client_domain_name, server_domain_names, log_file=None):
        self._my_domain = client_domain_name
        self._target_servers = [value.strip() for value in server_domain_names.split(",") if value.strip()] if server_domain_names else []
        if not self._my_domain:
            raise ValueError("Set CLIENT_DOMAIN_NAME or CLIENT_DOMAIN_NAME_OVERRIDE to the DNS record to update.")
        if not self._target_servers:
            raise ValueError("Set SERVER_DOMAIN_NAME or SERVER_DOMAIN_NAME_OVERRIDE to the UDP receiver.")
        if log_file is None:
            script_dir = os.path.dirname(os.path.abspath(__file__))
            log_file = os.path.join(script_dir, "udp_client.log")
        self._log_file = log_file
        self._can_connect = 0
        self._connected_server = "-"
        self._connected_server_ip = "-"
        self._wan_ip_source_url = (os.environ.get("WAN_IP_SOURCE_URL", "") or "").strip()
        self._wan_ip_source_token = (os.environ.get("WAN_IP_SOURCE_TOKEN", "") or "").strip()
        self._wan_ip_source_token_header = (os.environ.get("WAN_IP_SOURCE_TOKEN_HEADER", "Authorization") or "Authorization").strip()
        self._wan_ip_source_json_key = (os.environ.get("WAN_IP_SOURCE_JSON_KEY", "") or "").strip()
        self._wan_ip_source_required = (os.environ.get("WAN_IP_SOURCE_REQUIRED", "0") or "0").strip().lower() in {"1", "true", "yes"}
        key_path = os.environ.get("UDP_REPORT_KEY_FILE")
        key_required = os.environ.get("UDP_REPORT_KEY_REQUIRED", "0").strip().lower() in {"1", "true", "yes"}
        if key_required and not key_path:
            raise ValueError("Mount the receiver's 32-byte report key and set UDP_REPORT_KEY_FILE to its path in the container.")
        self._report_key = Path(key_path).read_bytes() if key_path else None
        if self._report_key is not None and len(self._report_key) != 32:
            raise ValueError("UDP_REPORT_KEY_FILE must contain a 32-byte key.")
        self._ipv4_services = self._load_public_ip_services()
        self._public_ip_service_index = 0
        self._max_log_size_bytes = 10 * 1024 * 1024
        self._log_cooldown = {}
        self._last_ip_source = "-"
        self._connect_fail_count = 0
        self._connect_fail_threshold = max(1, int(os.environ.get("CONNECTIVITY_FAIL_THRESHOLD", "3")))
        self._disconnect_start_time = None
        self._disconnect_window_seconds = max(1, int(os.environ.get("DISCONNECT_WINDOW_SECONDS", "300")))
        self._ping_interval_seconds = max(5, int(os.environ.get("PING_INTERVAL_SECONDS", str(DEFAULT_UPDATE_INTERVAL_SECONDS))))
        update_interval_minutes = os.environ.get("UPDATE_INTERVAL_MINUTES")
        if update_interval_minutes is not None:
            try:
                update_interval_seconds = int(float(update_interval_minutes) * 60)
            except Exception:
                update_interval_seconds = DEFAULT_UPDATE_INTERVAL_SECONDS
        else:
            update_interval_seconds = int(os.environ.get("UPDATE_INTERVAL_SECONDS", str(DEFAULT_UPDATE_INTERVAL_SECONDS)))
        self._update_interval_seconds = max(60, update_interval_seconds)
        self._align_update_interval = os.environ.get("UPDATE_ALIGN_INTERVAL", "1") == "1"
        self._udp_port = int(os.environ.get("UDP_SERVER_PORT", "7010"))

    def __log(self, message):
        if self._log_file == "-":
            print(message, flush=True)
            return
        with open(self._log_file, "a+") as file_handle:
            file_handle.write(message + "\n")
        if os.path.getsize(self._log_file) > self._max_log_size_bytes:
            os.remove(self._log_file)

    def _log_with_cooldown(self, key, message, cooldown_seconds):
        now = time.time()
        last_time = self._log_cooldown.get(key, 0)
        if now - last_time >= cooldown_seconds:
            self.__log(message)
            self._log_cooldown[key] = now

    def _normalize_ipv4(self, ip_text):
        try:
            return str(ipaddress.IPv4Address(ip_text.strip()))
        except Exception:
            return None

    def _normalize_global_ipv4(self, ip_text):
        normalized_ip = self._normalize_ipv4(ip_text) if ip_text else None
        if normalized_ip and ipaddress.IPv4Address(normalized_ip).is_global:
            return normalized_ip
        return None

    def _load_public_ip_services(self):
        service_text = (os.environ.get("PUBLIC_IP_CHECK_URLS", "") or "").strip()
        if service_text:
            service_list = [value.strip() for value in service_text.split(",") if value.strip()]
            if service_list:
                return service_list
        return ["https://ifconfig.me/ip", "https://icanhazip.com", "https://api.ip.sb/ip"]

    def _public_ip_services_round_robin(self):
        if not self._ipv4_services:
            return []
        start_index = self._public_ip_service_index % len(self._ipv4_services)
        ordered_services = self._ipv4_services[start_index:] + self._ipv4_services[:start_index]
        self._public_ip_service_index = (self._public_ip_service_index + 1) % len(self._ipv4_services)
        return ordered_services

    def _get_public_client_ip(self):
        for url in self._public_ip_services_round_robin():
            try:
                response = requests.get(url, timeout=5)
                response.raise_for_status()
                public_ip = self._normalize_global_ipv4(response.text)
                if public_ip:
                    return public_ip, url
            except Exception:
                pass
        return "0.0.0.0", "public:none"

    def _router_api_headers(self):
        if not self._wan_ip_source_token:
            return {}
        if self._wan_ip_source_token_header.lower() == "authorization":
            return {"Authorization": f"Bearer {self._wan_ip_source_token}"}
        return {self._wan_ip_source_token_header: self._wan_ip_source_token}

    def _extract_router_ip_from_response(self, response):
        direct_ip = self._normalize_global_ipv4(response.text)
        if direct_ip:
            return direct_ip
        try:
            payload = response.json()
        except Exception:
            try:
                payload = json.loads(response.text)
            except Exception:
                payload = None
        if not isinstance(payload, dict):
            return "0.0.0.0"
        candidate_keys = [self._wan_ip_source_json_key] if self._wan_ip_source_json_key else ["wan_ip", "ip", "public_ip", "address"]
        for key in candidate_keys:
            if key and key in payload:
                candidate_ip = self._normalize_global_ipv4(str(payload.get(key, "")).strip())
                if candidate_ip:
                    return candidate_ip
        return "0.0.0.0"

    def _get_router_wan_ip(self):
        if self._wan_ip_source_url == "dns-sd://gateway":
            return self._get_macos_gateway_ipv4(), self._wan_ip_source_url
        if not self._wan_ip_source_url:
            return "0.0.0.0", "router:none"
        try:
            if self._wan_ip_source_url.startswith("nat-pmp://"):
                gateway = self._wan_ip_source_url[len("nat-pmp://"):]
                return self._get_nat_pmp_ipv4(gateway), self._wan_ip_source_url
            response = requests.get(self._wan_ip_source_url, headers=self._router_api_headers(), timeout=5)
            response.raise_for_status()
            router_ip = self._extract_router_ip_from_response(response)
            if router_ip != "0.0.0.0":
                return router_ip, self._wan_ip_source_url
            return "0.0.0.0", self._wan_ip_source_url
        except Exception as error:
            self._log_with_cooldown("router-wan-ip-failed", f"[router-wan-ip] lookup failed: {error}", 300)
            return "0.0.0.0", self._wan_ip_source_url

    def _get_nat_pmp_ipv4(self, gateway):
        address = str(ipaddress.IPv4Address(gateway))
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as query:
            query.settimeout(3)
            query.connect((address, 5351))
            # Version zero, operation zero requests the external address.
            query.send(b"\x00\x00")
            reply = query.recv(13)
        if len(reply) != 12 or reply[:4] != b"\x00\x80\x00\x00":
            return "0.0.0.0"
        return self._normalize_global_ipv4(socket.inet_ntoa(reply[8:12])) or "0.0.0.0"

    def _get_macos_gateway_ipv4(self):
        if sys.platform != "darwin":
            return "0.0.0.0"
        master, slave = os.openpty()
        try:
            with subprocess.Popen(["dns-sd", "-X"], stdout=slave, stderr=subprocess.DEVNULL) as query:
                try:
                    query.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    query.terminate()
            os.set_blocking(master, False)
            output = os.read(master, 4096).decode("utf-8", errors="replace")
        except (BlockingIOError, FileNotFoundError):
            return "0.0.0.0"
        finally:
            os.close(master)
            os.close(slave)
        for line in output.splitlines():
            fields = line.split()
            if len(fields) == 7 and fields[3:] == ["0", "0", "0", "0"]:
                address = self._normalize_global_ipv4(fields[2])
                if address:
                    return address
        return "0.0.0.0"

    def ping_server(self):
        while True:
            reachable = 0
            connected_server = "-"
            connected_server_ip = "-"
            for server in self._target_servers:
                try:
                    server_ip = socket.gethostbyname(server)
                    count_flag = "-n" if sys.platform == "win32" else "-c"
                    result = subprocess.run(
                        ["ping", count_flag, "1", server_ip],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        timeout=min(10, self._ping_interval_seconds),
                        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
                    )
                    if result.returncode == 0:
                        reachable = 1
                        connected_server = server
                        connected_server_ip = server_ip
                        break
                except Exception as error:
                    self._log_with_cooldown(f"ping-error-{server}", f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}][ping] Error pinging {server}: {error}", 600)
            stable_reachable = self._next_connectivity_state(reachable)
            if reachable == 1:
                stable_server = connected_server
                stable_server_ip = connected_server_ip
            elif stable_reachable == 1:
                stable_server = self._connected_server
                stable_server_ip = self._connected_server_ip
            else:
                stable_server = "-"
                stable_server_ip = "-"
            self._can_connect = stable_reachable
            self._connected_server = stable_server
            self._connected_server_ip = stable_server_ip
            time.sleep(self._ping_interval_seconds)

    def _next_connectivity_state(self, reachable):
        if reachable == 1:
            self._connect_fail_count = 0
            self._disconnect_start_time = None
            return 1
        self._connect_fail_count += 1
        if self._can_connect == 1 and self._connect_fail_count < self._connect_fail_threshold:
            self._disconnect_start_time = None
            return 1
        if self._disconnect_start_time is None:
            self._disconnect_start_time = time.time()
        return 0

    def _format_connectivity_text(self):
        if self._can_connect == 1:
            return f"connected({self._connected_server}@{self._connected_server_ip})"
        if self._disconnect_start_time is None:
            return f"disconnected(0/{self._disconnect_window_seconds})"
        elapsed_seconds = int(max(0, time.time() - self._disconnect_start_time))
        elapsed_seconds = min(elapsed_seconds, self._disconnect_window_seconds)
        return f"disconnected({elapsed_seconds}/{self._disconnect_window_seconds})"

    def _resolve_domain_ipv4(self, domain_name):
        if not domain_name:
            return "", "not_set"
        try:
            infos = socket.getaddrinfo(domain_name, None, socket.AF_INET)
            for info in infos:
                resolved_ip = info[4][0]
                if resolved_ip:
                    return resolved_ip, "ok"
        except Exception:
            return "", "fail"
        return "", "fail"

    def _get_dns_client_ip(self):
        dns_ip, dns_status = self._resolve_domain_ipv4(self._my_domain)
        normalized_dns_ip = self._normalize_global_ipv4(dns_ip) if dns_status == "ok" else None
        if normalized_dns_ip:
            return normalized_dns_ip, "ok"
        if dns_status == "ok":
            return "0.0.0.0", "non_global_dns_ip"
        return "0.0.0.0", dns_status

    def _select_update_ip(self):
        if self._wan_ip_source_url:
            router_ip, router_source = self._get_router_wan_ip()
            if router_ip != "0.0.0.0":
                self._last_ip_source = f"router:{router_source}"
                return router_ip
        if self._wan_ip_source_required:
            self._last_ip_source = f"router_failed:{self._wan_ip_source_url or '-'}"
            return "0.0.0.0"

        public_ip, public_source = self._get_public_client_ip()
        self._last_ip_source = public_source
        return public_ip

    def _format_update_log(self, client_ip, connectivity_text, source_text):
        normalized_client_ip = self._normalize_ipv4(client_ip) or client_ip
        dns_ip, dns_status = self._get_dns_client_ip()
        merged_domain = f"{self._my_domain}@{dns_ip if dns_status == 'ok' else '-'}"
        return f"[client={normalized_client_ip if normalized_client_ip else '-'}(source={source_text if source_text else '-'})] [domain={merged_domain}] [connectivity={connectivity_text}]||"

    def report_once(self, udp_client):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ip_value = self._select_update_ip()
        sent = False
        if ip_value != "0.0.0.0":
            domain = self._my_domain.lower().rstrip(".")
            message = f"{domain},v4,{ip_value},{self._can_connect}".encode("utf-8")
            if self._report_key is not None:
                message += f",{int(time.time())}".encode("ascii")
                signature = hmac.new(self._report_key, message, "sha256").hexdigest()
                message += f",{signature}".encode("ascii")
            for server in self._target_servers:
                try:
                    addr = socket.gethostbyname(server)
                    udp_client.sendto(message, (addr, self._udp_port))
                    sent = True
                except OSError as error:
                    self._log_with_cooldown(f"update-error-{server}", f"[{timestamp}][update] send_failed={server}:{self._udp_port} error={error}", 600)
        connectivity_text = self._format_connectivity_text()
        self.__log(f"[{timestamp}] {self._format_update_log(ip_value, connectivity_text, self._last_ip_source)}")
        return sent

    def update_server(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_client:
            udp_client.settimeout(5)
            while True:
                try:
                    self.report_once(udp_client)
                except (OSError, ValueError) as error:
                    self.__log(f"[{datetime.now():%Y-%m-%d %H:%M:%S}][update] cycle_error={error}")
                interval = self._update_interval_seconds
                time.sleep(interval - time.time() % interval if self._align_update_interval else interval)


if __name__ == "__main__":
    client_domain_name = (os.environ.get("CLIENT_DOMAIN_NAME_OVERRIDE") or os.environ.get("CLIENT_DOMAIN_NAME", "")).strip()
    server_domain_names = (os.environ.get("SERVER_DOMAIN_NAME_OVERRIDE") or os.environ.get("SERVER_DOMAIN_NAME", "")).strip()
    try:
        ddns_client = UDPClient(client_domain_name, server_domain_names, log_file=os.environ.get("UDP_CLIENT_LOG_FILE"))
    except (OSError, ValueError) as error:
        sys.exit(f"UDP client configuration error: {error}")
    if sys.argv[1:] == ["--once"]:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_client:
            sys.exit(0 if ddns_client.report_once(udp_client) else 1)
    threading.Thread(target=ddns_client.ping_server, daemon=True).start()
    ddns_client.update_server()
