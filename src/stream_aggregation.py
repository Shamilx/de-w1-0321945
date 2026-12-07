"""CSV-ni pandas olmadan, sətir-sətir oxuyub category × store üzrə cəmləyir.

Bu skriptin məqsədi iki şeyi göstərməkdir:
1. Böyük CSV-ni bütöv yaddaşa yükləmədən emal etmək mümkündür.
2. `amount` sahəsindəki vergüllü onluq kəsrləri düzgün tanımaq lazımdır.

Generator sətirlərin təxminən 0.3%-də məbləği "7,25" kimi yazır. `csv.reader`
həmin dəyəri bir sahə kimi qaytarır, çünki CSV-də dırnaq içindədir. Sadəcə
`float("7,25")` xəta verir; vergülü nöqtə ilə əvəz etdikdə düzgün oxunur.
"""

from __future__ import annotations

import argparse
import csv
import json
import tracemalloc
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from config import DATA_FILE, EXPECTED_HEADER, RESULTS_DIRECTORY
from measurement import MeasurementResult, measure_run


@dataclass(frozen=True)
class SalesRow:
    """CSV-dən oxunmuş bir satış sətri."""

    row_number: int
    category: str
    store: str
    amount_text: str
    sold_at: str


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DATA_FILE)
    parser.add_argument(
        "--out-json",
        type=Path,
        default=RESULTS_DIRECTORY / "stream_summary.json",
    )
    parser.add_argument(
        "--out-groups",
        type=Path,
        default=RESULTS_DIRECTORY / "stream_groups.csv",
    )
    return parser


def iter_sales_rows(csv_path: Path) -> Iterator[SalesRow]:
    """CSV-ni bir sətir də yaddaşda saxlamadan ardıcıl olaraq verir.

    `yield` sayəsində faylın hamısı yaddaşa yüklənmir. Bu, stream metodunun
    əsas üstünlüyüdür.
    """

    with csv_path.open("r", encoding="utf-8", newline="") as csv_file:
        csv_reader = csv.reader(csv_file)
        header = next(csv_reader, None)
        if header != EXPECTED_HEADER:
            raise ValueError(f"Gözlənilməyən başlıq: {header!r}")

        for row_number, fields in enumerate(csv_reader, start=1):
            if len(fields) != len(EXPECTED_HEADER):
                raise ValueError(
                    f"{row_number}-ci sətirdə {len(fields)} sahə var: {fields!r}"
                )

            yield SalesRow(
                row_number=row_number,
                category=fields[1],
                store=fields[2],
                amount_text=fields[3],
                sold_at=fields[4],
            )


def parse_amount_text(amount_text: str) -> float:
    """Həm "12.34", həm də "12,34" mətnini ədədə çevirir."""

    return float(amount_text.replace(",", "."))


def aggregate_sales_rows(csv_path: Path) -> dict:
    """Bütün sətirləri bir dəfə gəzib qrup cəmlərini hesablayır."""

    category_store_totals: dict[tuple[str, str], float] = defaultdict(float)
    row_count = 0
    unconvertible_rows = 0
    corrected_rows = 0

    for sales_row in iter_sales_rows(csv_path):
        row_count += 1

        try:
            amount_value = float(sales_row.amount_text)
        except ValueError:
            # Bu sətirdə onluq ayırıcı vergüldür. Sətri atmaq əvəzinə düzəldirik.
            unconvertible_rows += 1
            amount_value = parse_amount_text(sales_row.amount_text)
            corrected_rows += 1

        category_store_totals[(sales_row.category, sales_row.store)] += amount_value

    groups = [
        {
            "category": category,
            "store": store,
            "total_amount": round(total_amount, 2),
        }
        for (category, store), total_amount in sorted(category_store_totals.items())
    ]

    # Qrup cəmləri əvvəlcə yuvarlaqlaşdırılır, sonra ümumi məbləğ hesablanır.
    # Bu qayda pandas və DuckDB skriptlərində də eynidir; beləliklə üç metodun
    # nəticəsi bayt-bayt müqayisə oluna bilər.
    grand_total = round(sum(item["total_amount"] for item in groups), 2)

    return {
        "row_count": row_count,
        "unconvertible_rows": unconvertible_rows,
        "corrected_rows": corrected_rows,
        "grand_total": grand_total,
        "groups": groups,
    }


