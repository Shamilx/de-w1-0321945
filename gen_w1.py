"""Fərdi dataset generatoru.

Bu fayl müəllimin verdyi generatorun oxunaqlı versiyasıdır. Davranış eyni
qalmalıdır: eyni student_id eyni sətirləri, eyni sıra ilə və eyni formatda
yaratmalıdır. Buna görə təsadüfi ədəd generatoruna edilən çağırışların sırası
dəyişdirilmir.

İstifadə:
    python gen_w1.py 0321945

Nəticə:
    data/sales_321945.csv
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT_DIRECTORY = PROJECT_ROOT / "data"

# Generatorun seçdiyi kateqoriyalar. Siyahının sırası vacibdir, çünki
# random.sample nəticəni bu sıraya əsasən qaytarır.
ALL_CATEGORIES = [
    "kitab",
    "elektronika",
    "geyim",
    "ərzaq",
    "oyuncaq",
    "idman",
    "kosmetika",
    "mebel",
    "aptek",
    "avto",
]

# Mağazalardan biri vergül saxlayır. CSV-də bu dəyər dırnaq içində yazılır;
# məhz bu sətirlər RFC 4180 davranışını yoxlamaq üçün lazımdır.
ALL_STORES = ["Bakı, Nərimanov", "Gəncə", "Sumqayıt", "Şəki"]

HEADER = ["id", "category", "store", "amount", "sold_at"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "student_id",
        help="Tələbə ID-si, məsələn 0321945. int()-ə verildiyi üçün başdakı sıfırlar itir.",
    )
    parser.add_argument(
        "--output-directory",
        type=Path,
        default=DEFAULT_OUTPUT_DIRECTORY,
        help="CSV faylının yazılacağı qovluq (default: data/).",
    )
    return parser


def generate_dataset(student_id_text: str, output_directory: Path) -> Path:
    """Verilən tələbə ID-si üçün dataset yaradır və faylın yolunu qaytarır."""

    # Müəllimin generatorunda `int(sys.argv[1])` yazılıb. Buna görə "0321945"
    # dəyəri 321945 kimi işlənir və fayl adı da sales_321945.csv olur.
    student_id_number = int(student_id_text)
    random_generator = random.Random(student_id_number)

    # Sətir sayı tələbə ID-sindən deterministik şəkildə alınır.
    row_count = 800_000 + (student_id_number * 7919) % 400_000

    # 10 kateqoriyadan 6-sı seçilir. `sample` təsadüfi ardıcıllığı dəyişdiyi
    # üçün bu çağırış mütləq digər təsadüfi çağırışlardan əvvəl olmalıdır.
    selected_categories = random_generator.sample(ALL_CATEGORIES, 6)

    output_directory.mkdir(parents=True, exist_ok=True)
    output_file = output_directory / f"sales_{student_id_number}.csv"

    # newline="" Windows-da csv.writer-ın öz \r\n sətir sonluğunu yazmasına
    # imkan verir; əks halda hər sətirdə ikiqat sətir sonluğu yaranır.
    with output_file.open("w", encoding="utf-8", newline="") as csv_file:
        csv_writer = csv.writer(csv_file)
        csv_writer.writerow(HEADER)

        for row_number in range(1, row_count + 1):
            category = random_generator.choice(selected_categories)
            amount_value = round(random_generator.lognormvariate(3, 1), 2)

            # Sətirlərin təxminən 0.3%-də onluq ayırıcı vergüllə yazılır.
            # Bu, real dünyada rast gəlinən "locale" probleminin kiçik modelidir.
            if random_generator.random() < 0.003:
                amount_field = f"{amount_value}".replace(".", ",")
            else:
                amount_field = amount_value

            store = random_generator.choice(ALL_STORES)
            sale_date = (
                f"2026-{random_generator.randint(1, 11):02d}-"
                f"{random_generator.randint(1, 28):02d}"
            )

            csv_writer.writerow(
                [row_number, category, store, amount_field, sale_date]
            )

    print(f"{output_file.name}: {row_count} sətir yaradıldı")
    print(f"Fayl: {output_file}")
    return output_file


def main() -> int:
    parser = build_parser()
    arguments = parser.parse_args()
    generate_dataset(arguments.student_id, arguments.output_directory)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
