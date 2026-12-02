# Enterprise WAN Automation Lab

A Python-based configuration generator and pre-deployment validator for a three-site enterprise network. It models an HQ campus and two branches, validates the addressing and control-plane design, generates Cisco IOS/IOS-XE-style configuration files, and checks the generated output against the topology inventory.

> **Scope:** this repository validates a network design and generates reviewable configurations. It does not connect to production routers, push changes to devices, emulate packet forwarding, or prove live convergence/failover. Use a licensed Cisco lab image or physical lab to validate commands and runtime behavior before deployment.

## Architecture

![Three-site WAN topology](docs/architecture.png)

The reference inventory contains **7 devices**:

- `EDGE-HQ` — WAN edge router with OSPF and eBGP to an upstream ISP.
- `BRANCH-01` and `BRANCH-02` — branch routers with OSPF WAN links and passive user LAN interfaces.
- `DIST-HQ-A` and `DIST-HQ-B` — Layer 3 distribution switches with three VLAN SVIs and HSRP first-hop redundancy.
- `ACCESS-BRANCH-01` and `ACCESS-BRANCH-02` — Layer 2 access switches with access-port VLAN assignment.

The HQ campus has Corporate (VLAN 10), Voice (VLAN 20), and Server (VLAN 30) segments. Each HSRP group has the same virtual gateway on both distribution switches, with different SVI addresses and priorities. Trunks use explicit VLAN allow-lists rather than allowing every VLAN.

## Features

- **Topology preflight:** IPv4 address parsing, duplicate-address checks, point-to-point link pairing, subnet overlap detection, VLAN range/uniqueness, trunk allow-list checks, and access-port VLAN validation.
- **Routing checks:** OSPF router-ID and interface participation checks, directly connected eBGP peer validation, remote ASN validation, and canonical BGP network statements.
- **First-hop redundancy:** HSRP VIP subnet membership, peer consistency, group range, unique SVI addresses, and peer count checks.
- **Configuration generation:** IOS/IOS-XE-style router, Layer 3 switch, and Layer 2 access switch stanzas.
- **Generated-config audit:** verifies device files, expected interfaces, OSPF/BGP stanzas, HSRP virtual IP/preempt lines, and trunk VLAN allow-lists.
- **Automated tests:** positive-path and fault-injection tests for invalid addressing, overlapping subnets, invalid BGP peers, VLAN errors, HSRP drift, and output generation.

## Measured validation results

These are results from the included local topology and test suite, not production network performance claims.

| Validation | Result |
|---|---:|
| Network devices represented | 7 |
| Topology/design checks | **130 / 130 passed** |
| Generated device configuration files | **7 / 7 created** |
| Generated configuration assertions | **98 / 98 passed** |
| Automated Python tests | **32 passed** |

Reproduce the results using the commands below. The generated configuration files used for the included audit are also in [`examples/generated-configs/`](examples/generated-configs/).

![Local validation output](screenshots/validation-results.png)

![Generated Cisco configuration preview](screenshots/config-preview.png)

## Repository structure

```text
enterprise-wan-automation-lab/
├── configs/
│   └── topology.json              # Device, interface, VLAN, HSRP, OSPF and BGP inventory
├── wanlab/
│   ├── validator.py               # IP, link, routing, VLAN and HSRP design checks
│   ├── generator.py               # IOS-style config renderer and output auditor
│   ├── cli.py                     # validate / generate / audit commands
│   └── __main__.py
├── examples/generated-configs/   # Generated reference device configurations
├── tests/                         # 32 automated tests
├── docs/architecture.dot          # Editable Graphviz source
├── docs/architecture.png          # Architecture diagram
├── screenshots/                   # CLI and config preview captures
└── reports/                        # Reproducible command/test output
```

## Run locally on Windows

Python 3.10+ is required. No cloud account, Docker, network device, or external API key is needed for local validation.

Open **Command Prompt** in the repository folder and run:

```cmd
py -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 1. Validate the topology

```cmd
python -m wanlab --config configs\topology.json validate
```

The command exits with a non-zero status when any design check fails.

### 2. Generate device configurations

```cmd
python -m wanlab --config configs\topology.json generate --out build\configs
```

Files are written as one `.cfg` file per device. The generator refuses to proceed when the topology has failed checks.

### 3. Audit the generated files

```cmd
python -m wanlab --config configs\topology.json audit --dir build\configs
```

### 4. Run the automated test suite

```cmd
python -m pytest -q
```

To run all checks in one Command Prompt session:

```cmd
python -m wanlab --config configs\topology.json validate
python -m wanlab --config configs\topology.json generate --out build\configs
python -m wanlab --config configs\topology.json audit --dir build\configs
python -m pytest -q
```

## How the topology inventory works

`configs/topology.json` is the source of truth. Each device declares its role, physical interface addresses, OSPF participation, optional BGP neighbor data, VLANs, SVIs, HSRP groups, trunks, and access ports. Point-to-point links are separately declared and checked against the device/interface inventory.

To add a branch, add its router and access switch entries, define a non-overlapping LAN and WAN subnet, add a paired WAN interface on the HQ edge, and add the point-to-point link declaration. Then run `validate`, `generate`, `audit`, and the test suite again.

## Using generated configurations in a lab

The `.cfg` files are intentionally readable and include review comments. They are starting templates, not a universal compatibility guarantee. Before loading them into Cisco Modeling Labs, EVE-NG, GNS3, or physical gear:

1. Confirm the IOS/IOS-XE release and the exact interface naming on the target image.
2. Confirm feature/licensing support for OSPF, eBGP, HSRP, and the selected switchport commands.
3. Review the addressing plan and BGP advertisements against the lab topology.
4. Apply to an isolated lab first and verify adjacencies, route tables, HSRP state, and end-to-end reachability.
5. Save a rollback configuration before testing changes.

Cisco device images are not bundled with this repository; use images you are licensed to run. The local test suite validates the inventory and generated text, not live Cisco CLI acceptance or packet forwarding.

## CI

GitHub Actions runs the Python tests and the topology validation/generation/audit flow on pushes and pull requests.

## Resume-ready project entry

**Enterprise WAN Configuration Automation & Resilience Lab | Python, Cisco IOS/IOS-XE, OSPF, eBGP, VLANs, HSRP, pytest**

- Built a Python-driven configuration workflow for a 3-site enterprise topology spanning 7 Cisco-style devices, generating router and switch configurations for OSPF, eBGP, VLAN segmentation, 802.1Q trunks, and HSRP gateway redundancy.
- Passed **130/130 topology checks** and **98/98 generated-config assertions**; automated **32 regression tests** covering duplicate IPs, subnet overlap, invalid BGP peers, VLAN drift, HSRP mismatch, and configuration generation.

Only retain the measured counts above while the repository and its test output remain unchanged. Do not describe the lab as having achieved a live network uptime or failover-time improvement; those behaviors have not been measured here.

## License and use

Portfolio/educational reference. Review vendor command syntax and security policy before use in any operational environment.
