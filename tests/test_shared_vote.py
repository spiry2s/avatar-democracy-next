"""Issue #21: every invited tester's Avatar votes; the bill closes when the window ends."""

from __future__ import annotations

import time
from typing import Any

import pytest
from fastapi.testclient import TestClient

import main
from backend import audit, avatar, bills as bills_mod, config, invites, population, profile as profile_mod

BASE = "http://127.0.0.1:8000"
ANALYSIS = {
    "title": "Privacy",
    "sections": [
        {"section_id": "Sec. 1", "heading": "Warrants", "summary": "Requires warrants.", "grounded": True},
        {"section_id": "Sec. 2", "heading": "Exemption", "summary": "Exempts border agents.", "grounded": True},
    ],
}
TAGS = {"Sec. 1": {"liberty": 0.9}, "Sec. 2": {"liberty": -0.9}}
POP = [{"archetype": "a", "compass": {"liberty": 0.9}}] * 10


def _vote(position_1: str, position_2: str) -> avatar.AvatarVote:
    return avatar.AvatarVote(
        bill_title="Privacy",
        section_votes=[
            avatar.SectionVote("Sec. 1", "Warrants", position_1, "values", f"says {position_1}", "high"),
            avatar.SectionVote("Sec. 2", "Exemption", position_2, "values", f"says {position_2}", "high"),
        ],
        recommendation="", would_pass_sections=[], key_tension="",
    )


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("AVATAR_INVITE_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("APP_ACCESS_TOKEN", raising=False)
    monkeypatch.setattr(main, "bind_host", "127.0.0.1")
    monkeypatch.setattr(main, "bind_port", 8000)
    monkeypatch.setattr(bills_mod, "BILLS_DIR", tmp_path / "bills")
    monkeypatch.setattr(profile_mod, "PROFILE_FILE", tmp_path / "profile.json")
    monkeypatch.setattr(population, "POPULATION_FILE", tmp_path / "population.json")
    monkeypatch.setattr(audit, "AUDIT_FILE", tmp_path / "audit.jsonl")
    population.save_population(POP)

    # Each tester's Avatar votes according to their stated values.
    def fake_cast_vote(analysis, prof):
        return _vote("yes", "no") if "privacy" in prof.values else _vote("no", "yes")

    monkeypatch.setattr(main.avatar, "cast_vote", fake_cast_vote)
    monkeypatch.setattr(main.chamber, "tag_sections", lambda analysis: dict(TAGS))
    main.reset_rate_limits()
    invites.close_store()
    yield tmp_path
    invites.close_store()


def _voting_bill(closes_in: float = 3600) -> str:
    bill = bills_mod.propose("Privacy", "x" * 200)
    bill.state = bills_mod.BillState.VOTING
    bill.analysis = dict(ANALYSIS)
    bill.section_tags = dict(TAGS)
    bill.voting_closes_at = time.time() + closes_in
    bills_mod.save_bill(bill)
    return bill.id


def _tester(monkeypatch, label: str, values: str) -> TestClient:
    monkeypatch.setenv("AVATAR_INVITE_MODE", "1")
    issued = invites.create_invite(label=label, bills=5, calls=20)
    client = TestClient(main.app, base_url=BASE)
    assert client.get("/", params={"token": issued.token}, follow_redirects=False).status_code == 303
    assert client.post("/api/profile", json={"values": values}).status_code == 200
    return client


def _close_now(bill_id: str) -> None:
    bill = bills_mod.load_bill(bill_id)
    bill.voting_closes_at = time.time() - 1
    bills_mod.save_bill(bill)


def test_every_tester_votes_and_the_bill_stays_open(env, monkeypatch):
    bill_id = _voting_bill()
    ada = _tester(monkeypatch, "ada", "privacy first")
    bea = _tester(monkeypatch, "bea", "security first")

    first = ada.post(f"/api/bills/{bill_id}/vote")
    second = bea.post(f"/api/bills/{bill_id}/vote")

    assert first.status_code == 200 and second.status_code == 200
    bill = second.json()["bill"]
    assert bill["state"] == "voting"
    assert bill["avatar_vote_count"] == 2
    assert bill["shared_voting"] is True
    assert len(bills_mod.load_bill(bill_id).avatar_votes) == 2


def test_each_tester_sees_only_their_own_vote(env, monkeypatch):
    bill_id = _voting_bill()
    ada = _tester(monkeypatch, "ada", "privacy first")
    bea = _tester(monkeypatch, "bea", "security first")
    ada.post(f"/api/bills/{bill_id}/vote")
    bea.post(f"/api/bills/{bill_id}/vote")

    seen_by_ada = ada.get(f"/api/bills/{bill_id}").json()["bill"]
    assert seen_by_ada["my_vote_cast"] is True
    assert [v["position"] for v in seen_by_ada["vote"]["section_votes"]] == ["yes", "no"]
    assert "avatar_votes" not in seen_by_ada
    assert "says no" not in str(seen_by_ada["vote"]["section_votes"][0])  # bea's reasoning is not exposed


def test_a_tester_cannot_vote_twice(env, monkeypatch):
    bill_id = _voting_bill()
    ada = _tester(monkeypatch, "ada", "privacy first")
    assert ada.post(f"/api/bills/{bill_id}/vote").status_code == 200

    again = ada.post(f"/api/bills/{bill_id}/vote")

    assert again.status_code == 400
    assert "already voted" in again.json()["detail"]


def test_the_window_closing_tallies_every_avatar_without_a_model_call(env, monkeypatch):
    bill_id = _voting_bill()
    ada = _tester(monkeypatch, "ada", "privacy first")
    bea = _tester(monkeypatch, "bea", "security first")
    ada.post(f"/api/bills/{bill_id}/vote")
    bea.post(f"/api/bills/{bill_id}/vote")

    def no_model(*args, **kwargs):
        raise AssertionError("closing must not call a model")

    monkeypatch.setattr(main.chamber, "tag_sections", no_model)
    _close_now(bill_id)
    bill = ada.get(f"/api/bills/{bill_id}").json()["bill"]

    assert bill["state"] in {"passed", "failed"}
    result = bill["result"]
    assert result["avatar_votes"] == 2
    assert result["population_size"] == len(POP) + 2
    warrants = next(s for s in result["per_section"] if s["section_id"] == "Sec. 1")
    # ada yes + bea no + 10 pro-liberty citizens yes
    assert (warrants["yes"], warrants["no"]) == (len(POP) + 1, 1)


def test_a_bill_nobody_voted_on_is_tallied_from_the_population(env, monkeypatch):
    bill_id = _voting_bill(closes_in=-1)
    ada = _tester(monkeypatch, "ada", "privacy first")

    bill = ada.get(f"/api/bills/{bill_id}").json()["bill"]

    assert bill["state"] in {"passed", "failed"}
    assert bill["result"]["avatar_votes"] == 0


def test_voting_is_refused_after_the_window(env, monkeypatch):
    bill_id = _voting_bill(closes_in=-1)
    ada = _tester(monkeypatch, "ada", "privacy first")
    assert ada.post(f"/api/bills/{bill_id}/vote").status_code == 400


def test_a_close_that_cannot_tag_stays_open_and_is_retried(env, monkeypatch):
    bill_id = _voting_bill(closes_in=-1)
    bill = bills_mod.load_bill(bill_id)
    bill.section_tags = None
    bills_mod.save_bill(bill)

    def failing_tags(analysis):
        raise TimeoutError("slow")

    monkeypatch.setattr(main.chamber, "tag_sections", failing_tags)
    ada = _tester(monkeypatch, "ada", "privacy first")

    first = ada.get(f"/api/bills/{bill_id}").json()["bill"]
    assert first["state"] == "voting" and "retried" in first["close_error"]

    monkeypatch.setattr(main.chamber, "tag_sections", lambda analysis: dict(TAGS))
    second = ada.get(f"/api/bills/{bill_id}").json()["bill"]
    assert second["state"] in {"passed", "failed"} and second["close_error"] == ""


def test_local_mode_closes_on_the_operators_vote(env, monkeypatch):
    monkeypatch.delenv("AVATAR_INVITE_MODE", raising=False)
    bill_id = _voting_bill()
    client = TestClient(main.app, base_url=BASE)
    client.post("/api/profile", json={"values": "privacy first"})

    bill = client.post(f"/api/bills/{bill_id}/vote").json()["bill"]

    assert bill["shared_voting"] is False
    assert bill["state"] in {"passed", "failed"}
    assert bill["result"]["avatar_votes"] == 1
    assert bill["vote"]["section_votes"][0]["position"] == "yes"


def test_opening_voting_starts_the_window(monkeypatch):
    monkeypatch.setattr(config, "VOTING_WINDOW_SECONDS", 600)
    bill = bills_mod.propose("B", "x" * 200)
    bill.state = bills_mod.BillState.COOLING_OFF
    bill.cooling_off_until = time.time() - 1

    assert bills_mod.refresh_state(bill) is True
    assert bill.state == bills_mod.BillState.VOTING
    assert 590 < bill.voting_closes_at - time.time() <= 600


def test_bill_saved_before_shared_voting_keeps_its_vote():
    legacy: dict[str, Any] = bills_mod.propose("B", "x" * 200).to_dict()
    legacy.pop("avatar_votes")
    legacy["vote"] = {"section_votes": [{"section_id": "Sec. 1", "position": "yes"}]}

    bill = bills_mod.Bill.from_dict(legacy)

    assert bill.avatar_votes == {"local": legacy["vote"]}


def test_freezing_a_bill_computes_its_tags_once(env, monkeypatch):
    monkeypatch.delenv("AVATAR_INVITE_MODE", raising=False)
    monkeypatch.setattr(main.comparison, "analyze_for_api", lambda text: dict(ANALYSIS))
    calls = []
    monkeypatch.setattr(main.chamber, "tag_sections", lambda analysis: calls.append(1) or dict(TAGS))
    client = TestClient(main.app, base_url=BASE)
    bill_id = client.post("/api/bills", json={"title": "B", "text": "x" * 200}).json()["bill"]["id"]
    client.post(f"/api/bills/{bill_id}/open")

    client.post(f"/api/bills/{bill_id}/simulate-endorsements", json={"count": 1000})

    assert bills_mod.load_bill(bill_id).section_tags == TAGS
    assert calls == [1]
