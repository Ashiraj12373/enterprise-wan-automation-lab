"""Topology validation for a small multi-site enterprise WAN lab."""
from __future__ import annotations

import ipaddress
from collections import defaultdict
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    detail: str


def _ip_interface(value: str):
    return ipaddress.ip_interface(value)


def validate_topology(topology: dict[str, Any]) -> list[Check]:
    checks: list[Check] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append(Check(name=name, passed=bool(ok), detail=detail))

    devices = topology.get("devices", [])
    device_names = [d.get("name") for d in devices]
    add("inventory_present", bool(devices), f"{len(devices)} devices defined")
    add("hostnames_unique", len(device_names) == len(set(device_names)), "Device hostnames must be unique")
    device_by_name = {d.get("name"): d for d in devices if d.get("name")}

    # Validate physical L3 interface addressing and collect routed networks.
    all_addresses: dict[str, str] = {}
    all_l3_networks: dict[str, str] = {}
    link_members: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for device in devices:
        name = device.get("name", "<unnamed>")
        interfaces = device.get("interfaces", [])
        interface_names = [i.get("name") for i in interfaces]
        add(f"{name}_interface_names_unique", len(interface_names) == len(set(interface_names)), "Physical interface names are unique")
        for interface in interfaces:
            iface_name = interface.get("name", "<unnamed>")
            try:
                parsed = _ip_interface(interface["address"])
                address_key = str(parsed.ip)
                add(f"{name}_{iface_name}_address_valid", True, f"{parsed} is valid")
                if address_key in all_addresses:
                    add(f"{name}_{iface_name}_address_unique", False, f"Address already used by {all_addresses[address_key]}")
                else:
                    all_addresses[address_key] = f"{name}:{iface_name}"
                    add(f"{name}_{iface_name}_address_unique", True, f"{parsed.ip} is unique")
                network_key = str(parsed.network)
                if interface.get("link_id"):
                    link_members[interface["link_id"]].append((name, iface_name, str(parsed)))
                owner = f"link:{interface.get('link_id')}" if interface.get("link_id") else f"interface:{name}:{iface_name}"
                all_l3_networks[f"{name}:{iface_name}"] = (network_key, owner)
            except (KeyError, ValueError, TypeError) as exc:
                add(f"{name}_{iface_name}_address_valid", False, f"Invalid or missing interface address: {exc}")

        if device.get("ospf"):
            router_id = device.get("router_id")
            try:
                ipaddress.ip_address(router_id)
                add(f"{name}_ospf_router_id", True, f"Router ID {router_id} is valid")
            except (ValueError, TypeError):
                add(f"{name}_ospf_router_id", False, f"Invalid OSPF router ID: {router_id}")
            ospf_interfaces = [i for i in interfaces if i.get("ospf_area") is not None]
            ospf_svis = [s for s in device.get("svis", []) if s.get("ospf_area") is not None]
            add(f"{name}_ospf_interfaces_present", bool(ospf_interfaces or ospf_svis), "At least one routed interface or SVI participates in OSPF")

        bgp = device.get("bgp")
        if bgp:
            asn = bgp.get("asn")
            add(f"{name}_bgp_asn_valid", isinstance(asn, int) and 1 <= asn <= 4294967295, f"Local ASN: {asn}")
            local_networks = []
            for item in interfaces:
                try:
                    local_networks.append(_ip_interface(item["address"]).network)
                except (KeyError, ValueError, TypeError):
                    pass
            for neighbor in bgp.get("neighbors", []):
                try:
                    peer_ip = ipaddress.ip_address(neighbor["ip"])
                    connected = any(peer_ip in network for network in local_networks)
                    add(f"{name}_bgp_neighbor_{neighbor.get('ip')}_connected", connected, f"Neighbor {peer_ip} must be on a directly connected interface subnet")
                    remote_as = neighbor.get("remote_as")
                    add(f"{name}_bgp_neighbor_{neighbor.get('ip')}_asn", isinstance(remote_as, int) and 1 <= remote_as <= 4294967295 and remote_as != asn, f"Remote ASN: {remote_as}")
                except (KeyError, ValueError, TypeError) as exc:
                    add(f"{name}_bgp_neighbor_invalid", False, f"Invalid BGP neighbor: {exc}")
            for prefix in bgp.get("networks", []):
                try:
                    ipaddress.ip_network(prefix, strict=True)
                    add(f"{name}_bgp_prefix_{prefix}", True, f"Advertised prefix {prefix} is canonical")
                except ValueError:
                    add(f"{name}_bgp_prefix_{prefix}", False, f"Invalid BGP network {prefix}")

        # VLAN and trunk policy checks.
        vlans = device.get("vlans", [])
        vlan_ids = [v.get("id") for v in vlans]
        add(f"{name}_vlan_ids_unique", len(vlan_ids) == len(set(vlan_ids)), f"{len(vlans)} VLANs defined")
        valid_vlan_ids = {v for v in vlan_ids if isinstance(v, int) and 1 <= v <= 4094}
        for vlan in vlans:
            vid = vlan.get("id")
            add(f"{name}_vlan_{vid}_range", isinstance(vid, int) and 1 <= vid <= 4094, f"VLAN ID {vid} must be in 1..4094")
        for trunk in device.get("trunks", []):
            allowed = trunk.get("allowed_vlans", [])
            missing = sorted(set(allowed) - valid_vlan_ids)
            add(f"{name}_{trunk.get('interface')}_trunk_vlan_policy", not missing and bool(allowed), f"Allowed VLANs {allowed}; undefined VLANs {missing}")

        svis = device.get("svis", [])
        svi_ids = [s.get("vlan_id") for s in svis]
        add(f"{name}_svi_vlan_unique", len(svi_ids) == len(set(svi_ids)), "One SVI per VLAN on each switch")
        for svi in svis:
            vid = svi.get("vlan_id")
            try:
                parsed = _ip_interface(svi["address"])
                vip = ipaddress.ip_address(svi["virtual_ip"])
                add(f"{name}_vlan{vid}_svi_valid", True, f"SVI {parsed} and HSRP VIP {vip} parse correctly")
                add(f"{name}_vlan{vid}_vip_in_subnet", vip in parsed.network and vip != parsed.ip, f"HSRP VIP {vip} must be in {parsed.network} and differ from SVI address")
                if str(parsed.ip) in all_addresses:
                    add(f"{name}_vlan{vid}_svi_ip_unique", False, f"SVI IP {parsed.ip} is duplicated")
                else:
                    all_addresses[str(parsed.ip)] = f"{name}:Vlan{vid}"
                    add(f"{name}_vlan{vid}_svi_ip_unique", True, f"SVI IP {parsed.ip} is unique")
                owner = f"hsrp:{svi.get('hsrp_group')}" if svi.get("hsrp_group") is not None else f"svi:{name}:{vid}"
                all_l3_networks[f"{name}:Vlan{vid}"] = (str(parsed.network), owner)
            except (KeyError, ValueError, TypeError) as exc:
                add(f"{name}_vlan{vid}_svi_valid", False, f"Invalid SVI/HSRP address: {exc}")
            add(f"{name}_vlan{vid}_hsrp_group_valid", isinstance(svi.get("hsrp_group"), int) and 0 <= svi["hsrp_group"] <= 4095, f"HSRP group: {svi.get('hsrp_group')}")

        for access in device.get("access_ports", []):
            vid = access.get("vlan_id")
            add(f"{name}_{access.get('interface')}_access_vlan", vid in valid_vlan_ids, f"Access VLAN {vid} must exist on the switch")

    # Each point-to-point link must have two unique, correctly addressed endpoints.
    declared_link_ids = set()
    for link in topology.get("links", []):
        link_id = link.get("id")
        declared_link_ids.add(link_id)
        members = link_members.get(link_id, [])
        try:
            link_network = ipaddress.ip_network(link["cidr"], strict=True)
            parsed_members = [_ip_interface(item[2]) for item in members]
            correct = len(members) == 2 and all(x.ip in link_network and x.network == link_network for x in parsed_members)
            endpoint_names = [f"{d}:{i}" for d, i, _ in members]
            correct = correct and len(endpoint_names) == len(set(endpoint_names))
            add(f"link_{link_id}_two_endpoints", correct, f"{len(members)} interfaces; expected two endpoints in {link_network}")
            expected = set(link.get("endpoints", []))
            actual = set(endpoint_names)
            add(f"link_{link_id}_inventory_matches", expected == actual, f"Expected {sorted(expected)}; found {sorted(actual)}")
        except (KeyError, ValueError, TypeError) as exc:
            add(f"link_{link_id}_valid", False, f"Invalid link declaration: {exc}")
    undeclared = sorted(set(link_members) - declared_link_ids)
    add("all_interface_links_declared", not undeclared, f"Undeclared link IDs: {undeclared}")

    # Routed networks must not overlap; same network on two ends of the same link is expected.
    network_entries = [(key, ipaddress.ip_network(value[0]), value[1]) for key, value in all_l3_networks.items()]
    overlap_pairs = []
    for idx, (left_name, left_net, left_owner) in enumerate(network_entries):
        for right_name, right_net, right_owner in network_entries[idx + 1:]:
            # Two interfaces on the same declared point-to-point link, or HSRP
            # peers for the same group, intentionally share their subnet.
            if left_owner != right_owner and left_net.overlaps(right_net):
                overlap_pairs.append((left_name, right_name))
    add("routed_subnets_non_overlapping", not overlap_pairs, f"Overlapping subnet pairs: {overlap_pairs}")

    # HSRP peers for a group must share a subnet/VIP while using unique interface addresses.
    hsrp_groups: dict[int, list[tuple[str, str, str, str]]] = defaultdict(list)
    for device in devices:
        for svi in device.get("svis", []):
            try:
                parsed = _ip_interface(svi["address"])
                hsrp_groups[svi["hsrp_group"]].append((device["name"], str(parsed.network), str(svi["virtual_ip"]), str(parsed.ip)))
            except (KeyError, ValueError, TypeError):
                continue
    for group, peers in hsrp_groups.items():
        networks = {p[1] for p in peers}
        vips = {p[2] for p in peers}
        ips = [p[3] for p in peers]
        add(f"hsrp_group_{group}_peer_consistency", len(peers) >= 2 and len(networks) == 1 and len(vips) == 1 and len(ips) == len(set(ips)), f"{len(peers)} peers; subnets={networks}; VIPs={vips}")

    return checks


def load_topology(path: str) -> dict[str, Any]:
    import json
    from pathlib import Path
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)
