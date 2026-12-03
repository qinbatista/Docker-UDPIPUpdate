#!/usr/bin/env python3
"""Serve Docker Desktop's UDP IP reporter over the Mac's physical network."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import ipaddress
import socket
import subprocess
import sys
import threading


UDP_REPORT_PORT = 7010


class MacBridge:
    def __init__(self, interface, gateway, receiver):
        self.interface = socket.if_nametoindex(interface)
        self.gateway = str(ipaddress.IPv4Address(gateway))
        self.receiver = receiver

    def physical_udp(self):
        channel = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            channel.setsockopt(socket.IPPROTO_IP, 25, self.interface)
            channel.settimeout(3)
        except OSError:
            channel.close()
            raise
        return channel

    def read_wan_address(self):
        with self.physical_udp() as query:
            query.connect((self.gateway, 5351))
            query.send(b'\x00\x00')
            reply = query.recv(13)
        if len(reply) != 12 or reply[:4] != b'\x00\x80\x00\x00':
            raise ValueError('Invalid NAT-PMP address reply')
        address = ipaddress.IPv4Address(reply[8:12])
        if not address.is_global:
            raise ValueError('The router returned a non-public WAN address')
        return str(address)

    def forward_report(self, packet):
        reply = subprocess.check_output(
            ['/usr/bin/dig', '+time=2', '+tries=1', '+short', '@' + self.gateway, self.receiver, 'A'],
            text=True, timeout=4,
        )
        for value in reply.splitlines():
            try:
                address = ipaddress.IPv4Address(value)
            except ValueError:
                continue
            if address.is_global:
                with self.physical_udp() as channel:
                    channel.sendto(packet, (str(address), UDP_REPORT_PORT))
                return
        raise ValueError('The router DNS did not return a public receiver address')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--interface', required=True)
    parser.add_argument('--gateway', required=True)
    parser.add_argument('--receiver', default='la.qyp.life')
    arguments = parser.parse_args()
    if sys.platform != 'darwin':
        parser.error('Run this bridge on the Docker Desktop Mac host')
    bridge = MacBridge(arguments.interface, arguments.gateway, arguments.receiver)

    class WanHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != '/wan-ip':
                self.send_error(404)
                return
            try:
                address = bridge.read_wan_address().encode('ascii')
            except (OSError, ValueError) as error:
                print(f'WAN lookup failed: {error}', file=sys.stderr, flush=True)
                self.send_error(503)
                return
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain')
            self.send_header('Content-Length', str(len(address)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(address)

        def log_message(self, format, *args):
            pass

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as reports:
        reports.bind(('127.0.0.1', UDP_REPORT_PORT))
        with HTTPServer(('127.0.0.1', 15351), WanHandler) as wan:
            threading.Thread(target=wan.serve_forever, daemon=True).start()
            print('UDP bridge ready on loopback', flush=True)
            try:
                while True:
                    packet, _ = reports.recvfrom(513)
                    if len(packet) > 512 or not packet:
                        continue
                    try:
                        bridge.forward_report(packet)
                    except (OSError, ValueError, subprocess.SubprocessError) as error:
                        print(f'UDP forward failed: {error}', file=sys.stderr, flush=True)
            finally:
                wan.shutdown()


if __name__ == '__main__':
    main()
