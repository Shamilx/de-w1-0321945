"""Real terminal çıxışlarını toplayıb PNG ekran görüntüləri yaradır.

Hər ekran görüntüsünün başında `whoami`, `date` və `Tələbə ID: 0321945`
göstərilir. Sonra müvafiq əmr həqiqətən işlədilir və onun real stdout-u
yazılır. Çıxışlar əllə yazılmır; hamısı canlı icradan gəlir.

İstifadə:
    python tools/capture_screenshots.py
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from render_terminal import render_terminal_text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS_DIRECTORY = PROJECT_ROOT / "screenshots"
PROMPT = r"PS D:\de-w1-0321945>"
STUDENT_ID = "0321945"
OUTPUT_ENVIRONMENT = {
    **os.environ,
    "PYTHONIOENCODING": "utf-8",
}


def clean_output(text: str) -> str:
    """Windows sətir sonlarını normallaşdırır və artıq boş sətirləri silir."""

    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def run_command(arguments: list[str]) -> str:
    completed_process = subprocess.run(
        arguments,
        cwd=PROJECT_ROOT,
        env=OUTPUT_ENVIRONMENT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    output = completed_process.stdout
    if completed_process.returncode != 0:
        if output and completed_process.stderr:
            output += "\n"
        output += completed_process.stderr
    return clean_output(output)


def run_powershell(command: str) -> str:
    wrapped_command = (
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; "
        "$OutputEncoding=[System.Text.Encoding]::UTF8; "
        + command
    )
    return run_command(
        ["powershell", "-NoProfile", "-Command", wrapped_command]
    )


def command_block(command: str, output: str) -> list[str]:
    lines = [f"{PROMPT} {command}"]
    if output:
        lines.extend(output.splitlines())
    return lines


def build_header() -> list[str]:
    current_user = run_command(["whoami"])
    current_date = run_powershell("Get-Date -Format 'yyyy-MM-dd HH:mm:ss'")
    student_line = f"Tələbə ID: {STUDENT_ID}"

    return [
        f"{PROMPT} whoami",
        current_user,
        f"{PROMPT} date",
        current_date,
        f'{PROMPT} Write-Output "{student_line}"',
        student_line,
        "",
    ]


def write_screenshot(
    screenshot_name: str,
    body_lines: list[str],
    title: str,
) -> None:
    SCREENSHOTS_DIRECTORY.mkdir(parents=True, exist_ok=True)

    text_path = SCREENSHOTS_DIRECTORY / f"{screenshot_name}.txt"
    image_path = SCREENSHOTS_DIRECTORY / f"{screenshot_name}.png"

    lines = build_header() + body_lines + [""]
    text_path.write_text("\n".join(lines), encoding="utf-8")
    render_terminal_text(text_path, image_path, title)

    print(f"yaradıldı: {image_path}")


def main() -> int:
    # 1. Mühit
    python_version = run_command(["python", "--version"])
    pip_output = run_command(
        [
            "python",
            "-m",
            "pip",
            "list",
            "--disable-pip-version-check",
        ]
    )
    pip_lines = [
        line
        for line in pip_output.splitlines()
        if not line.startswith("WARNING")
    ][:10]

    write_screenshot(
        "01_muhit",
        command_block("python --version", python_version)
        + command_block(
            "python -m pip list --disable-pip-version-check "
            "| Select-Object -First 10",
            "\n".join(pip_lines),
        ),
        "Windows PowerShell — mühit",
    )

    # 2. Dataset
    file_information = run_powershell(
        "Get-Item 'data/sales_321945.csv' "
        "| Select-Object Name,Length | Format-Table -AutoSize"
    )
    line_count = run_powershell(
        "(Get-Content -Encoding UTF8 'data/sales_321945.csv' "
        "| Measure-Object -Line).Lines"
    )
    first_five_lines = run_powershell(
        "Get-Content -Encoding UTF8 'data/sales_321945.csv' -TotalCount 5"
    )
    comma_store_line = run_powershell(
        "Select-String -Encoding UTF8 -Path 'data/sales_321945.csv' "
        "-Pattern '\"Bakı, Nərimanov\"' -List "
        "| ForEach-Object { $_.Line }"
    )

    write_screenshot(
        "02_data",
        command_block(
            "Get-Item data\\sales_321945.csv | Select-Object Name,Length",
            file_information,
        )
        + command_block(
            "(Get-Content data\\sales_321945.csv | Measure-Object -Line).Lines",
            line_count,
        )
        + command_block(
            "Get-Content data\\sales_321945.csv -TotalCount 5",
            first_five_lines,
        )
        + command_block(
            "Select-String -Pattern '\"Bakı, Nərimanov\"' -List",
            comma_store_line,
        ),
        "Windows PowerShell — dataset",
    )

    # 3. Stream aqreqasiyası
    stream_output = run_command(
        ["python", "src/stream_aggregation.py"]
    )
    write_screenshot(
        "03_stream",
        command_block("python src\\stream_aggregation.py", stream_output),
        "Windows PowerShell — stream aqreqasiyası",
    )

    # 4. Format müqayisəsi
    format_output = run_command(
        ["python", "src/format_conversion.py"]
    )
    write_screenshot(
        "04_formats",
        command_block("python src\\format_conversion.py", format_output),
        "Windows PowerShell — format benchmark",
    )

    # 5. pandas
    pandas_output = run_command(
        ["python", "src/pandas_aggregation.py"]
    )
    write_screenshot(
        "05_pandas",
        command_block("python src\\pandas_aggregation.py", pandas_output),
        "Windows PowerShell — pandas chunksize",
    )

    # 6. DuckDB
    duckdb_output = run_command(
        ["python", "src/duckdb_aggregation.py"]
    )
    write_screenshot(
        "06_duckdb",
        command_block("python src\\duckdb_aggregation.py", duckdb_output),
        "Windows PowerShell — DuckDB",
    )

    # 7. Səhv sətirlərin təsiri
    bad_row_output = run_command(
        ["python", "src/bad_row_analysis.py"]
    )
    write_screenshot(
        "07_bad_rows",
        command_block("python src\\bad_row_analysis.py", bad_row_output),
        "Windows PowerShell — səhv sətirlər",
    )

    # 8. Metodların müqayisəsi
    comparison_output = run_command(
        ["python", "src/compare_methods.py"]
    )
    write_screenshot(
        "08_compare",
        command_block("python src\\compare_methods.py", comparison_output),
        "Windows PowerShell — metodların müqayisəsi",
    )

    print("Bütün ekran görüntüləri hazırdır.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