def run_aggregation_once(
    csv_path: Path,
    *,
    use_tracemalloc: bool,
) -> tuple[dict, MeasurementResult, float | None]:
    """Aqreqasiyanı bir dəfə işə salır və istəyə görə tracemalloc pikini ölçür.

    Vaxt ölçməsi üçün təmiz keçid, yaddaş ölçməsi üçün isə ayrıca tracemalloc
    keçidi edilir. Səbəb: tracemalloc özü işi yavaşladır, ona görə onu
    vaxt ölçməsinə qatmırıq.
    """

    traced_peak_mb: float | None = None
    if use_tracemalloc:
        tracemalloc.start()

    try:
        aggregation_result, measurement = measure_run(
            lambda: aggregate_sales_rows(csv_path)
        )
        if use_tracemalloc:
            _, peak_bytes = tracemalloc.get_traced_memory()
            traced_peak_mb = peak_bytes / 1_000_000
    finally:
        if use_tracemalloc:
            tracemalloc.stop()

    return aggregation_result, measurement, traced_peak_mb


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
    print("1) Təmiz keçid: divar saatı + pik RSS ölçülür...")
    clean_result, clean_measurement, _ = run_aggregation_once(
        arguments.csv,
        use_tracemalloc=False,
    )

    print("2) tracemalloc keçidi: Python yaddaş piki ölçülür...")
    traced_result, traced_measurement, traced_peak_mb = run_aggregation_once(
        arguments.csv,
        use_tracemalloc=True,
    )

    if clean_result != traced_result:
        raise RuntimeError("İki keçidin nəticəsi fərqlidir!")

    summary = {
        "method": "python_stream",
        "csv": str(arguments.csv),
        "row_count": clean_result["row_count"],
        "unconvertible_rows": clean_result["unconvertible_rows"],
        "corrected_rows": clean_result["corrected_rows"],
        "grand_total": clean_result["grand_total"],
        "elapsed_seconds": round(clean_measurement.elapsed_seconds, 4),
        "baseline_rss_mb": round(clean_measurement.baseline_rss_mb, 2),
        "peak_rss_mb": round(clean_measurement.peak_rss_mb, 2),
        "tracemalloc_elapsed_seconds": round(
            traced_measurement.elapsed_seconds, 4
        ),
        "tracemalloc_peak_mb": round(traced_peak_mb or 0.0, 2),
        "groups": clean_result["groups"],
    }

    arguments.out_json.parent.mkdir(parents=True, exist_ok=True)
    arguments.out_json.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_groups_csv(clean_result["groups"], arguments.out_groups)

    print()
    print(f"Sətir sayı:                 {summary['row_count']:,}")
    print(f"Ədədə çevrilməyən sətir:    {summary['unconvertible_rows']:,}")
    print(f"Düzəldilmiş sətir:          {summary['corrected_rows']:,}")
    print(f"Ümumi məbləğ:               {summary['grand_total']:,.2f}")
    print(f"Keçid vaxtı:                {summary['elapsed_seconds']:.3f} s")
    print(f"Pik RSS:                    {summary['peak_rss_mb']:.2f} MB")
    print(f"tracemalloc pik:            {summary['tracemalloc_peak_mb']:.2f} MB")
    print(
        "tracemalloc keçid vaxtı:    "
        f"{summary['tracemalloc_elapsed_seconds']:.3f} s"
    )
    print()
    print(f"{'category':<12} {'store':<20} {'total_amount':>16}")
    print("-" * 52)
    for group in clean_result["groups"]:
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
