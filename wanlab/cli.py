from __future__ import annotations

import argparse
from pathlib import Path

from .generator import audit_generated, generate_all
from .validator import load_topology, validate_topology


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wanlab", description="Enterprise WAN configuration and design validation lab")
    parser.add_argument("--config", default="configs/topology.json", help="Path to topology JSON")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate", help="Validate addressing, VLANs, routing and HSRP design")
    gen = sub.add_parser("generate", help="Generate Cisco IOS-style configuration files")
    gen.add_argument("--out", default="build/configs", help="Output directory")
    audit = sub.add_parser("audit", help="Audit generated configuration files")
    audit.add_argument("--dir", default="build/configs", help="Directory containing generated configs")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        topology = load_topology(args.config)
    except (OSError, ValueError) as exc:
        print(f"ERROR: could not load topology: {exc}")
        return 2

    if args.command == "validate":
        checks = validate_topology(topology)
        failed = [c for c in checks if not c.passed]
        print(f"Topology: {topology.get('project', 'Unnamed')}")
        print(f"Devices: {len(topology.get('devices', []))} | Automated checks: {len(checks)}")
        for check in checks:
            print(f"{'PASS' if check.passed else 'FAIL'}  {check.name} - {check.detail}")
        print(f"\nResult: {len(checks) - len(failed)}/{len(checks)} checks passed")
        return 1 if failed else 0

    if args.command == "generate":
        failures = [c for c in validate_topology(topology) if not c.passed]
        if failures:
            print("ERROR: validation failed; refusing to generate configurations")
            for check in failures:
                print(f"FAIL  {check.name}: {check.detail}")
            return 1
        paths = generate_all(topology, args.out)
        print(f"Generated {len(paths)} device configurations in {Path(args.out)}")
        for path in paths:
            print(f"  {path}")
        return 0

    if args.command == "audit":
        results = audit_generated(topology, args.dir)
        failed = [item for item in results if not item[1]]
        for name, passed, detail in results:
            print(f"{'PASS' if passed else 'FAIL'}  {name} - {detail}")
        print(f"\nResult: {len(results) - len(failed)}/{len(results)} configuration assertions passed")
        return 1 if failed else 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
