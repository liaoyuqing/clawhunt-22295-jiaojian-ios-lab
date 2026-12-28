#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deterministic synthetic seed generator for the JiaoJian lab.

Every site, technician, pickup, tube code and note below is fictional.
No real patient, clinician, institution or production data is involved.
Only the Python standard library is used. Output is byte-stable for a seed.
"""
import argparse
import hashlib
import json
import os
import random
import sys

DEFAULT_SEED = 13282

SITES = [
    ("SITE-Q", "青杉社区采样点"),
    ("SITE-L", "柳湾社区采样点"),
    ("SITE-W", "梧里社区采样点"),
    ("SITE-H", "荷汀社区采样点"),
]
TECHS = [
    ("TECH-01", "接样员甲"),
    ("TECH-02", "接样员乙"),
    ("TECH-03", "接样员丙"),
]
KINDS = ["咽拭子-模拟", "鼻拭子-模拟", "唾液-模拟"]
NOTES = [
    "条码略皱，已复核为可读。",
    "冷藏箱 2 号，交接时先取。",
    "送检单随箱，缺一张说明单。",
    "条码第二段有污渍，手工补录。",
]
TOTAL_PICKUPS = 64


def build(seed: int) -> dict:
    rnd = random.Random(seed)
    pickups = []
    for i in range(1, TOTAL_PICKUPS + 1):
        site_id, site_name = SITES[(i - 1) % len(SITES)]
        tech_id, tech_name = rnd.choice(TECHS)
        kind = rnd.choice(KINDS)
        tube_count = rnd.choice([1, 1, 2, 2, 3])
        short = site_id.split("-")[1]
        tubes = ["TG-%s-%03d-%s" % (short, i, chr(65 + j)) for j in range(tube_count)]
        if i % 19 == 0:
            status = "handed_over"
        elif i % 11 == 0:
            status = "collected"
        else:
            status = "pending"
        version = 2 if status == "handed_over" else 1
        if status == "handed_over":
            note = "种子初始化：已生成回执（合成）。"
        elif i % 13 == 0:
            note = rnd.choice(NOTES)
        else:
            note = ""
        hour = 8 + ((i - 1) // 10)
        minute = (i * 7) % 60
        pickups.append({
            "id": "PK-%04d" % i,
            "site_id": site_id,
            "site_name": site_name,
            "tech_id": tech_id,
            "tech_name": tech_name,
            "scheduled_slot": "2026-12-29T%02d:%02d:00+08:00" % (hour, minute),
            "requester_code": "RQ-%04d" % i,
            "specimen_kind": kind,
            "tube_codes": tubes,
            "tube_count": tube_count,
            "status": status,
            "version": version,
            "note": note,
            "updated_at": "2026-12-29T07:00:00+08:00",
        })
    payload = {
        "meta": {
            "seed": seed,
            "generator": "tools/gen_seed.py",
            "notice": "全部为合成教学数据；机构、人员、取样项、管码与备注均属虚构。",
            "total_pickups": TOTAL_PICKUPS,
            "total_sites": len(SITES),
            "total_technicians": len(TECHS),
        },
        "session": {
            "bootstrap_refresh_code": "REF-%d-BOOT" % seed,
            "token_ttl_ms": 60000,
            "realm": "jiaojian-lab",
        },
        "sites": [{"id": s[0], "name": s[1]} for s in SITES],
        "technicians": [{"id": t[0], "name": t[1]} for t in TECHS],
        "pickups": pickups,
    }
    return payload


def dumps(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Generate the synthetic JiaoJian lab seed.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", default=None,
                        help="Output path (default: workspace/mock-api/data/seed.json)")
    parser.add_argument("--stdout", action="store_true", help="Print the JSON instead of writing")
    args = parser.parse_args(argv)
    payload = build(args.seed)
    text = dumps(payload)
    if args.stdout:
        sys.stdout.buffer.write(text.encode("utf-8"))
        return 0
    here = os.path.dirname(os.path.abspath(__file__))
    lab_root = os.path.dirname(here)
    out = args.out or os.path.join(lab_root, "workspace", "mock-api", "data", "seed.json")
    parent = os.path.dirname(os.path.abspath(out))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(text.encode("utf-8"))
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    pickups = payload["pickups"]
    print("GEN_SEED_OK seed=%d pickups=%d sites=%d technicians=%d tubes=%d sha256=%s out=%s" % (
        args.seed, len(pickups), len(payload["sites"]), len(payload["technicians"]),
        sum(len(p["tube_codes"]) for p in pickups), digest, out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
