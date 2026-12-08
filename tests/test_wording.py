"""Real-time graph mapping: unknown wordings wait for a manager; approved ones are linked and found by the word."""
import pytest

from core import wording
from core.common import DomainError

MANAGER, TECH = {"username": "mgr", "role": "manager"}, {"username": "tech", "role": "technician"}


def test_a_wording_is_linked_only_after_a_manager_approves_and_then_found_by_the_word(db):
    model = "PL-RTG16"
    part = wording.targets(db, model)["part"][0]
    wid = wording.note(db, model, "genny", "genny keeps dying on me", "tech", explanation="the generator")
    assert wording.note(db, model, "Genny", "the genny again", "tech") == wid          # asked again: counted, not doubled
    row = wording.pending(db, MANAGER)[0]
    assert (row["text"], row["asked"], row["explained"]) == ("genny", 2, "the generator")
    assert wording.known(db, model, "genny keeps dying") == []                          # not used before approval
    with pytest.raises(DomainError):
        wording.approve(db, TECH, model, "genny", "part", part)                         # a technician cannot make it last
    wording.approve(db, MANAGER, model, "genny", "part", part)
    assert wording.known(db, model, "the GENNY is dead") == [{"word": "genny", "means": part, "kind": "part"}]
    assert wording.known(db, model, "the gennyset is dead") == []                       # whole words only
    assert wording.pending(db, MANAGER) == []
    link = db.query("MATCH (w:Wording {text: 'genny'})-[r:MEANS]->(c:Component) RETURN r.approved_by AS by, w.used AS used")
    assert link[0]["by"] == "mgr" and link[0]["used"] == 1


def test_a_manager_can_enter_a_wording_directly_and_reject_one(db):
    model = "PL-RTG16"
    sign = wording.targets(db, model)["sign"][0]
    wording.approve(db, MANAGER, model, "crabbing", "sign", sign)                        # no request needed
    assert wording.known(db, model, "she's crabbing")[0] == {"word": "crabbing", "means": sign, "kind": "sign"}
    wid = wording.note(db, model, "wotsit", "the wotsit is gubbed", "tech")
    wording.reject(db, MANAGER, wid)
    assert wording.pending(db, MANAGER) == [] and wording.known(db, model, "the wotsit") == []
    with pytest.raises(DomainError):
        wording.approve(db, MANAGER, model, "doofer", "part", "no such part")
