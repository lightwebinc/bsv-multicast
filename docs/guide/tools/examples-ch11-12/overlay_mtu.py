#!/usr/bin/env python3
"""Overlay arithmetic for chapter 12: what is left of a path inside a
cloud or cluster overlay, alone and with a tunnel inside it.

Usage: overlay_mtu.py [underlay_mtu]      (default 1500)

It continues mtu.py beside it. Inner packet = IPv6 (40) +
UDP (8) + frame header (92), or fragment header (104), + payload.
"""
import sys

IP6, IP4, UDP, ETH, FRAME, FRAG = 40, 20, 8, 14, 92, 104
VXLAN, GENEVE = 8, 8          # Geneve with no options
WG = UDP + 16 + 16            # WireGuard: UDP, header, tag
GRE = 4

def row(name, mtu):
    note = "  below the IPv6 minimum of 1280" if mtu < 1280 else ""
    return (f"{name:<44}{mtu:>6}{mtu - IP6 - UDP - FRAME:>15}"
            f"{mtu - IP6 - UDP - FRAG:>15}{note}")

def main():
    under = int(sys.argv[1]) if len(sys.argv) > 1 else 1500
    print(f"underlay MTU {under}")
    print(f"{'what the workload sees':<44}{'MTU':>6}{'frame payload':>15}{'fragment data':>15}")
    print(row("the instance's own interface", under))
    vx4 = under - IP4 - UDP - VXLAN - ETH
    vx6 = under - IP6 - UDP - VXLAN - ETH
    gn6 = under - IP6 - UDP - GENEVE - ETH
    print(row("pod on a VXLAN overlay, IPv4 underlay", vx4))
    print(row("pod on a VXLAN overlay, IPv6 underlay", vx6))
    print(row("pod on a Geneve overlay, IPv6, no options", gn6))
    print(row("GRE over IPv6 from the instance", under - IP6 - GRE))
    print(row("WireGuard over IPv6 from the instance", under - IP6 - WG))
    print(row("WireGuard over IPv6 from a VXLAN/IPv6 pod", vx6 - IP6 - WG))
    print(row("GRE over IPv6 from a VXLAN/IPv6 pod", vx6 - IP6 - GRE))

if __name__ == "__main__":
    main()
