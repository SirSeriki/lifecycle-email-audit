# Lifecycle email audit

Email reports show opens and clicks for emails that were sent. They don't show the people who should have got one and didn't. This finds them, and shows where each one was lost.

## See it run

No accounts needed. It uses 90 days of made-up activity with three faults planted in it.

    pip install -e ".[dev]"
    emailaudit demo

    flow                  owed  missed   rate
    Demo follow-up        1018     614    60%
    Renewal reminder      1031     331    32%
    Trial ending           865       0     0%
    Welcome               1027       0     0%

    Silent faults
      Renewal reminder: nobody entered the flow, 2027-03-03 to 2027-03-31
      Trial ending: no tracking events, 2027-01-31 to 2027-02-13

"Trial ending" looks perfect on the first table. It isn't: the tracking stopped for two weeks, so nobody was counted as missed. That's why the audit checks for silence as well as failure.

## How it decides

- **Owed:** the person did the thing that should trigger the email.
- **Not owed:** they converted before an email reached them.
- **Missed:** no email was sent within 48 hours. The report says whether it was blocked, never attempted, or the person never entered the flow.
- **Silent fault:** three or more empty days in a flow that is normally busy.

## Use it on real data

Put four CSV files in a folder. Each needs the columns `flow`, `email` and `at`.

| File | What goes in it |
| --- | --- |
| `triggers.csv` | What should start the email |
| `enrollments.csv` | When the person entered the flow |
| `messages.csv` | Emails sent or blocked, with `status` (`sent` or `blocked`) and `reason` |
| `conversions.csv` | Purchases, bookings or renewals |

    emailaudit run my_folder

It saves `out/missed.csv`, a list of people to follow up with.

## Limits

- The numbers above come from made-up data. They show the audit works, not how often this happens.
- It works on any email tool that can export these files. It doesn't connect to one.
- Flows with fewer than five events on a typical day aren't checked for silent faults.

Contains no employer or client code or data.
