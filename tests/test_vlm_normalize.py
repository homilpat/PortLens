"""The model's output is untrusted: shape check, alias/unit/range mapping, confusable fault codes, one retry."""
import pytest

from core.common import DomainError
from core.incident import observations as obsmod
from core.perception import vlm


@pytest.fixture
def reg(db):
    return obsmod.key_registry(db)


def raw(**kw):
    return {"model": None, "asset_id": None, "fault_code": None, "readings": [], "unreadable": [], **kw}


def test_parse_rejects_bad_shapes():
    assert vlm.parse("not json") is None
    assert vlm.parse('{"readings": []}') is None
    assert vlm.parse('{"model": null, "asset_id": null, "fault_code": 5, "readings": [], "unreadable": []}') is None
    assert vlm.parse('```json\n{"model": null, "asset_id": null, "fault_code": "T01", '
                     '"readings": [{"name": "fan", "value": "stopped"}], "unreadable": []}\n```')["fault_code"] == "T01"


def test_aliases_units_and_ranges(reg):
    out = vlm.normalize(raw(readings=[
        {"name": "Heatsink", "value": "176", "unit": "F"},      # alias + Fahrenheit -> 80 C
        {"name": "Fan Status", "value": "Stopped"},              # alias + case
        {"name": "ambient", "value": 900, "unit": "C"},          # out of range -> unreadable, not stored
        {"name": "vibration", "value": 3},                       # unknown key -> reported, not stored
    ]), reg, ["T01"])
    assert {o["key"]: o["value"] for o in out["observations"]} == {"heatsink_temp_c": 80.0,
                                                                   "cooling_fan_status": "stopped"}
    assert out["unmapped"] == ["vibration"] and out["unreadable"] == ["Ambient temperature"]


def test_confusable_fault_codes_only_offer_registered_codes():
    assert vlm.code_candidates("TO1", ["T01", "C01"]) == ["T01"]
    assert vlm.code_candidates("C0I", ["T01", "C01"]) == ["C01"]
    assert vlm.code_candidates("X99", ["T01"]) == []


def test_one_retry_then_plain_error(monkeypatch):
    calls = []
    monkeypatch.setattr(vlm, "_call", lambda *a: calls.append(1) or "garbage")
    with pytest.raises(DomainError) as e:
        vlm.extract(b"img", "image/png")
    assert len(calls) == 2 and "enter the readings by hand" in e.value.message
