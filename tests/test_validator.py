import pytest

from wanlab.validator import validate_topology


def failed_names(topology):
    return {check.name for check in validate_topology(topology) if not check.passed}


def test_reference_topology_passes_all_design_checks(topology):
    results = validate_topology(topology)
    assert len(results) >= 100
    assert all(result.passed for result in results)


def test_inventory_contains_seven_devices(topology):
    assert len(topology["devices"]) == 7


def test_duplicate_hostname_is_rejected(topology):
    topology["devices"][1]["name"] = topology["devices"][0]["name"]
    assert "hostnames_unique" in failed_names(topology)


def test_invalid_interface_cidr_is_rejected(topology):
    topology["devices"][0]["interfaces"][0]["address"] = "10.0.0.999/30"
    assert "EDGE-HQ_GigabitEthernet0/0_address_valid" in failed_names(topology)


def test_duplicate_interface_ip_is_rejected(topology):
    topology["devices"][1]["interfaces"][0]["address"] = "10.0.12.1/30"
    assert "BRANCH-01_GigabitEthernet0/0_address_unique" in failed_names(topology)


def test_point_to_point_network_mismatch_is_rejected(topology):
    topology["devices"][1]["interfaces"][0]["address"] = "10.0.99.2/30"
    assert "link_hq-branch-01_two_endpoints" in failed_names(topology)


def test_link_endpoint_inventory_mismatch_is_rejected(topology):
    topology["links"][0]["endpoints"][0] = "EDGE-HQ:GigabitEthernet9/9"
    assert "link_hq-dist-a_inventory_matches" in failed_names(topology)


def test_overlapping_branch_lan_is_rejected(topology):
    branch_2 = next(d for d in topology["devices"] if d["name"] == "BRANCH-02")
    branch_2["interfaces"][1]["address"] = "10.20.1.5/24"
    assert "routed_subnets_non_overlapping" in failed_names(topology)


def test_bgp_peer_outside_connected_subnet_is_rejected(topology):
    edge = next(d for d in topology["devices"] if d["name"] == "EDGE-HQ")
    edge["bgp"]["neighbors"][0]["ip"] = "192.0.2.99"
    assert "EDGE-HQ_bgp_neighbor_192.0.2.99_connected" in failed_names(topology)


def test_invalid_remote_as_is_rejected(topology):
    edge = next(d for d in topology["devices"] if d["name"] == "EDGE-HQ")
    edge["bgp"]["neighbors"][0]["remote_as"] = 0
    assert "EDGE-HQ_bgp_neighbor_198.51.100.1_asn" in failed_names(topology)


def test_invalid_vlan_id_is_rejected(topology):
    switch = next(d for d in topology["devices"] if d["name"] == "ACCESS-BRANCH-01")
    switch["vlans"][0]["id"] = 5000
    assert "ACCESS-BRANCH-01_vlan_5000_range" in failed_names(topology)


def test_duplicate_vlan_id_is_rejected(topology):
    switch = next(d for d in topology["devices"] if d["name"] == "DIST-HQ-A")
    switch["vlans"][1]["id"] = 10
    assert "DIST-HQ-A_vlan_ids_unique" in failed_names(topology)


def test_trunk_cannot_allow_undefined_vlan(topology):
    switch = next(d for d in topology["devices"] if d["name"] == "DIST-HQ-A")
    switch["trunks"][0]["allowed_vlans"].append(99)
    assert "DIST-HQ-A_GigabitEthernet1/0/1_trunk_vlan_policy" in failed_names(topology)


def test_access_port_must_reference_existing_vlan(topology):
    switch = next(d for d in topology["devices"] if d["name"] == "ACCESS-BRANCH-01")
    switch["access_ports"][0]["vlan_id"] = 999
    assert "ACCESS-BRANCH-01_GigabitEthernet1/0/1_access_vlan" in failed_names(topology)


def test_hsrp_virtual_ip_must_be_in_svi_subnet(topology):
    switch = next(d for d in topology["devices"] if d["name"] == "DIST-HQ-A")
    switch["svis"][0]["virtual_ip"] = "10.10.11.1"
    assert "DIST-HQ-A_vlan10_vip_in_subnet" in failed_names(topology)


def test_hsrp_peer_virtual_ips_must_match(topology):
    switch = next(d for d in topology["devices"] if d["name"] == "DIST-HQ-B")
    switch["svis"][0]["virtual_ip"] = "10.10.10.254"
    assert "hsrp_group_10_peer_consistency" in failed_names(topology)


def test_svi_ip_must_be_unique(topology):
    switch = next(d for d in topology["devices"] if d["name"] == "DIST-HQ-B")
    switch["svis"][0]["address"] = "10.10.10.2/24"
    assert "DIST-HQ-B_vlan10_svi_ip_unique" in failed_names(topology)


def test_hsrp_group_id_range_is_enforced(topology):
    switch = next(d for d in topology["devices"] if d["name"] == "DIST-HQ-A")
    switch["svis"][0]["hsrp_group"] = 5000
    assert "DIST-HQ-A_vlan10_hsrp_group_valid" in failed_names(topology)


def test_ospf_requires_valid_router_id(topology):
    branch = next(d for d in topology["devices"] if d["name"] == "BRANCH-01")
    branch["router_id"] = "999.1.1.1"
    assert "BRANCH-01_ospf_router_id" in failed_names(topology)


def test_interface_link_must_be_declared(topology):
    topology["devices"][0]["interfaces"][0]["link_id"] = "missing-link"
    assert "all_interface_links_declared" in failed_names(topology)


def test_bgp_prefix_must_be_canonical(topology):
    edge = next(d for d in topology["devices"] if d["name"] == "EDGE-HQ")
    edge["bgp"]["networks"].append("10.10.10.1/24")
    assert "EDGE-HQ_bgp_prefix_10.10.10.1/24" in failed_names(topology)
