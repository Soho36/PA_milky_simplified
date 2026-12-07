"""Extend the verified November NQ series using the existing continuous-contract builder."""
import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pandas as pd

MT5 = Path("I:/PycharmProjects/MT5_Redgreen_tester")
sys.path.insert(0, str(MT5 / "python"))
import build_continuous

DATA = Path("F:/DATABENTO/MNQ_16_YEARS")
OUT = DATA / "NQ_extended_20261205"
OLD = DATA / "NQ_extended_20261114"
NAME = "MT5_NQ_continuous_2010-2026_ohlcv-1m.csv"
TOPUP = DATA / "TopUps/glbx-mdp3-20261113-20261205.ohlcv-1m.csv"


def main():
    OUT.mkdir(exist_ok=True)
    previous = DATA / "2026-10-01_2026-11-14.csv"
    old, new = (pd.read_csv(p).sort_values(["ts_event", "instrument_id"]).reset_index(drop=True)
                for p in (previous, TOPUP))
    for frame in (old, new):
        assert not frame.duplicated(["ts_event", "instrument_id"]).any()
    common = old[old.ts_event >= new.ts_event.min()].reset_index(drop=True)
    assert len(common) and new.ts_event.min().startswith("2026-11-13")
    pd.testing.assert_frame_equal(common, new[new.ts_event <= old.ts_event.max()].reset_index(drop=True))
    trimmed = OUT / "new_minutes.csv"
    new[new.ts_event > old.ts_event.max()].to_csv(trimmed, index=False)
    build_continuous.main("NQ", OUT, [previous, trimmed])
    suffix = OUT / "MT5_NQ_continuous_2026-2026_ohlcv-1m.csv"
    verify = json.loads((MT5 / "Reports/nq_extension_20261117/mt5_import/import.completed.json").read_text())
    with (OLD / NAME).open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == verify["csv_sha256"]
    # Compare overlapping full November sessions before appending the new ones.
    with (OLD / NAME).open("rb") as f:
        f.seek(-4_000_000, 2)
        f.readline()
        old_nov = [s.rstrip() for s in f if s.startswith(b"2026.11.")]
    with suffix.open("rb") as f:
        lines = list(f)[1:]
    assert old_nov == [s.rstrip() for s in lines if b"2026.11.01" <= s[:10] <= b"2026.11.13"]
    tail = [s for s in lines if s[:10] > b"2026.11.13"]
    assert tail[0].startswith(b"2026.11.16") and tail[-1].startswith(b"2026.12.04\t23:59")
    assert len({s[:19] for s in tail}) == len(tail)
    for s in tail:
        _, _, o, h, l, c, tv, v, spread = s.split()
        o, h, l, c = map(float, (o, h, l, c))
        assert 0 < l <= min(o,c) <= max(o,c) <= h and all((4*x).is_integer() for x in (o,h,l,c))
        assert int(tv) == int(v) > 0 and int(spread) == 1
    with (OUT / "MT5_NQ_continuous_2026-2026_rolls.csv").open() as f:
        rolls = list(csv.DictReader(f))
    with (OLD / NAME.replace("ohlcv-1m", "rolls")).open() as f:
        last_contract = list(csv.DictReader(f))[-1]["instrument_id"]
    assert rolls[-1]["instrument_id"] == last_contract and rolls[-1]["date"] <= "2026-11-13"
    shutil.copyfile(OLD / NAME.replace("ohlcv-1m", "rolls"), OUT / NAME.replace("ohlcv-1m", "rolls"))
    shutil.copyfile(OLD / NAME, OUT / NAME)
    with (OUT / NAME).open("ab") as f:
        f.writelines(tail)
    print("Matched raw overlap:", len(common), "verified overlapping bars:", len(old_nov),
          "added bars:", len(tail), "total:", verify["rows"] + len(tail), flush=True)


if __name__ == "__main__":
    main()
