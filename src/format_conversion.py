"""CSV-ni JSON Lines və Parquet (snappy/zstd) formatlarına çevirir və ölçür.

Ölçmə qaydası:
- Hər yazma/oxuma əməliyyatı üçün 1 istiləşmə + 3 ölçmə keçidi.
- Cədvəldə 3 keçidin ortası və standart sapması verilir.
- Fayl ölçüsü MB = 10^6 bayt ilə hesablanır (disk istehsalçılarının qəbul etdiyi tərif).

Nə üçün həm "tam oxu", həm də "yalnız amount" ölçülür? Çünki sütunlu formatın
əsas üstünlüyü ondan ibarətdir ki, lazım olmayan sütunları oxumamaq olar.
Parquet-də `columns=["amount"]` yalnız bir sütunu gətirir.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import time
from pathlib import Path
from typing import Callable

import pyarrow as pa
import pyarrow.compute as arrow_compute
import pyarrow.csv as arrow_csv
import pyarrow.parquet as arrow_parquet

from config import (
    BENCHMARK_REPEATS,
    BENCHMARK_WARMUP,
    DATA_FILE,
    JSON_LINES_FILE,
    OUTPUT_DIRECTORY,
    PARQUET_ROW_GROUP_SIZE,
    PARQUET_SNAPPY_FILE,
    PARQUET_ZSTD_FILE,
    RESULTS_DIRECTORY,
)

# Bütün sütunları əvvəlcə mətn kimi oxuyuruq. `amount` üçün bu xüsusilə
# vacibdir: həm "12.34", həm də "12,34" dəyəri gələ bilər.
PYARROW_COLUMN_TYPES = {
    "id": pa.int64(),
    "category": pa.string(),
    "store": pa.string(),
    "amount": pa.string(),
    "sold_at": pa.string(),
}

FORMAT_KEYS = ["csv", "jsonl", "parquet_snappy", "parquet_zstd"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DATA_FILE)
    parser.add_argument("--repeats", type=int, default=BENCHMARK_REPEATS)
    parser.add_argument(
        "--benchmark-json",
        type=Path,
        default=RESULTS_DIRECTORY / "format_benchmark.json",
    )
    parser.add_argument(
        "--benchmark-csv",
        type=Path,
        default=RESULTS_DIRECTORY / "format_benchmark.csv",
    )
    return parser


def parse_amount_text(amount_text: str) -> float:
    """CSV-dəki mətn məbləği həm nöqtə, həm də vergüllə qəbul edir."""

    return float(amount_text.replace(",", "."))


def read_csv_as_table(csv_path: Path) -> pa.Table:
    """CSV-ni PyArrow cədvəlinə oxuyur; bütün sütunlar əvvəlcə mətn qalır."""

    convert_options = arrow_csv.ConvertOptions(
        column_types=PYARROW_COLUMN_TYPES,
        strings_can_be_null=False,
    )
    read_options = arrow_csv.ReadOptions(use_threads=True)
    return arrow_csv.read_csv(
        str(csv_path),
        read_options=read_options,
        convert_options=convert_options,
    )


def normalize_table(table: pa.Table) -> pa.Table:
    """`amount` sütununu float64, `sold_at` sütununu date32 edir.

    Vergüllü onluq kəsrlər `replace_substring` ilə nöqtəyə çevrilir. Bu,
    Python-da sətir-sətir `replace` etməkdən daha sürətlidir, çünki əməliyyat
    PyArrow-un C++ qatında aparılır.
    """

    amount_index = table.schema.get_field_index("amount")
    amount_column = arrow_compute.replace_substring(
        table["amount"],
        pattern=",",
        replacement=".",
    )
    amount_column = arrow_compute.cast(amount_column, pa.float64())
    table = table.set_column(amount_index, "amount", amount_column)

    date_index = table.schema.get_field_index("sold_at")
    date_column = arrow_compute.strptime(
        table["sold_at"],
        format="%Y-%m-%d",
        unit="s",
    )
    date_column = arrow_compute.cast(date_column, pa.date32())
    table = table.set_column(date_index, "sold_at", date_column)

    return table


def convert_csv_to_json_lines(csv_path: Path, output_path: Path) -> None:
    """Hər CSV sətrini bir JSON obyekti kimi yazır (JSON Lines)."""

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with csv_path.open("r", encoding="utf-8", newline="") as input_file:
        csv_reader = csv.reader(input_file)
        header = next(csv_reader, None)
        if header != ["id", "category", "store", "amount", "sold_at"]:
            raise ValueError(f"Gözlənilməyən başlıq: {header!r}")

        with output_path.open("w", encoding="utf-8", newline="\n") as output_file:
            for fields in csv_reader:
                record = {
                    "id": int(fields[0]),
                    "category": fields[1],
                    "store": fields[2],
                    "amount": parse_amount_text(fields[3]),
                    "sold_at": fields[4],
                }
                output_file.write(
                    json.dumps(record, ensure_ascii=False, separators=(",", ":"))
                )
                output_file.write("\n")


def convert_csv_to_parquet(
    csv_path: Path,
    output_path: Path,
    compression: str,
) -> None:
    """CSV-ni Parquet-ə çevirir; sütun tipləri normallaşdırılır."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    table = normalize_table(read_csv_as_table(csv_path))
    arrow_parquet.write_table(
        table,
        output_path,
        compression=compression,
        row_group_size=PARQUET_ROW_GROUP_SIZE,
    )


