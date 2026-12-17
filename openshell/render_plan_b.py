"""Render exact, address-pinned TCP policies for an operator-provisioned private network."""
import argparse
from copy import deepcopy
from ipaddress import IPv4Address, IPv4Network
import json
from pathlib import Path
import re

import yaml


_PRIVATE = tuple(IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
_NAME = re.compile(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
                   r"[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?")


def endpoint(host: str, address: str, port: int) -> dict:
    ip = IPv4Address(address)
    if not _NAME.fullmatch(host) or not any(ip in network for network in _PRIVATE):
        raise ValueError("an exact DNS name and an RFC1918 IPv4 address are required")
    rule = {"host": host, "port": port, "protocol": "tcp", "allowed_ips": [f"{ip}/32"]}
    if port in (443, 6379):
        rule["tls"] = "skip"
    return rule


def render(web: dict, ai: dict, ai_target: tuple[str, str], redis_target: tuple[str, str],
           inference_ip: str | None) -> tuple[dict, dict]:
    if ai_target[0] in {"inference.local", redis_target[0]} or redis_target[0] == "inference.local":
        raise ValueError("the AI, Redis, and inference endpoints must use distinct hostnames")
    if web["network_policies"] or ai["network_policies"]:
        raise ValueError("split policy templates must start without network grants")
    web, ai = deepcopy(web), deepcopy(ai)
    web["network_policies"]["legal_ai"] = {
        "endpoints": [endpoint(*ai_target, 8000)],
        "binaries": [{"path": "/opt/java/openjdk/bin/java"}],
    }
    destinations = [endpoint(*redis_target, 6379)]
    if inference_ip is not None:
        destinations.append(endpoint("inference.local", inference_ip, 443))
    ai["network_policies"]["legal_dependencies"] = {
        "endpoints": destinations,
        "binaries": [{"path": "/usr/local/bin/python3.14"}],
    }
    return web, ai


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--ai", nargs=2, required=True, metavar=("HOST", "PRIVATE_IP"))
    parser.add_argument("--redis", nargs=2, required=True, metavar=("HOST", "PRIVATE_IP"))
    parser.add_argument("--inference-ip")
    args = parser.parse_args()
    templates = Path(__file__).parent
    names = ("policy-web.yaml", "policy-ai.yaml")
    base = [yaml.safe_load((templates / name).read_text(encoding="utf-8")) for name in names]
    try:
        policies = render(*base, args.ai, args.redis, args.inference_ip)
        args.output.mkdir(parents=True, exist_ok=False)
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))
    for name, policy in zip(names, policies, strict=True):
        (args.output / name).write_text(json.dumps(policy, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
