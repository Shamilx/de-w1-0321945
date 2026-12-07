"""Üç aqreqasiya metodunun nəticələrini müqayisə edir.

Metodlar:
- `python_stream` — pandas olmadan sətir-sətir oxuma.
- `pandas_chunksize` — pandas ilə hissə-hissə oxuma.
- `duckdb` — DuckDB SQL ilə oxuma.

Müqayisə 24 category × store qrupu üzrə aparılır. Qrup cəmləri əvvəlcə 2
onluğa yuvarlaqlaşdırılır, sonra fərqlər hesablanır. Səbəb: fərqli üsullar
float ədədləri fərqli sıra ilə toplaya bilər və son onluqlarda cüzi fərq yaranar.
Bizim üçün vacib olan 2 onluq dəqiqliklə eyni nəticədir.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from config import RESULTS_DIRECTORY

SUMMARY_FILES = {
    "python_stream": RESULTS_DIRECTORY / "stream_summary.json",
    "pandas_chunksize": RESULTS_DIRECTORY / "pandas_summary.json",
    "duckdb": RESULTS_DIRECTORY / "duckdb_summary.json",
}

METHOD_LABELS = {
    "python_stream": "Python stream",
    "pandas_chunksize": "pandas chunksize",
    "duckdb": "DuckDB",
}


def load_summary(summary_path: Path) -> dict:
    return json.loads(summary_path.read_text(encoding="utf-8"))


def build_group_map(summary: dict) -> dict[tuple[str, str], float]:
    return {
        (group["category"], group["store"]): float(group["total_amount"])
        for group in summary["groups"]
    }


def compare_methods() -> dict:
    summaries = {
        method_name: load_summary(summary_path)
        for method_name, summary_path in SUMMARY_FILES.items()
    }

    reference_summary = summaries["python_stream"]
    reference_groups = build_group_map(reference_summary)

    method_results = []
    for method_name, summary in summaries.items():
        current_groups = build_group_map(summary)

        common_group_keys = sorted(set(reference_groups) & set(current_groups))
        missing_group_keys = sorted(
            set(reference_groups) ^ set(current_groups)
        )

        # 2 onluğa yuvarlaqlaşdırılmış dəyərlər üzərində fərq.
        rounded_differences = [
            abs(
                round(reference_groups[group_key], 2)
                - round(current_groups[group_key], 2)
            )
            for group_key in common_group_keys
        ]
        rounded_mismatches = sum(
            1 for difference in rounded_differences if difference > 0.0
        )

        method_results.append(
            {
                "method": method_name,
                "label": METHOD_LABELS[method_name],
                "row_count": summary["row_count"],
                "unconvertible_rows": summary["unconvertible_rows"],
                "grand_total": summary["grand_total"],
                "elapsed_seconds": summary["elapsed_seconds"],
                "peak_rss_mb": summary["peak_rss_mb"],
                "tracemalloc_peak_mb": summary.get("tracemalloc_peak_mb"),
                "group_count": len(current_groups),
                "missing_groups": missing_group_keys,
                "max_abs_group_difference": (
                    round(max(rounded_differences), 6)
                    if rounded_differences
                    else None
                ),
                "rounded_group_mismatches": rounded_mismatches,
            }
        )

    result = {
        "reference_method": "python_stream",
        "rounding_decimals": 2,
        "methods": method_results,
        "all_row_counts_equal": len(
            {item["row_count"] for item in method_results}
        ) == 1,
        "all_bad_row_counts_equal": len(
            {item["unconvertible_rows"] for item in method_results}
        ) == 1,
        "all_grand_totals_equal": len(
            {item["grand_total"] for item in method_results}
        ) == 1,
        "all_groups_equal_rounded": all(
            item["rounded_group_mismatches"] == 0 for item in method_results
        ),
    }
    return result


def write_comparison_csv(method_results: list[dict], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as output_file:
        csv_writer = csv.writer(output_file)
        csv_writer.writerow(
            [
                "method",
                "label",
                "row_count",
                "unconvertible_rows",
                "grand_total",
                "elapsed_seconds",
                "peak_rss_mb",
                "tracemalloc_peak_mb",
                "group_count",
                "max_abs_group_difference",
                "rounded_group_mismatches",
            ]
        )
        for item in method_results:
            csv_writer.writerow(
                [
                    item["method"],
                    item["label"],
                    item["row_count"],
                    item["unconvertible_rows"],
                    item["grand_total"],
                    item["elapsed_seconds"],
                    item["peak_rss_mb"],
                    item["tracemalloc_peak_mb"],
                    item["group_count"],
                    item["max_abs_group_difference"],
                    item["rounded_group_mismatches"],
                ]
            )


def main() -> int:
    missing_files = [
        summary_path
        for summary_path in SUMMARY_FILES.values()
        if not summary_path.exists()
    ]
    if missing_files:
        raise SystemExit(
            "Əvvəlcə bütün aqreqasiya skriptlərini işlədin. Çatışmayan fayllar: "
            + ", ".join(str(path) for path in missing_files)
        )

    comparison_result = compare_methods()

    output_json = RESULTS_DIRECTORY / "method_comparison.json"
    output_csv = RESULTS_DIRECTORY / "method_comparison.csv"

    output_json.write_text(
        json.dumps(comparison_result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_comparison_csv(comparison_result["methods"], output_csv)

    print(
        f"{'method':<20} {'elapsed s':>10} {'peak MB':>9} "
        f"{'bad rows':>9} {'max diff':>10} {'mismatch':>9}"
    )
    print("-" * 72)
    for item in comparison_result["methods"]:
        print(
            f"{item['label']:<20} {item['elapsed_seconds']:>10.3f} "
            f"{item['peak_rss_mb']:>9.2f} "
            f"{item['unconvertible_rows']:>9,} "
            f"{item['max_abs_group_difference'] or 0.0:>10.6f} "
            f"{item['rounded_group_mismatches']:>9}"
        )

    print()
    print(
        "Bütün sətir sayları eyni:          "
        f"{comparison_result['all_row_counts_equal']}"
    )
    print(
        "Bütün səhv sətir sayları eyni:     "
        f"{comparison_result['all_bad_row_counts_equal']}"
    )
    print(
        "Bütün ümumi məbləğlər eyni:        "
        f"{comparison_result['all_grand_totals_equal']}"
    )
    print(
        "Bütün qruplar (2 onluq) eyni:      "
        f"{comparison_result['all_groups_equal_rounded']}"
    )
    print()
    print(f"JSON: {output_json}")
    print(f"CSV:  {output_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