def read_csv_baseline(csv_path: Path, *, amount_only: bool) -> tuple[int, float]:
    """Müqayisə üçün CSV-ni Python-un öz csv modulu ilə oxuyur."""

    row_count = 0
    total_amount = 0.0

    with csv_path.open("r", encoding="utf-8", newline="") as input_file:
        csv_reader = csv.reader(input_file)
        next(csv_reader, None)
        for fields in csv_reader:
            row_count += 1
            total_amount += parse_amount_text(fields[3])
            if not amount_only:
                # Tam oxunuşu simulyasiya etmək üçün digər sütunlara toxunuruq.
                _ = fields[0], fields[1], fields[2], fields[4]

    return row_count, total_amount


def read_json_lines(path: Path, *, amount_only: bool) -> tuple[int, float]:
    """JSON Lines faylını sətir-sətir oxuyur."""

    row_count = 0
    total_amount = 0.0

    with path.open("r", encoding="utf-8") as input_file:
        for line in input_file:
            record = json.loads(line)
            row_count += 1
            total_amount += record["amount"]
            if not amount_only:
                _ = (
                    record["id"],
                    record["category"],
                    record["store"],
                    record["sold_at"],
                )

    return row_count, total_amount


def read_parquet(path: Path, *, amount_only: bool) -> tuple[int, float]:
    """Parquet oxuyur. `amount_only` olduqda yalnız bir sütun gətirilir."""

    table = arrow_parquet.read_table(
        path,
        columns=["amount"] if amount_only else None,
    )
    total_amount = arrow_compute.sum(table["amount"]).as_py()
    return table.num_rows, float(total_amount)


def measure_operation(
    operation: Callable[[], object],
    *,
    repeats: int,
    warmup: int,
) -> dict:
    """Bir əməliyyatı istiləşmə + ölçmə keçidləri ilə işlədir.

    İstiləşmə keçidi fayl keşini və PyArrow-un daxili buferlərini qızdırır;
    ona görə ilk keçidin soyuq effekti ölçməyə düşmür.
    """

    for _ in range(warmup):
        operation()

    durations: list[float] = []
    for _ in range(repeats):
        started_at = time.perf_counter()
        operation()
        durations.append(time.perf_counter() - started_at)

    standard_deviation = (
        statistics.stdev(durations) if len(durations) > 1 else 0.0
    )
    return {
        "mean_seconds": round(statistics.mean(durations), 4),
        "stdev_seconds": round(standard_deviation, 4),
        "runs_seconds": [round(duration, 4) for duration in durations],
    }


