#!/usr/bin/env python3
"""Export benchmark samples and allocator size classes from a matrix directory."""
import argparse
import csv
import json
from pathlib import Path
import re


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    rows = json.loads((args.matrix / "results.json").read_text())
    fields = ["repeat", "commands", "padding", "mode", "loaded", "resume_seconds",
              "heap_0", "heap_1", "footprint_0", "footprint_1", "peak_footprint_1",
              "peak_rss_bytes", "blocks_96k_1", "blocks_128k_1"]
    with args.csv.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            case = args.matrix / (f"r{row['repeat']}-n{row['commands']}"
                                  f"-s{row['padding']}-{row['mode']}")
            heap = case / "heap-1.txt"
            if heap.exists():
                raw = heap.read_text()
                for size in (96, 128):
                    m = re.search(rf"\b{size}KB\[(\d+)\]", raw)
                    row[f"blocks_{size}k_1"] = int(m[1]) if m else ""
                m = re.search(r"Physical footprint \(peak\):\s*([^\n]+)", raw)
                row["peak_footprint_1"] = m[1].strip() if m else ""
            writer.writerow(row)


if __name__ == "__main__":
    main()
