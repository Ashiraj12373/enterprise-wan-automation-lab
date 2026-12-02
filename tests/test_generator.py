from wanlab.generator import audit_generated, generate_all, render_device
from wanlab.validator import validate_topology


def test_generates_configuration_for_every_device(tmp_path, topology):
    paths = generate_all(topology, tmp_path)
    assert len(paths) == 7
    assert all(path.exists() and path.stat().st_size > 100 for path in paths)


def test_generated_router_contains_ospf_and_bgp(topology):
    edge = next(d for d in topology["devices"] if d["name"] == "EDGE-HQ")
    text = render_device(edge, topology["ospf_process_id"])
    assert "router ospf 10" in text
    assert "router bgp 65010" in text
    assert "neighbor 198.51.100.1 remote-as 64501" in text


def test_generated_distribution_switch_contains_hsrp_and_routing(topology):
    switch = next(d for d in topology["devices"] if d["name"] == "DIST-HQ-A")
    text = render_device(switch, topology["ospf_process_id"])
    assert "ip routing" in text
    assert "standby 10 ip 10.10.10.1" in text
    assert "standby 10 preempt" in text
    assert "switchport trunk allowed vlan 10,20,30" in text


def test_generated_branch_access_switch_has_access_ports(topology):
    switch = next(d for d in topology["devices"] if d["name"] == "ACCESS-BRANCH-01")
    text = render_device(switch, topology["ospf_process_id"])
    assert "switchport mode access" in text
    assert "switchport access vlan 10" in text


def test_generated_distribution_switch_has_vlan_restricted_trunks(topology):
    switch = next(d for d in topology["devices"] if d["name"] == "DIST-HQ-A")
    text = render_device(switch, topology["ospf_process_id"])
    assert "switchport mode trunk" in text
    assert "switchport trunk allowed vlan 10,20,30" in text


def test_full_generated_configuration_audit_passes(tmp_path, topology):
    assert all(c.passed for c in validate_topology(topology))
    generate_all(topology, tmp_path)
    results = audit_generated(topology, tmp_path)
    assert len(results) >= 45
    assert all(passed for _, passed, _ in results)


def test_bad_topology_is_not_silently_rendered_as_valid(topology):
    edge = next(d for d in topology["devices"] if d["name"] == "EDGE-HQ")
    edge["interfaces"][0]["address"] = "bad-cidr"
    assert any(not c.passed for c in validate_topology(topology))


def test_generated_audit_detects_removed_bgp_prefix(tmp_path, topology):
    generate_all(topology, tmp_path)
    path = tmp_path / "edge-hq.cfg"
    text = path.read_text(encoding="utf-8")
    text = text.replace("  network 10.10.10.0 mask 255.255.255.0\n", "")
    path.write_text(text, encoding="utf-8")
    results = audit_generated(topology, tmp_path)
    assert any(name == "EDGE-HQ:bgp-prefix:10.10.10.0/24" and not passed for name, passed, _ in results)


def test_generated_audit_detects_hsrp_priority_drift(tmp_path, topology):
    generate_all(topology, tmp_path)
    path = tmp_path / "dist-hq-a.cfg"
    text = path.read_text(encoding="utf-8").replace("standby 10 priority 110", "standby 10 priority 90")
    path.write_text(text, encoding="utf-8")
    results = audit_generated(topology, tmp_path)
    assert any(name == "DIST-HQ-A:hsrp:10:priority" and not passed for name, passed, _ in results)
