"""scripts/compare reports one case and keeps going. Java is a stand-in command, not the product."""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
from pathlib import Path

from verifier import run_case

ROOT = Path(__file__).resolve().parents[2]
COMPARE = ROOT / "scripts" / "compare"
HEADER = (
    "effective_date,effective_time,settlement_date,account_id,account_type,"
    "activity_type,activity_sub_type,description,direction,symbol,name,currency,"
    "quantity,unit_price,commission,net_cash_amount"
)


def write_interest(case: Path, cash: str) -> None:
    fields = [""] * len(HEADER.split(","))
    fields[0] = "2026-06-01"  # effective_date
    fields[3] = "DEMO"  # account_id
    fields[5] = "Interest"
    fields[6] = "-"
    fields[11] = "CAD"
    fields[15] = cash  # net_cash_amount
    case.mkdir(parents=True)
    (case / "activities.csv").write_text(
        HEADER + "\n" + ",".join(fields) + "\n",
        encoding="utf-8",
    )


def stand_in(path: Path, source: str) -> str:
    path.write_text(source, encoding="utf-8")
    return shlex.join([sys.executable, str(path)])


def run_compare(java: str, folder: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(COMPARE), "--java", java, str(folder)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_a_python_crash_is_reported_and_the_next_case_runs(tmp_path: Path) -> None:
    write_interest(tmp_path / "a-crash", "1.00")
    # A close that is not a number. The price file has no cell refusal, so Python crashes.
    (tmp_path / "a-crash" / "prices.csv").write_text(
        "symbol,date,close\nFUND,2026-06-01,ten\n", encoding="utf-8"
    )
    write_interest(tmp_path / "b-ok", "1.00")
    java = stand_in(tmp_path / "java_stub.py", "print('{}')\n")

    done = run_compare(java, tmp_path)

    assert done.returncode == 1
    assert "Traceback" not in done.stderr
    assert "DIFF" in done.stdout
    assert "a-crash" in done.stdout
    assert "python: Invalid literal for Fraction: 'ten'" in done.stdout
    assert "b-ok" in done.stdout
    assert "0 of 2 cases agree" in done.stdout


def test_a_java_crash_names_the_case(tmp_path: Path) -> None:
    write_interest(tmp_path / "case", "1.00")
    java = stand_in(tmp_path / "java_stub.py", "import sys\nsys.exit(1)\n")

    done = run_compare(java, tmp_path / "case")

    assert done.returncode == 1
    assert "DIFF" in done.stdout
    assert "java exited 1" in done.stdout
    assert "0 of 1 cases agree" in done.stdout


def test_a_field_mismatch_exits_nonzero(tmp_path: Path) -> None:
    write_interest(tmp_path / "case", "1.00")
    java = stand_in(tmp_path / "java_stub.py", "print('{}')\n")

    done = run_compare(java, tmp_path / "case")

    assert done.returncode == 1
    assert "java vs python:" in done.stdout


def test_agreement_prints_ok(tmp_path: Path) -> None:
    case = tmp_path / "case"
    write_interest(case, "1.00")
    report = tmp_path / "report.json"
    report.write_text(json.dumps(run_case(str(case))), encoding="utf-8")
    java = stand_in(
        tmp_path / "java_stub.py",
        f"print(open({str(report)!r}, encoding='utf-8').read())\n",
    )

    done = run_compare(java, case)

    assert done.returncode == 0, done.stdout + done.stderr
    assert f"ok    {case}" in done.stdout
    assert "1 of 1 cases agree" in done.stdout


def test_a_folder_of_cases_starts_java_once(tmp_path: Path) -> None:
    write_interest(tmp_path / "a", "1.00")
    write_interest(tmp_path / "b", "2.00")
    counter = tmp_path / "starts.txt"
    java = stand_in(
        tmp_path / "java_stub.py",
        "import sys\n"
        "from pathlib import Path\n"
        f"Path({str(counter)!r}).open('a', encoding='utf-8').write('1\\n')\n"
        "folder = Path(sys.argv[1])\n"
        "if (folder / 'activities.csv').is_file():\n"
        "    print('{}')\n"
        "else:\n"
        "    children = sorted(\n"
        "        child for child in folder.iterdir() if (child / 'activities.csv').is_file()\n"
        "    )\n"
        "    for _child in children:\n"
        "        print('{}')\n",
    )

    done = run_compare(java, tmp_path)

    assert counter.read_text(encoding="utf-8").count("1") == 1
    assert "a" in done.stdout
    assert "b" in done.stdout
