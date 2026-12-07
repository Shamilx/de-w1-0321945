"""Eyni aqreqasiyanı pandas ilə `chunksize` istifadə edərək yerinə yetirir.

`chunksize` vacibdir: 1 milyondan çox sətri bir dəfəyə yükləmək əvəzinə
200 000 sətirlik hissələrlə oxuyuruq. Hər hissə üzrə qrup cəmləri hesablanır
və yekun lüğətdə toplanır.

`amount` sütunu əvvəlcə `string` kimi oxunur, çünki içində "7,25" kimi
vergüllü dəyərlər var. `pd.to_numeric` belə dəyərləri `NaN` edir; biz onları
sayırıq, sonra vergülü nöqtə ilə əvəz edib yenidən çeviririk.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import pandas as pd

from config import DATA_FILE, PANDAS_CHUNK_SIZE, RESULTS_DIRECTORY
from measurement import measure_run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DATA_FILE)
    parser.add_argument("--chunksize", type=int, default=PANDAS_CHUNK_SIZE)
    parser.add_argument(
        "--out-json",
        type=Path,
        default=RESULTS_DIRECTORY / "pandas_summary.json",
    )
    parser.add_argument(
        "--out-groups",
        type=Path,
        default=RESULTS_DIRECTORY / "pandas_groups.csv",
    )
    return parser


def aggregate_with_pandas(csv_path: Path, chunksize: int) -> dict:
    """CSV-ni hissə-hissə oxuyub category × store üzrə cəmləyir."""

    category_store_totals: dict[tuple[str, str], float] = {}
    row_count = 0
    unconvertible_rows = 0
    invalid_rows = 0

    chunk_reader = pd.read_csv(
        csv_path,
        chunksize=chunksize,
        dtype={"amount": "string"},
        keep_default_na=False,
    )

    for chunk in chunk_reader:
        row_count += len(chunk)

        raw_amount = chunk["amount"]

        # Birbaşa çevirmə: "7,25" burada NaN olacaq. Bunlar bizim "səhv" sətirlərdir.
        direct_amount = pd.to_numeric(raw_amount, errors="coerce")
        unconvertible_rows += int(direct_amount.isna().sum())

        # Düzəliş: vergülü nöqtə ilə əvəz edib yenidən çeviririk.
        corrected_amount = pd.to_numeric(
            raw_amount.str.replace(",", ".", regex=False),
            errors="coerce",
        )
        invalid_rows += int(corrected_amount.isna().sum())

        # Hər hansı səbəbdən hələ də çevrilməyən sətir qalarsa, onu atırıq.
        # Normal datasetdə bu say 0 olmalıdır.
        valid_chunk = chunk.assign(amount=corrected_amount).dropna(
            subset=["amount"]
        )

        grouped_amounts = valid_chunk.groupby(
            ["category", "store"],
            sort=True,
        )["amount"].sum()

        for (category, store), group_total in grouped_amounts.items():
            group_key = (category, store)
            category_store_totals[group_key] = (
                category_store_totals.get(group_key, 0.0) + float(group_total)
            )

    groups = [
        {
            "category": category,
            "store": store,
            "total_amount": round(total_amount, 2),
        }
        for (category, store), total_amount in sorted(
            category_store_totals.items()
        )
    ]

    # Stream və DuckDB ilə eyni qayda: əvvəlcə qrup cəmini yuvarlaqlaşdır,
    # sonra ümumi məbləği topla.
    grand_total = round(sum(item["total_amount"] for item in groups), 2)

    return {
        "row_count": row_count,
        "unconvertible_rows": unconvertible_rows,
        "invalid_rows": invalid_rows,
        "grand_total": grand_total,
        "groups": groups,
    }


def write_groups_csv(groups: list[dict], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as output_file:
        csv_writer = csv.DictWriter(
            output_file,
            fieldnames=["category", "store", "total_amount"],
        )
        csv_writer.writeheader()
        csv_writer.writerows(groups)


def main() -> int:
    arguments = build_parser().parse_args()

    if not arguments.csv.exists():
        raise SystemExit(
            f"CSV tapılmadı: {arguments.csv}. Əvvəlcə `python gen_w1.py 0321945` işlədin."
        )

    print(f"CSV: {arguments.csv}")
    print(f"chunksize: {arguments.chunksize:,}")

    aggregation_result, measurement = measure_run(
        lambda: aggregate_with_pandas(arguments.csv, arguments.chunksize)
    )

    summary = {
        "method": "pandas_chunksize",
        "csv": str(arguments.csv),
        "chunksize": arguments.chunksize,
        "row_count": aggregation_result["row_count"],
        "unconvertible_rows": aggregation_result["unconvertible_rows"],
        "invalid_rows": aggregation_result["invalid_rows"],
        "grand_total": aggregation_result["grand_total"],
        "elapsed_seconds": round(measurement.elapsed_seconds, 4),
        "baseline_rss_mb": round(measurement.baseline_rss_mb, 2),
        "peak_rss_mb": round(measurement.peak_rss_mb, 2),
        "groups": aggregation_result["groups"],
    }

    arguments.out_json.parent.mkdir(parents=True, exist_ok=True)
    arguments.out_json.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_groups_csv(aggregation_result["groups"], arguments.out_groups)

    print()
    print(f"Sətir sayı:                 {summary['row_count']:,}")
    print(f"Ədədə çevrilməyən sətir:    {summary['unconvertible_rows']:,}")
    print(f"Düzəlişdən sonra qalan:     {summary['invalid_rows']:,}")
    print(f"Ümumi məbləğ:               {summary['grand_total']:,.2f}")
    print(f"Keçid vaxtı:                {summary['elapsed_seconds']:.3f} s")
    print(f"Pik RSS:                    {summary['peak_rss_mb']:.2f} MB")
    print()
    print(f"{'category':<12} {'store':<20} {'total_amount':>16}")
    print("-" * 52)
    for group in aggregation_result["groups"]:
        print(
            f"{group['category']:<12} {group['store']:<20} "
            f"{group['total_amount']:>16,.2f}"
        )
    print()
    print(f"JSON: {arguments.out_json}")
    print(f"CSV:  {arguments.out_groups}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
