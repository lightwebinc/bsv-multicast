#!/usr/bin/env python3
"""Tunnel arithmetic for chapter 11: what each crossing leaves of a path.

Usage: mtu.py [path_mtu]      (default 1500)

Inner packet = IPv6 (40) + UDP (8) + frame header (92), or fragment
header (104), + payload. See chapter 3 for the two headers.
"""
import sys

IP6, IP4, UDP, FRAME, FRAG = 40, 20, 8, 92, 104

def esp_inner(room):
    # ESP: SPI and sequence 8, IV 8, then the inner packet, padding,
    # pad length 1, next header 1, integrity value 16. The encrypted
    # part ends on a 4-byte boundary.
    body = room - 8 - 8 - 16
    return (body // 4) * 4 - 2

CROSSINGS = [
    ("native link", lambda room: room, 0),
    ("GRE", lambda room: room - 4, 1),
    ("GRE with key", lambda room: room - 8, 1),
    ("AMT", lambda room: room - UDP - 2, 1),
    ("ESP tunnel mode", esp_inner, 1),
    ("WireGuard", lambda room: room - UDP - 16 - 16, 1),
]

def main():
    path = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
    print(f"path MTU {path}")
    print(f"{'crossing':<18}{'outer':<6}{'inner':>6}{'frame payload':>15}{'fragment data':>15}")
    for outer_name, outer in (("IPv6", IP6), ("IPv4", IP4)):
        for name, inner_of, tunneled in CROSSINGS:
            if not tunneled and outer_name == "IPv4":
                continue
            inner = inner_of(path - outer) if tunneled else path
            note = "  below the IPv6 minimum of 1280" if inner < 1280 else ""
            print(f"{name:<18}{outer_name if tunneled else '-':<6}{inner:>6}"
                  f"{inner - IP6 - UDP - FRAME:>15}{inner - IP6 - UDP - FRAG:>15}{note}")

if __name__ == "__main__":
    main()
