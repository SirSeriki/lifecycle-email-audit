"""Compares what should have happened with what did, one person and one flow at a time."""

from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from statistics import median

SENT = "got the email"
NOT_OWED = "already converted, email not needed"
NEVER_ENROLLED = "never entered the flow"
NO_SEND = "entered, but no email was attempted"
LOST = "blocked: "


@dataclass(frozen=True)
class Outcome:
    flow: str
    email: str
    happened_at: datetime
    result: str

    @property
    def owed(self) -> bool:
        return self.result != NOT_OWED

    @property
    def missed(self) -> bool:
        return self.owed and self.result != SENT


def index(rows: list[dict], *keys: str) -> dict:
    out = defaultdict(list)
    for row in rows:
        out[tuple(row[k] for k in keys)].append(row)
    for group in out.values():
        group.sort(key=lambda r: r["at"])
    return out


def between(rows: list[dict], start: datetime, end: datetime) -> list[dict]:
    first = bisect_left(rows, start, key=lambda r: r["at"])
    last = bisect_left(rows, end, key=lambda r: r["at"])
    return rows[first:last]


def audit(triggers, enrollments, messages, conversions, window: timedelta) -> list[Outcome]:
    """`window` is how long after the trigger an email still counts as the follow-up."""
    enrolled = index(enrollments, "flow", "email")
    messaged = index(messages, "flow", "email")
    converted = index(conversions, "flow", "email")
    out = []
    for (flow, email), events in index(triggers, "flow", "email").items():
        owed_until = None
        for event in events:
            at = event["at"]
            if owed_until and at < owed_until:
                continue  # a repeat inside the window is owed one email, not two
            owed_until = at + window
            tried = between(messaged[flow, email], at, owed_until)
            blocked = [m for m in tried if m["status"] != "sent"]
            if any(m["status"] == "sent" for m in tried):
                result = SENT
            elif between(converted[flow, email], at, owed_until):
                result = NOT_OWED
            elif blocked:
                result = LOST + (blocked[0]["reason"] or "no reason given")
            elif between(enrolled[flow, email], at, owed_until):
                result = NO_SEND
            else:
                result = NEVER_ENROLLED
            out.append(Outcome(flow, email, at, result))
    return sorted(out, key=lambda o: (o.flow, o.happened_at, o.email))


@dataclass(frozen=True)
class FlowReport:
    flow: str
    owed: int
    missed: int
    results: Counter

    @property
    def miss_rate(self) -> float:
        return self.missed / self.owed if self.owed else 0.0


def by_flow(outcomes: list[Outcome]) -> list[FlowReport]:
    groups = defaultdict(list)
    for o in outcomes:
        groups[o.flow].append(o)
    reports = [
        FlowReport(
            flow, sum(o.owed for o in g), sum(o.missed for o in g), Counter(o.result for o in g)
        )
        for flow, g in groups.items()
    ]
    return sorted(reports, key=lambda r: -r.miss_rate)


@dataclass(frozen=True)
class Gap:
    flow: str
    what: str
    first_day: date
    last_day: date


def quiet_spells(rows, flow, what, start: date, end: date, min_days=3) -> list[Gap]:
    """Runs of empty days in something that is normally busy.

    A flow with little traffic has empty days anyway, so it is only judged when a
    typical day has at least five.
    """
    per_day = Counter(r["at"].date() for r in rows if r["flow"] == flow)
    days = [start + timedelta(days=n) for n in range((end - start).days + 1)]
    active = [per_day[d] for d in days if per_day[d]]
    if not active or median(active) < 5:
        return []
    gaps, run = [], []
    for day in [*days, None]:
        if day and not per_day[day]:
            run.append(day)
            continue
        if len(run) >= min_days:
            gaps.append(Gap(flow, what, run[0], run[-1]))
        run = []
    return gaps


def find_gaps(triggers, enrollments) -> list[Gap]:
    if not triggers:
        return []
    start = min(r["at"] for r in triggers).date()
    end = max(r["at"] for r in triggers).date()
    out = []
    for flow in sorted({r["flow"] for r in triggers}):
        missing = quiet_spells(triggers, flow, "no tracking events", start, end)
        out += missing
        # With no events there is nobody to enroll, so don't report the same days twice.
        dead = {(g.first_day, g.last_day) for g in missing}
        for gap in quiet_spells(enrollments, flow, "nobody entered the flow", start, end):
            if (gap.first_day, gap.last_day) not in dead:
                out.append(gap)
    return out
