"""Eyni aqreqasiyanı DuckDB ilə yerinə yetirir.

DuckDB CSV-ni birbaşa oxuya bilir və aqreqasiyanı SQL-in C++ qatında edir.
Biz bütün sütunları `all_varchar=true` ilə mətn kimi oxuyuruq, çünki `amount`
sütununda həm nöqtəli, həm də vergüllü onluq kəsrlər var.

İki çevirmə müqayisə edilir:
- `TRY_CAST(amount AS DOUBLE)` — birbaşa çevirmə; vergüllü sətirlərdə NULL qaytarır.
- `TRY_CAST(replace(amount, ',', '.') AS DOUBLE)` — düzəldilmiş çevirmə.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import duckdb

from config import DATA_FILE, RESULTS_DIRECTORY
from measurement import measure_run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DATA_FILE)
    parser.add_argument(
        "--threads",
        type=int,
        default=None,
        help="DuckDB thread sayı; verilməzsə DuckDB özü seçir.",
    )
    parser.add_argument(
        "--out-json",
        type=Path,
        default=RESULTS_DIRECTORY / "duckdb_summary.json",
    )
    parser.add_argument(
        "--out-groups",
        type=Path,
        default=RESULTS_DIRECTORY / "duckdb_groups.csv",
    )
    return parser


def escape_sql_path(csv_path: Path) -> str:
    """Windows yolunu SQL sətri içində təhlükəsiz istifadə etmək üçün."""

    return csv_path.as_posix().replace("'", "''")


def aggregate_with_duckdb(csv_path: Path, threads: int | None) -> dict:
    """DuckDB ilə category × store üzrə cəmləyir."""

    connection = duckdb.connect()
    try:
        if threads is not None:
            connection.execute(f"SET threads={int(threads)}")

        source = (
            f"read_csv('{escape_sql_path(csv_path)}', "
            "header=true, all_varchar=true)"
        )
        query = f"""
            WITH raw_sales AS (
                SELECT
                    category,
                    store,
                    amount,
                    TRY_CAST(amount AS DOUBLE) AS direct_amount,
                    TRY_CAST(replace(amount, ',', '.') AS DOUBLE)
                        AS corrected_amount
                FROM {source}
            )
            SELECT
                category,
                store,
                SUM(corrected_amount) AS total_amount,
                COUNT(*) AS row_count,
                SUM(
                    CASE WHEN direct_amount IS NULL THEN 1 ELSE 0 END
                ) AS unconvertible_rows
            FROM raw_sales
            GROUP BY category, store
            ORDER BY category, store
        """
        query_rows = connection.execute(query).fetchall()
    finally:
        connection.close()

    groups = [
        {
            "category": category,
            "store": store,
            "total_amount": round(float(total_amount), 2),
            "row_count": int(row_count),
        }
        for category, store, total_amount, row_count, _ in query_rows
    ]

    return {
        "row_count": sum(item["row_count"] for item in groups),
        "unconvertible_rows": sum(int(row[4]) for row in query_rows),
        "grand_total": round(sum(item["total_amount"] for item in groups), 2),
        "groups": groups,
    }


def write_groups_csv(groups: list[dict], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as output_file:
        csv_writer = csv.DictWriter(
            output_file,
            fieldnames=["category", "store", "total_amount", "row_count"],
        )
        csv_writer.writeheader()
        csv_writer.writerows(groups)


def main() -> int:
    arguments = build_parser().parse_args()

    if not arguments.csv.exists():
        raise SystemExit(
            f"CSV tapılmadı: {arguments.csv}. Əvvəlcə `python gen_w1.py 0321945` işlədin."
        )

    thread_label = (
        arguments.threads if arguments.threads is not None else "default"
    )
    print(f"CSV: {arguments.csv}")
    print(f"DuckDB threads: {thread_label}")

    aggregation_result, measurement = measure_run(
        lambda: aggregate_with_duckdb(arguments.csv, arguments.threads)
    )

    summary = {
        "method": "duckdb",
        "csv": str(arguments.csv),
        "threads": thread_label,
        "row_count": aggregation_result["row_count"],
        "unconvertible_rows": aggregation_result["unconvertible_rows"],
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
    print(f"Ümumi məbləğ:               {summary['grand_total']:,.2f}")
    print(f"Keçid vaxtı:                {summary['elapsed_seconds']:.3f} s")
    print(f"Pik RSS:                    {summary['peak_rss_mb']:.2f} MB")
    print()
    print(f"{'category':<12} {'store':<20} {'total_amount':>16} {'rows':>10}")
    print("-" * 64)
    for group in aggregation_result["groups"]:
        print(
            f"{group['category']:<12} {group['store']:<20} "
            f"{group['total_amount']:>16,.2f} {group['row_count']:>10,}"
        )
    print()
    print(f"JSON: {arguments.out_json}")
    print(f"CSV:  {arguments.out_groups}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
