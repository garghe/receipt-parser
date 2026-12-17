"""The command-line entry points a buyer's agent actually runs."""
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"

MODEL_REPLY = json.dumps(
    {
        "merchant": "Esselunga", "date": "17/09/2026 18:42", "date_format": "DMY",
        "currency": "EUR", "subtotal": 12.40, "tax": 1.24, "total": 13.64,
        "category": "groceries",
        "line_items": [
            {"description": "Pane", "quantity": 1, "unit_price": 2.40, "line_total": 2.40},
            {"description": "Latte 1L", "quantity": 2, "unit_price": 5.00, "line_total": 10.00},
        ],
    }
)


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(module, argv: list[str], monkeypatch) -> int:
    monkeypatch.setattr(sys, "argv", ["script", *argv])
    return module.main()


@pytest.fixture
def photo(tmp_path):
    from PIL import Image

    path = tmp_path / "receipt.jpg"
    Image.new("RGB", (800, 1200), "white").save(path)
    return path


@pytest.fixture
def working_model(monkeypatch):
    from app import extractor

    calls = []

    def fake_extract(**kwargs):
        calls.append(kwargs)
        return MODEL_REPLY, "prompt"

    monkeypatch.setattr(extractor, "extract", fake_extract)
    return calls


class TestCheckSetup:
    def test_reports_a_problem_when_lm_studio_is_down(self, monkeypatch, capsys):
        from app import extractor

        def unreachable(*args, **kwargs):
            raise extractor.ExtractionError("Could not reach LM Studio at http://x/v1")

        monkeypatch.setattr(extractor, "list_models", unreachable)
        assert run(load("check_setup"), ["--json"], monkeypatch) == 1

        report = json.loads(capsys.readouterr().out)
        assert report["ok"] is False
        assert "Could not reach LM Studio" in report["problems"][0]

    def test_flags_a_model_that_is_not_being_served(self, monkeypatch, capsys):
        from app import extractor

        monkeypatch.setattr(extractor, "list_models", lambda *a, **k: ["some/other-model"])
        assert run(load("check_setup"), ["--json"], monkeypatch) == 1

        report = json.loads(capsys.readouterr().out)
        assert "is not being served" in report["problems"][0]
        assert "some/other-model" in report["problems"][0]

    @pytest.mark.parametrize(
        "model, is_vision",
        [
            ("qwen2.5-vl-7b-instruct", True),
            ("google/gemma-3-12b-it", True),
            ("llava-v1.6-mistral-7b", True),
            ("openbmb/MiniCPM-V-2_6", True),
            ("mistral-7b-instruct-v0.3", False),
            ("meta-llama-3.1-8b-instruct", False),
        ],
    )
    def test_recognises_vision_models_by_name(self, model, is_vision):
        """A text-only model loads fine and then refuses the image, so warn early."""
        assert load("check_setup")._looks_like_vision(model) is is_vision

    def test_passes_when_the_configured_model_is_served(self, monkeypatch, capsys):
        from app import extractor
        from app.config import settings

        monkeypatch.setattr(
            extractor, "list_models", lambda *a, **k: [settings.lmstudio_model]
        )
        assert run(load("check_setup"), ["--json"], monkeypatch) == 0
        assert json.loads(capsys.readouterr().out)["ok"] is True


