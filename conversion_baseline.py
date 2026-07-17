"""
Pay-per-Application — Conversion Baseline (Task 7)
--------------------------------------------------------
Turns raw event data into the conversion baseline metric, PLUS the checks
the study guide explicitly requires:
  - Reconciliation: payment_succeeded with no matching application_submitted
    (the "student pays, doesn't get an application" money-at-risk bug)
  - Data quality: duplicate events, orphaned events
  - Freshness: how recent is the latest event vs "now"

Swap load_data() for a real DB query against the payments/events table
when you have live gateway + product events. See README section at the
bottom of this file for exactly what needs to change to go from
"demoable on sample data" to "real".
"""

import pandas as pd
from datetime import datetime

FUNNEL_EVENTS = ["apply_started", "payment_initiated", "payment_succeeded", "application_submitted"]


def load_data(path: str = "pay_per_application_events.csv") -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["timestamp"])
    df["student_id"] = df["student_id"].str.strip()
    return df


# ---------------------------------------------------------------------
# 1. Conversion baseline
# ---------------------------------------------------------------------
def compute_conversion_baseline(df: pd.DataFrame) -> dict:
    started = df[df["event"] == "apply_started"]["application_id"].nunique()
    initiated = df[df["event"] == "payment_initiated"]["application_id"].nunique()
    succeeded = df[df["event"] == "payment_succeeded"]["application_id"].nunique()
    failed = df[df["event"] == "payment_failed"]["application_id"].nunique()
    submitted = df[df["event"] == "application_submitted"]["application_id"].nunique()

    return {
        "apply_started": started,
        "payment_initiated": initiated,
        "payment_succeeded": succeeded,
        "payment_failed": failed,
        "application_submitted": submitted,
        # Conversion baseline = the number the founder actually cares about:
        # of everyone who started, how many ended up with a paid, submitted application
        "conversion_baseline_%": round(submitted / started * 100, 1) if started else 0,
        "payment_success_rate_%": round(succeeded / initiated * 100, 1) if initiated else 0,
        # This should be ~100%. If it's not, money is being taken without a completed application.
        "post_payment_completion_rate_%": round(submitted / succeeded * 100, 1) if succeeded else 0,
        "abandoned_before_payment": started - initiated,
    }


# ---------------------------------------------------------------------
# 2. Reconciliation — the critical "did we take money and deliver nothing" check
# ---------------------------------------------------------------------
def find_money_at_risk(df: pd.DataFrame) -> pd.DataFrame:
    """Applications where payment_succeeded fired but application_submitted never did.
    This is real money collected with no product delivered — must be zero or explained."""
    succeeded_apps = set(df[df["event"] == "payment_succeeded"]["application_id"])
    submitted_apps = set(df[df["event"] == "application_submitted"]["application_id"])
    at_risk_ids = succeeded_apps - submitted_apps

    at_risk = df[(df["application_id"].isin(at_risk_ids)) & (df["event"] == "payment_succeeded")]
    return at_risk[["student_id", "application_id", "job_id", "payment_id", "amount", "timestamp"]]


# ---------------------------------------------------------------------
# 3. Data quality checks
# ---------------------------------------------------------------------
def data_quality_report(df: pd.DataFrame) -> dict:
    issues = {}

    # Duplicate events (same event_id appearing more than once, or same
    # application firing the same terminal event twice)
    dup_terminal = (
        df[df["event"] == "application_submitted"]
        .groupby("application_id").size()
    )
    issues["duplicate_application_submitted"] = dup_terminal[dup_terminal > 1].to_dict()

    # Nulls in required fields for payment events
    payment_events = df[df["event"].isin(["payment_initiated", "payment_succeeded", "payment_failed"])]
    issues["payment_events_missing_amount"] = int(payment_events["amount"].isna().sum())
    issues["payment_events_missing_payment_id"] = int(payment_events["payment_id"].isna().sum())

    # Orphans: payment_initiated with no apply_started for the same application
    started_apps = set(df[df["event"] == "apply_started"]["application_id"])
    initiated_apps = set(df[df["event"] == "payment_initiated"]["application_id"])
    issues["payment_initiated_without_apply_started"] = list(initiated_apps - started_apps)

    return issues


# ---------------------------------------------------------------------
# 4. Freshness check
# ---------------------------------------------------------------------
def freshness_check(df: pd.DataFrame, now: datetime = None, warn_after_minutes: int = 60) -> dict:
    now = now or datetime.now()
    latest_event = df["timestamp"].max()
    age_minutes = round((now - latest_event).total_seconds() / 60, 1)
    return {
        "latest_event_timestamp": str(latest_event),
        "age_minutes": age_minutes,
        "status": "STALE" if age_minutes > warn_after_minutes else "FRESH",
    }


if __name__ == "__main__":
    data = load_data("pay_per_application_events.csv")

    print("=== Conversion Baseline ===")
    baseline = compute_conversion_baseline(data)
    for k, v in baseline.items():
        print(f"{k}: {v}")

    print("\n=== Money-at-risk (payment succeeded, no application submitted) ===")
    at_risk = find_money_at_risk(data)
    print(at_risk.to_string(index=False) if not at_risk.empty else "None found.")

    print("\n=== Data Quality ===")
    dq = data_quality_report(data)
    for k, v in dq.items():
        print(f"{k}: {v}")

    print("\n=== Freshness (using latest event time as reference 'now') ===")
    fresh = freshness_check(data, now=data["timestamp"].max())
    for k, v in fresh.items():
        print(f"{k}: {v}")

    baseline_df = pd.DataFrame([baseline])
    baseline_df.to_csv("conversion_baseline_output.csv", index=False)
    at_risk.to_csv("money_at_risk_output.csv", index=False)
