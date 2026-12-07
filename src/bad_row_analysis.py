"""Vergüllü onluq kəsr sətirlərinin nəticəyə təsirini ölçür.

Sual: əgər `float(amount)` uğursuz olan sətirləri sadəcə atsaydıq, nəticə nə
qədər dəyişərdi? Bu skript həmin fərqi həm ümumi məbləğ, həm də hər
category × store qrupu üzrə hesablayır.

Eyni zamanda iki CSV xüsusiyyətini sayır:
- `store` dəyəri vergül saxlayan sətirlər (məs. "Bakı, Nərimanov") — CSV-də
  bu dəyər dırnaq içində yazılır.
- `amount` dəyəri vergül saxlayan sətirlər (məs. "7,25") — bunlar da dırnaq
  içində yazılır və `float()` üçün problem yaradır.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from config import DATA_FILE, EXPECTED_HEADER, RESULTS_DIRECTORY


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DATA_FILE)
    parser.add_argument(
        "--out-json",
        type=Path,
        default=RESULTS_DIRECTORY / "bad_row_analysis.json",
    )
    return parser


def find_raw_example_with_comma_store(csv_path: Path) -> str | None:
    """Vergüllü store dəyəri olan ilk xam CSV sətrini qaytarır.

    Bu, dırnaqlamağın necə göründüyünü göstərmək üçündür. `csv.reader`
    dırnaqları gizlətdiyi üçün xam mətni ayrıca oxuyuruq.
    """

    with csv_path.open("r", encoding="utf-8", newline="") as input_file:
        next(input_file, None)
        for raw_line in input_file:
            if '"Bakı, Nərimanov"' in raw_line:
                return raw_line.rstrip("\r\n")
    return None


def analyze_bad_rows(csv_path: Path) -> dict:
    row_count = 0
    bad_row_count = 0
    bad_amount_sum = 0.0
    total_corrected = 0.0
    total_if_dropped = 0.0
    quoted_comma_store_rows = 0
    quoted_comma_amount_rows = 0

    corrected_by_group: dict[tuple[str, str], float] = defaultdict(float)
    dropped_by_group: dict[tuple[str, str], float] = defaultdict(float)
    examples: list[dict] = []

    with csv_path.open("r", encoding="utf-8", newline="") as input_file:
        csv_reader = csv.reader(input_file)
        header = next(csv_reader, None)
        if header != EXPECTED_HEADER:
            raise ValueError(f"Gözlənilməyən başlıq: {header!r}")

        for fields in csv_reader:
            row_count += 1

            category = fields[1]
            store = fields[2]
            amount_text = fields[3]
            group_key = (category, store)

            # CSV-də vergül saxlayan dəyərlər mütləq dırnaq içində olur.
            # Ona görə dəyərdə vergülün olması "dırnaqlanmış sətir" deməkdir.
            if "," in store:
                quoted_comma_store_rows += 1
            if "," in amount_text:
                quoted_comma_amount_rows += 1

            try:
                amount_value = float(amount_text)
                total_if_dropped += amount_value
                dropped_by_group[group_key] += amount_value
            except ValueError:
                # Yalnız vergüllü onluq kəsr bu xətanı verir; düzəldib davam edirik.
                bad_row_count += 1
                amount_value = float(amount_text.replace(",", "."))
                bad_amount_sum += amount_value

                if len(examples) < 5:
                    examples.append(
                        {
                            "id": fields[0],
                            "category": category,
                            "store": store,
                            "amount": amount_text,
                            "sold_at": fields[4],
                        }
                    )

            total_corrected += amount_value
            corrected_by_group[group_key] += amount_value

    group_differences = {
        f"{category} | {store}": round(
            corrected_by_group[(category, store)]
            - dropped_by_group[(category, store)],
            2,
        )
        for category, store in corrected_by_group
    }
    max_group_key, max_group_difference = max(
        group_differences.items(),
        key=lambda item: item[1],
    )

    difference = total_corrected - total_if_dropped

    return {
        "csv": str(csv_path),
        "row_count": row_count,
        "bad_row_count": bad_row_count,
        "bad_rows_percentage": round(bad_row_count / row_count * 100, 4),
        "bad_amount_sum": round(bad_amount_sum, 2),
        "bad_amount_average": (
            round(bad_amount_sum / bad_row_count, 2) if bad_row_count else 0.0
        ),
        "total_corrected": round(total_corrected, 2),
        "total_if_dropped": round(total_if_dropped, 2),
        "difference": round(difference, 2),
        "difference_percentage": round(
            difference / total_corrected * 100,
            4,
        ),
        "max_group_difference": {
            "group": max_group_key,
            "difference": max_group_difference,
        },
        "group_differences": group_differences,
        "quoted_comma_store_rows": quoted_comma_store_rows,
        "quoted_comma_amount_rows": quoted_comma_amount_rows,
        "raw_example_with_comma_store": find_raw_example_with_comma_store(
            csv_path
        ),
        "examples": examples,
    }


def main() -> int:
    arguments = build_parser().parse_args()

    if not arguments.csv.exists():
        raise SystemExit(
            f"CSV tapılmadı: {arguments.csv}. Əvvəlcə `python gen_w1.py 0321945` işlədin."
        )

    analysis_result = analyze_bad_rows(arguments.csv)

    arguments.out_json.parent.mkdir(parents=True, exist_ok=True)
    arguments.out_json.write_text(
        json.dumps(analysis_result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"CSV: {arguments.csv}")
    print(f"Sətir sayı:                     {analysis_result['row_count']:,}")
    print(
        "Ədədə çevrilməyən sətir:        "
        f"{analysis_result['bad_row_count']:,} "
        f"({analysis_result['bad_rows_percentage']:.4f}%)"
    )
    print(
        "Onların düzgün cəmi:            "
        f"{analysis_result['bad_amount_sum']:,.2f}"
    )
    print(
        "Orta səhv sətir məbləği:        "
        f"{analysis_result['bad_amount_average']:,.2f}"
    )
    print(
        "Düzgün ümumi məbləğ:            "
        f"{analysis_result['total_corrected']:,.2f}"
    )
    print(
        "Səhv sətirlər atılsa:           "
        f"{analysis_result['total_if_dropped']:,.2f}"
    )
    print(
        "Fərq:                           "
        f"{analysis_result['difference']:,.2f} "
        f"({analysis_result['difference_percentage']:.4f}%)"
    )
    print(
        "Ən böyük qrup fərqi:            "
        f"{analysis_result['max_group_difference']['group']}: "
        f"{analysis_result['max_group_difference']['difference']:,.2f}"
    )
    print(
        "Vergüllü store sətri:           "
        f"{analysis_result['quoted_comma_store_rows']:,}"
    )
    print(
        "Vergüllü amount sətri:          "
        f"{analysis_result['quoted_comma_amount_rows']:,}"
    )
    print()
    print("Xam CSV nümunəsi (store dırnaq içində):")
    print(f"  {analysis_result['raw_example_with_comma_store']}")
    print()
    print("Səhv sətir nümunələri:")
    for example in analysis_result["examples"]:
        print(
            f"  id={example['id']}, amount='{example['amount']}', "
            f"store='{example['store']}'"
        )
    print()
    print(f"JSON: {arguments.out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
