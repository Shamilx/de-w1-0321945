"""Layihənin ortaq yolları və sabitləri.

Bütün skriptlər fayl yollarını buradan götürür. Beləliklə bir yerdə dəyişiklik
etmək kifayətdir və skriptlərin içində təkrarlanan yollar qalmır.
"""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIRECTORY = PROJECT_ROOT / "data"
OUTPUT_DIRECTORY = PROJECT_ROOT / "outputs"
RESULTS_DIRECTORY = PROJECT_ROOT / "results"
SCREENSHOTS_DIRECTORY = PROJECT_ROOT / "screenshots"

STUDENT_ID = "0321945"

# Generator `int()` işlətdiyi üçün "0321945" → 321945 olur.
STUDENT_ID_NUMBER = int(STUDENT_ID)

DATA_FILE = DATA_DIRECTORY / f"sales_{STUDENT_ID_NUMBER}.csv"

JSON_LINES_FILE = OUTPUT_DIRECTORY / "sales.jsonl"
PARQUET_SNAPPY_FILE = OUTPUT_DIRECTORY / "sales_snappy.parquet"
PARQUET_ZSTD_FILE = OUTPUT_DIRECTORY / "sales_zstd.parquet"

EXPECTED_HEADER = ["id", "category", "store", "amount", "sold_at"]

# Ölçmələrdə istifadə olunan sabitlər.
PANDAS_CHUNK_SIZE = 200_000
PARQUET_ROW_GROUP_SIZE = 250_000
BENCHMARK_REPEATS = 3
BENCHMARK_WARMUP = 1
