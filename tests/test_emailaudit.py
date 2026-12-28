from datetime import UTC, date, datetime, timedelta

import pytest

from emailaudit import audit as a
from emailaudit import cli, demo

T = datetime(2027, 1, 1, 9, tzinfo=UTC)
DAY = timedelta(days=1)


def at(hours=0, **extra):
    return {"flow": "F", "email": "a@example.com", "at": T + timedelta(hours=hours), **extra}


def results(triggers=None, enrollments=(), messages=(), conversions=()):
    found = a.audit(triggers or [at()], enrollments, messages, conversions, 2 * DAY)
    return [o.result for o in found]


SENT, BLOCKED = {"status": "sent", "reason": ""}, {"status": "blocked", "reason": "limit"}


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({"messages": [at(1, **SENT)]}, a.SENT),
        ({"messages": [at(1, **BLOCKED)]}, "blocked: limit"),
        ({"messages": [at(1, **BLOCKED), at(5, **SENT)]}, a.SENT),
        ({"messages": [at(49, **SENT)]}, a.NEVER_ENROLLED),
        ({"messages": [at(-1, **SENT)]}, a.NEVER_ENROLLED),
        ({"enrollments": [at(1)]}, a.NO_SEND),
        ({"enrollments": [at(1)], "conversions": [at(1)]}, a.NOT_OWED),
        ({}, a.NEVER_ENROLLED),
    ],
)
def test_outcomes(data, expected):
    assert results(**data) == [expected]


def test_repeat_inside_the_window_is_owed_one_email():
    assert len(results(triggers=[at(0), at(5)])) == 1
    assert len(results(triggers=[at(0), at(60)])) == 2


def test_people_who_converted_do_not_count_against_the_flow():
    outcomes = a.audit([at()], [], [], [at(1)], 2 * DAY)
    assert (a.by_flow(outcomes)[0].owed, a.by_flow(outcomes)[0].miss_rate) == (0, 0.0)


def test_low_traffic_flow_is_not_called_broken():
    rows = [at(0), at(24 * 20)]
    assert a.find_gaps(rows, rows) == []


def test_demo_finds_every_planted_fault_and_nothing_else():
    reports, gaps, planted = demo.run()
    assert {r.flow: r.missed for r in reports if r.missed} == dict(planted)
    first = demo.START.date()
    assert gaps == [
        a.Gap(
            "Renewal reminder",
            "nobody entered the flow",
            first + timedelta(days=61),
            date(2027, 3, 31),
        ),
        a.Gap(
            "Trial ending",
            "no tracking events",
            first + timedelta(days=30),
            first + timedelta(days=43),
        ),
    ]


def test_csv_run_and_bad_date(tmp_path):
    for table, columns in cli.COLUMNS.items():
        (tmp_path / f"{table}.csv").write_text(",".join(sorted(columns)) + "\n")
    (tmp_path / "triggers.csv").write_text("flow,email,at\nF,A@Example.com,2027-01-01T09:00\n")
    out = tmp_path / "missed.csv"
    cli.main(["run", str(tmp_path), "--out", str(out)])
    assert "a@example.com" in out.read_text()
    (tmp_path / "triggers.csv").write_text("flow,email,at\nF,a@example.com,01/31/2027\n")
    with pytest.raises(SystemExit, match="line 2"):
        cli.main(["run", str(tmp_path), "--out", str(out)])