def measure_write(
    operation: Callable[[], None],
    output_path: Path,
    *,
    repeats: int,
    warmup: int,
) -> dict:
    """Yazma əməliyyatını ölçür; hər keçiddən əvvəl köhnə faylı silir."""

    def write_once() -> None:
        output_path.unlink(missing_ok=True)
        operation()

    return measure_operation(
        write_once,
        repeats=repeats,
        warmup=warmup,
    )


def file_size_mb(path: Path) -> float:
    return round(path.stat().st_size / 1_000_000, 2)


def collect_parquet_metadata(path: Path) -> dict:
    """Parquet faylının metadata-sını, o cümlədən hər row group-un statistikasını yığır.

    Bu, "sütunlu format niyə sürətlidir?" sualına konkret sübutdur: minimum və
    maksimum dəyərlər row group səviyyəsində saxlanılır və lazımsız qruplar
    oxunmadan kənarlaşdırıla bilər.
    """

    parquet_file = arrow_parquet.ParquetFile(path)
    metadata = parquet_file.metadata
    amount_column_index = metadata.schema.names.index("amount")

    row_group_details = []
    for row_group_index in range(metadata.num_row_groups):
        row_group = metadata.row_group(row_group_index)
        amount_column = row_group.column(amount_column_index)
        amount_statistics = amount_column.statistics

        row_group_details.append(
            {
                "row_group": row_group_index,
                "row_count": row_group.num_rows,
                "compression": amount_column.compression,
                "amount_min": (
                    amount_statistics.min if amount_statistics else None
                ),
                "amount_max": (
                    amount_statistics.max if amount_statistics else None
                ),
            }
        )

    return {
        "file": str(path),
        "size_mb": file_size_mb(path),
        "row_count": metadata.num_rows,
        "row_group_count": metadata.num_row_groups,
        "created_by": metadata.created_by,
        "serialized_size_bytes": metadata.serialized_size,
        "amount_statistics_per_row_group": row_group_details,
    }


def format_write_summary(write_measurement: dict | None) -> dict | None:
    if write_measurement is None:
        return None
    return {
        "mean_seconds": write_measurement["mean_seconds"],
        "stdev_seconds": write_measurement["stdev_seconds"],
        "runs_seconds": write_measurement["runs_seconds"],
    }


