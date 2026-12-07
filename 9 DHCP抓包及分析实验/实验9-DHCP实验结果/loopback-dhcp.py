"""Exchange and validate DHCP-format payloads over isolated IPv4 UDP loopback."""
import ipaddress
import socket
import struct
import time

BOOT = struct.Struct("!4BI2H4s4s4s4s16s64s128s")
COOKIE = bytes.fromhex("63825363")
MAC = bytes.fromhex("024c41423039")
CLIENT = ("127.0.0.1", 68)
SERVER = ("127.0.0.2", 67)
LEASE = "192.0.2.20"
SERVER_ID = "192.0.2.1"
XID, RENEW_XID, RELEASE_XID = 0x9A110001, 0x9A110002, 0x9A110003
ZERO = "0.0.0.0"

def ip(address):
    return ipaddress.IPv4Address(address).packed

def message(kind, xid, ciaddr=ZERO, yiaddr=ZERO, options=()):
    op = 2 if kind in (2, 5) else 1
    header = BOOT.pack(op, 1, 6, 0, xid, 0, 0, ip(ciaddr), ip(yiaddr),
                       ip(ZERO), ip(ZERO), MAC, b"", b"")
    options = ((53, bytes([kind])), *options)
    return header + COOKIE + b"".join(bytes([tag, len(value)]) + value
                                     for tag, value in options) + b"\xff"

def transfer(label, sender, receiver, payload, kind, xid):
    dst = receiver.getsockname()
    assert sender.sendto(payload, dst) == len(payload)
    received, src = receiver.recvfrom(4096)
    assert src == sender.getsockname() and received == payload
    boot = BOOT.unpack_from(received)
    assert boot[4] == xid and received[236:243] == COOKIE + bytes([53, 1, kind])
    assert boot[11][:6] == MAC
    options = {}
    offset = 240
    while received[offset] != 255:
        tag, length = received[offset:offset + 2]
        offset += 2
        options[tag] = received[offset:offset + length]
        offset += length
    print(f"{time.monotonic() - start:.6f}\t{label}\t{src[0]}:{src[1]}\t{dst[0]}:{dst[1]}\t"
          f"0x{boot[4]:08x}\t{received[242]}\t{ipaddress.IPv4Address(boot[7])}\t"
          f"{ipaddress.IPv4Address(boot[8])}\t{len(received)}\t{received.hex()}")
    return boot, options

server_opt = (54, ip(SERVER_ID))
requested = (50, ip(LEASE))
lease_opts = (server_opt, (51, struct.pack("!I", 3600)),
              (1, ip("255.255.255.0")), (3, ip(SERVER_ID)))

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client, \
     socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
    for endpoint, addr in ((client, CLIENT), (server, SERVER)):
        endpoint.bind(addr)
        endpoint.settimeout(1)
    start = time.monotonic()
    print("t_s\t阶段\tUDP源\tUDP目的\txid\toption53\tciaddr\tyiaddr\t载荷长度\t接收载荷hex")
    transfer("Discover", client, server, message(1, XID), 1, XID)
    transfer("Offer", server, client, message(2, XID, yiaddr=LEASE, options=lease_opts), 2, XID)
    request, options = transfer("Request", client, server,
                                message(3, XID, options=(requested, server_opt)), 3, XID)
    assert options[50] == ip(LEASE) and options[54] == ip(SERVER_ID)
    lease_seconds = struct.unpack("!I", dict(lease_opts)[51])[0]
    leases = {request[11]: (options[50], time.monotonic() + lease_seconds)}
    transfer("ACK", server, client, message(5, XID, yiaddr=LEASE, options=lease_opts), 5, XID)
    renew, _ = transfer("Renew-Request", client, server,
                        message(3, RENEW_XID, ciaddr=LEASE), 3, RENEW_XID)
    address, old_expiry = leases[renew[11]]
    assert renew[7] == address and time.monotonic() < old_expiry
    leases[renew[11]] = (address, time.monotonic() + lease_seconds)
    assert leases[renew[11]][1] > old_expiry
    transfer("Renew-ACK", server, client, message(5, RENEW_XID, yiaddr=LEASE,
                                                options=lease_opts), 5, RENEW_XID)
    release, options = transfer("Release", client, server,
                                message(7, RELEASE_XID, ciaddr=LEASE, options=(server_opt,)),
                                7, RELEASE_XID)
    assert options[54] == ip(SERVER_ID) and leases[release[11]][0] == release[7]
    del leases[release[11]]
    assert not leases
    print("# Server lease stored, renewed and removed successfully.")
    client.settimeout(0.1)
    try:
        client.recvfrom(4096)
        raise AssertionError("Unexpected release reply")
    except TimeoutError:
        print("# No release reply observed during the 100 ms receive window.")