class TestExtractReceipt:
    def test_saves_a_receipt_and_its_photo(self, tmp_path, photo, working_model, monkeypatch, capsys):
        db_path = tmp_path / "r.db"
        assert run(load("extract_receipt"), [str(photo), "--db", str(db_path)], monkeypatch) == 0

        conn = sqlite3.connect(db_path)
        row = conn.execute("SELECT merchant, purchased_on, total FROM receipts").fetchone()
        assert row == ("Esselunga", "2026-09-17", 13.64)
        assert conn.execute("SELECT COUNT(*) FROM line_items").fetchone()[0] == 2
        assert conn.execute("SELECT byte_size FROM images").fetchone()[0] > 0
        assert "Esselunga" in capsys.readouterr().out

    def test_reads_every_image_in_a_directory(self, tmp_path, working_model, monkeypatch):
        from PIL import Image

        folder = tmp_path / "shoebox"
        folder.mkdir()
        for index in range(3):
            # Different sizes, so the photos are not de-duplicated as identical.
            Image.new("RGB", (700 + index, 1000), "white").save(folder / f"r{index}.png")
        (folder / "notes.txt").write_text("not an image")

        db_path = tmp_path / "r.db"
        assert run(load("extract_receipt"), [str(folder), "--db", str(db_path)], monkeypatch) == 0
        assert len(working_model) == 3  # the .txt was not sent to the model

        conn = sqlite3.connect(db_path)
        assert conn.execute("SELECT COUNT(*) FROM receipts").fetchone()[0] == 3

    def test_a_photo_already_stored_is_skipped(self, tmp_path, photo, working_model, monkeypatch, capsys):
        db_path = tmp_path / "r.db"
        argv = [str(photo), "--db", str(db_path)]
        run(load("extract_receipt"), argv, monkeypatch)
        capsys.readouterr()

        run(load("extract_receipt"), argv, monkeypatch)
        assert "skipped" in capsys.readouterr().out
        assert len(working_model) == 1  # the model was not asked twice

        conn = sqlite3.connect(db_path)
        assert conn.execute("SELECT COUNT(*) FROM receipts").fetchone()[0] == 1

    def test_force_re_reads_a_stored_photo(self, tmp_path, photo, working_model, monkeypatch):
        db_path = tmp_path / "r.db"
        argv = [str(photo), "--db", str(db_path)]
        run(load("extract_receipt"), argv, monkeypatch)
        run(load("extract_receipt"), [*argv, "--force"], monkeypatch)

        assert len(working_model) == 2
        conn = sqlite3.connect(db_path)
        assert conn.execute("SELECT COUNT(*) FROM receipts").fetchone()[0] == 2
        # The photo is shared, not stored twice.
        assert conn.execute("SELECT COUNT(*) FROM images").fetchone()[0] == 1

    def test_dry_run_extracts_without_writing(self, tmp_path, photo, working_model, monkeypatch, capsys):
        db_path = tmp_path / "r.db"
        assert run(
            load("extract_receipt"),
            [str(photo), "--db", str(db_path), "--dry-run", "--json"],
            monkeypatch,
        ) == 0

        payload = json.loads(capsys.readouterr().out)
        assert payload[0]["merchant"] == "Esselunga"
        assert payload[0]["receipt_id"] is None
        assert not db_path.exists()

    def test_a_failed_read_still_stores_the_photo_and_exits_nonzero(
        self, tmp_path, photo, monkeypatch, capsys
    ):
        from app import extractor

        def unreachable(**kwargs):
            raise extractor.ModelUnreachable("Could not reach LM Studio at http://x/v1")

        monkeypatch.setattr(extractor, "extract", unreachable)
        db_path = tmp_path / "r.db"
        assert run(load("extract_receipt"), [str(photo), "--db", str(db_path)], monkeypatch) == 1

        output = capsys.readouterr().out
        assert "NOT READ" in output
        assert "stored but NOT read" in output

        conn = sqlite3.connect(db_path)
        assert conn.execute("SELECT COUNT(*) FROM images").fetchone()[0] == 1
        assert conn.execute("SELECT extraction_error FROM receipts").fetchone()[0] is not None

    def test_a_missing_file_is_reported_not_crashed(self, tmp_path, monkeypatch):
        assert run(load("extract_receipt"), [str(tmp_path / "nope.jpg")], monkeypatch) == 1


class TestExportReceipts:
    @pytest.fixture
    def populated(self, tmp_path, photo, working_model, monkeypatch):
        db_path = tmp_path / "r.db"
        run(load("extract_receipt"), [str(photo), "--db", str(db_path)], monkeypatch)
        return db_path

    def test_table_output(self, populated, monkeypatch, capsys):
        assert run(load("export_receipts"), ["--db", str(populated)], monkeypatch) == 0
        output = capsys.readouterr().out
        assert "Esselunga" in output
        assert "1 rows, total 13.64" in output

    def test_json_output_carries_every_column(self, populated, monkeypatch, capsys):
        run(load("export_receipts"), ["--db", str(populated), "--format", "json"], monkeypatch)
        rows = json.loads(capsys.readouterr().out)
        assert rows[0]["merchant"] == "Esselunga"
        assert rows[0]["tax"] == 1.24

    def test_line_items_csv(self, populated, monkeypatch, capsys):
        run(
            load("export_receipts"),
            ["--db", str(populated), "--line-items", "--format", "csv"],
            monkeypatch,
        )
        lines = capsys.readouterr().out.strip().splitlines()
        assert lines[0].startswith("receipt_id,")
        assert len(lines) == 3  # header plus two items

    def test_filters(self, populated, monkeypatch, capsys):
        run(load("export_receipts"), ["--db", str(populated), "--merchant", "essel"], monkeypatch)
        assert "Esselunga" in capsys.readouterr().out

        run(load("export_receipts"), ["--db", str(populated), "--merchant", "tesco"], monkeypatch)
        assert "No receipts match" in capsys.readouterr().out

        run(load("export_receipts"), ["--db", str(populated), "--since", "2027-01-01"], monkeypatch)
        assert "No receipts match" in capsys.readouterr().out

    def test_writes_a_file(self, populated, tmp_path, monkeypatch):
        out = tmp_path / "export.csv"
        run(
            load("export_receipts"),
            ["--db", str(populated), "--format", "csv", "--out", str(out)],
            monkeypatch,
        )
        assert "Esselunga" in out.read_text()

    def test_missing_database_is_reported(self, tmp_path, monkeypatch):
        assert run(load("export_receipts"), ["--db", str(tmp_path / "none.db")], monkeypatch) == 1
