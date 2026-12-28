"""90 days of made-up activity in four flows. Three have a fault planted in them."""

import random
from collections import Counter
from datetime import UTC, datetime, timedelta

from .audit import NEVER_ENROLLED, audit, by_flow, find_gaps

START = datetime(2027, 1, 1, tzinfo=UTC)
DAYS, PER_DAY = 90, 12
WINDOW = timedelta(hours=48)
STOPPED_ON, TRACKING_LOST = 61, range(30, 44)


def build(seed=21):
    rng = random.Random(seed)
    data = {"triggers": [], "enrollments": [], "messages": [], "conversions": []}
    planted, person = Counter(), 0

    def add(table, flow, email, at, **extra):
        data[table].append({"flow": flow, "email": email, "at": at, **extra})

    for flow in ("Welcome", "Demo follow-up", "Trial ending", "Renewal reminder"):
        for day in range(DAYS):
            for _ in range(PER_DAY):
                person += 1
                email = f"person{person}@example.com"
                at = START + timedelta(days=day, minutes=rng.randint(0, 1200))
                if flow == "Trial ending" and day in TRACKING_LOST:
                    continue  # the person acted, but the tracking never recorded it
                add("triggers", flow, email, at)
                if rng.random() < 0.05:
                    add("conversions", flow, email, at + timedelta(minutes=20))
                    continue
                if flow == "Renewal reminder" and day >= STOPPED_ON:
                    planted[flow] += 1
                    continue
                add("enrollments", flow, email, at + timedelta(minutes=1))
                sent_at = at + timedelta(hours=2)
                if flow == "Demo follow-up" and rng.random() < 0.6:
                    planted[flow] += 1
                    reason = rng.choice(["email limit reached", "not a marketing contact"])
                    add("messages", flow, email, sent_at, status="blocked", reason=reason)
                else:
                    add("messages", flow, email, sent_at, status="sent", reason="")
    return data, planted


def print_report(outcomes, gaps):
    print(f"{'flow':<20}{'owed':>6}{'missed':>8}{'rate':>7}")
    reports = by_flow(outcomes)
    for r in reports:
        print(f"{r.flow:<20}{r.owed:>6}{r.missed:>8}{r.miss_rate:>7.0%}")
    print("\nWhere the missed ones were lost")
    for r in reports:
        for result, n in r.results.most_common():
            if result.startswith("blocked") or result == NEVER_ENROLLED or "attempted" in result:
                print(f"  {r.flow}: {n} {result}")
    print("\nSilent faults")
    for g in gaps:
        print(f"  {g.flow}: {g.what}, {g.first_day} to {g.last_day}")
    if not gaps:
        print("  None found")
    return reports


def run():
    data, planted = build()
    outcomes = audit(**data, window=WINDOW)
    gaps = find_gaps(data["triggers"], data["enrollments"])
    print("Made-up data with three planted faults.\n")
    reports = print_report(outcomes, gaps)
    match = {r.flow: r.missed for r in reports if r.missed} == dict(planted)
    print(f"\nCheck: missed people match the planted faults: {match}")
    return reports, gaps, planted
