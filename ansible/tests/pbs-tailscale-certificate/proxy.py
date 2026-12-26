#!/usr/bin/python3
"""Stands in for PBS's web server, proxmox-backup-proxy: HTTPS on port 8007, as the user backup. It reads the certificate and the key when it
starts, and ends if it can't. On SIGHUP it starts anew, as PBS's does."""
import http.server
import os
import signal
import ssl
import sys

tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.load_cert_chain("/etc/proxmox-backup/proxy.pem", "/etc/proxmox-backup/proxy.key")
print("certificate loaded", flush=True)
signal.signal(signal.SIGHUP, lambda *_: os.execv(sys.executable, [sys.executable, __file__]))
server = http.server.ThreadingHTTPServer(("", 8007), http.server.SimpleHTTPRequestHandler)
server.socket = tls.wrap_socket(server.socket, server_side=True)
server.serve_forever()