def main() -> int:
    arguments = build_parser().parse_args()

    if not arguments.csv.exists():
        raise SystemExit(
            f"CSV tapılmadı: {arguments.csv}. Əvvəlcə `python gen_w1.py 0321945` işlədin."
        )

    OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)
    RESULTS_DIRECTORY.mkdir(parents=True, exist_ok=True)

    print(f"CSV: {arguments.csv} ({file_size_mb(arguments.csv):.2f} MB)")
    print(f"Ölçmə: {BENCHMARK_WARMUP} istiləşmə + {arguments.repeats} keçid")
    print()

    print("JSON Lines yazılır...")
    json_lines_write = measure_write(
        lambda: convert_csv_to_json_lines(arguments.csv, JSON_LINES_FILE),
        JSON_LINES_FILE,
        repeats=arguments.repeats,
        warmup=BENCHMARK_WARMUP,
    )
    print(f"  orta: {json_lines_write['mean_seconds']:.3f} s")

    print("Parquet (snappy) yazılır...")
    snappy_write = measure_write(
        lambda: convert_csv_to_parquet(
            arguments.csv,
            PARQUET_SNAPPY_FILE,
            "snappy",
        ),
        PARQUET_SNAPPY_FILE,
        repeats=arguments.repeats,
        warmup=BENCHMARK_WARMUP,
    )
    print(f"  orta: {snappy_write['mean_seconds']:.3f} s")

    print("Parquet (zstd) yazılır...")
    zstd_write = measure_write(
        lambda: convert_csv_to_parquet(
            arguments.csv,
            PARQUET_ZSTD_FILE,
            "zstd",
        ),
        PARQUET_ZSTD_FILE,
        repeats=arguments.repeats,
        warmup=BENCHMARK_WARMUP,
    )
    print(f"  orta: {zstd_write['mean_seconds']:.3f} s")

    print()
    print("Oxuma vaxtları ölçülür...")

    csv_full_read = measure_operation(
        lambda: read_csv_baseline(arguments.csv, amount_only=False),
        repeats=arguments.repeats,
        warmup=BENCHMARK_WARMUP,
    )
    csv_amount_read = measure_operation(
        lambda: read_csv_baseline(arguments.csv, amount_only=True),
        repeats=arguments.repeats,
        warmup=BENCHMARK_WARMUP,
    )
    json_lines_full_read = measure_operation(
        lambda: read_json_lines(JSON_LINES_FILE, amount_only=False),
        repeats=arguments.repeats,
        warmup=BENCHMARK_WARMUP,
    )
    json_lines_amount_read = measure_operation(
        lambda: read_json_lines(JSON_LINES_FILE, amount_only=True),
        repeats=arguments.repeats,
        warmup=BENCHMARK_WARMUP,
    )
    snappy_full_read = measure_operation(
        lambda: read_parquet(PARQUET_SNAPPY_FILE, amount_only=False),
        repeats=arguments.repeats,
        warmup=BENCHMARK_WARMUP,
    )
    snappy_amount_read = measure_operation(
        lambda: read_parquet(PARQUET_SNAPPY_FILE, amount_only=True),
        repeats=arguments.repeats,
        warmup=BENCHMARK_WARMUP,
    )
    zstd_full_read = measure_operation(
        lambda: read_parquet(PARQUET_ZSTD_FILE, amount_only=False),
        repeats=arguments.repeats,
        warmup=BENCHMARK_WARMUP,
    )
    zstd_amount_read = measure_operation(
        lambda: read_parquet(PARQUET_ZSTD_FILE, amount_only=True),
        repeats=arguments.repeats,
        warmup=BENCHMARK_WARMUP,
    )

    # Ümumi məbləği hər formatdan ayrıca oxuyub yoxlayırıq. Beləliklə
    # çevrilmənin dəyərləri itirmədiyinə əmin oluruq.
    csv_row_count, csv_total = read_csv_baseline(arguments.csv, amount_only=False)
    json_lines_row_count, json_lines_total = read_json_lines(
        JSON_LINES_FILE, amount_only=False
    )
    snappy_row_count, snappy_total = read_parquet(
        PARQUET_SNAPPY_FILE, amount_only=False
    )
    zstd_row_count, zstd_total = read_parquet(
        PARQUET_ZSTD_FILE, amount_only=False
    )

    formats = {
        "csv": {
            "label": "CSV",
            "size_mb": file_size_mb(arguments.csv),
            "write": None,
            "full_read": csv_full_read,
            "amount_read": csv_amount_read,
            "row_count": csv_row_count,
            "total_amount": round(csv_total, 2),
        },
        "jsonl": {
            "label": "JSON Lines",
            "size_mb": file_size_mb(JSON_LINES_FILE),
            "write": format_write_summary(json_lines_write),
            "full_read": json_lines_full_read,
            "amount_read": json_lines_amount_read,
            "row_count": json_lines_row_count,
            "total_amount": round(json_lines_total, 2),
        },
        "parquet_snappy": {
            "label": "Parquet (snappy)",
            "size_mb": file_size_mb(PARQUET_SNAPPY_FILE),
            "write": format_write_summary(snappy_write),
            "full_read": snappy_full_read,
            "amount_read": snappy_amount_read,
            "row_count": snappy_row_count,
            "total_amount": round(snappy_total, 2),
        },
        "parquet_zstd": {
            "label": "Parquet (zstd)",
            "size_mb": file_size_mb(PARQUET_ZSTD_FILE),
            "write": format_write_summary(zstd_write),
            "full_read": zstd_full_read,
            "amount_read": zstd_amount_read,
            "row_count": zstd_row_count,
            "total_amount": round(zstd_total, 2),
        },
    }

    rounded_totals = {
        format_key: formats[format_key]["total_amount"]
        for format_key in FORMAT_KEYS
    }
    totals_match = len(set(rounded_totals.values())) == 1

    benchmark_result = {
        "csv_path": str(arguments.csv),
        "row_count": csv_row_count,
        "repeats": arguments.repeats,
        "warmup": BENCHMARK_WARMUP,
        "size_definition": "MB = 10^6 bayt",
        "formats": formats,
        "total_amount_check": {
            "rounded_totals": rounded_totals,
            "all_equal": totals_match,
        },
        "parquet_metadata": {
            "snappy": collect_parquet_metadata(PARQUET_SNAPPY_FILE),
            "zstd": collect_parquet_metadata(PARQUET_ZSTD_FILE),
        },
    }

    arguments.benchmark_json.parent.mkdir(parents=True, exist_ok=True)
    arguments.benchmark_json.write_text(
        json.dumps(benchmark_result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    with arguments.benchmark_csv.open(
        "w", encoding="utf-8", newline=""
    ) as output_file:
        csv_writer = csv.writer(output_file)
        csv_writer.writerow(
            [
                "format",
                "size_mb",
                "write_mean_seconds",
                "write_stdev_seconds",
                "full_read_mean_seconds",
                "full_read_stdev_seconds",
                "amount_read_mean_seconds",
                "amount_read_stdev_seconds",
                "row_count",
                "total_amount",
            ]
        )
        for format_key in FORMAT_KEYS:
            item = formats[format_key]
            write_summary = item["write"] or {}
            csv_writer.writerow(
                [
                    item["label"],
                    item["size_mb"],
                    write_summary.get("mean_seconds", ""),
                    write_summary.get("stdev_seconds", ""),
                    item["full_read"]["mean_seconds"],
                    item["full_read"]["stdev_seconds"],
                    item["amount_read"]["mean_seconds"],
                    item["amount_read"]["stdev_seconds"],
                    item["row_count"],
                    item["total_amount"],
                ]
            )

    print()
    print(
        f"{'format':<20} {'size MB':>9} {'write s':>9} "
        f"{'full s':>9} {'amount s':>10}"
    )
    print("-" * 62)
    for format_key in FORMAT_KEYS:
        item = formats[format_key]
        write_value = (
            f"{item['write']['mean_seconds']:.3f}"
            if item["write"] is not None
            else "-"
        )
        print(
            f"{item['label']:<20} {item['size_mb']:>9.2f} {write_value:>9} "
            f"{item['full_read']['mean_seconds']:>9.3f} "
            f"{item['amount_read']['mean_seconds']:>10.3f}"
        )

    print()
    print("Ümumi məbləğ yoxlaması:")
    for format_key in FORMAT_KEYS:
        item = formats[format_key]
        print(
            f"  {item['label']:<20} {item['total_amount']:>18,.2f} "
            f"({item['row_count']:,} sətir)"
        )
    print(f"  Bütün yuvarlaqlaşdırılmış cəmlər eynidir: {totals_match}")

    print()
    print("Parquet metadata (row group səviyyəsində):")
    for compression_name, metadata in benchmark_result["parquet_metadata"].items():
        print(
            f"  {compression_name}: {metadata['row_group_count']} row group, "
            f"{metadata['row_count']:,} sətir, {metadata['size_mb']:.2f} MB"
        )
        first_row_group = metadata["amount_statistics_per_row_group"][0]
        print(
            f"    ilk row group: amount min={first_row_group['amount_min']}, "
            f"max={first_row_group['amount_max']}, "
            f"compression={first_row_group['compression']}"
        )

    print()
    print(f"JSON: {arguments.benchmark_json}")
    print(f"CSV:  {arguments.benchmark_csv}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
