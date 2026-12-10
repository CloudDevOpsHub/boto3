#!/usr/bin/env python3
"""
06 - Month-to-Date Cost by Service + Month-End Forecast
-------------------------------------------------------
Use case : "Bill kahan se aa raha hai?" - shows the top services eating your
           budget this month, plus the AWS forecast for the month-end bill.
Run      : python 06_cost_by_service.py --top 10
IAM      : ce:GetCostAndUsage, ce:GetCostForecast
Note     : Each Cost Explorer API call costs $0.01. Data lags by ~24 hours.
"""
import argparse
from datetime import date, timedelta

import boto3
from botocore.exceptions import ClientError


def period_for(today):
    """Month-to-date range. On the 1st there is no MTD data, so use last month."""
    if today.day == 1:
        return (today - timedelta(days=1)).replace(day=1), today, "LAST MONTH"
    return today.replace(day=1), today, "MONTH-TO-DATE"


def main():
    parser = argparse.ArgumentParser(description="AWS cost by service + forecast")
    parser.add_argument("--profile", help="AWS CLI profile name")
    parser.add_argument("--top", type=int, default=10, help="Show top N services")
    args = parser.parse_args()

    # Cost Explorer is a global service served from us-east-1
    ce = boto3.Session(profile_name=args.profile).client("ce", region_name="us-east-1")
    today = date.today()
    start, end, label = period_for(today)

    resp = ce.get_cost_and_usage(
        TimePeriod={"Start": start.isoformat(), "End": end.isoformat()},
        Granularity="MONTHLY",
        Metrics=["UnblendedCost"],
        GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
    )

    totals = {}
    for period in resp["ResultsByTime"]:
        for group in period["Groups"]:
            service = group["Keys"][0]
            amount = float(group["Metrics"]["UnblendedCost"]["Amount"])
            totals[service] = totals.get(service, 0.0) + amount

    total = sum(totals.values())
    rows = sorted(((s, c) for s, c in totals.items() if abs(c) >= 0.01),
                  key=lambda x: x[1], reverse=True)

    print(f"\n{label} COST BY SERVICE  ({start} -> {end - timedelta(days=1)})")
    print("-" * 78)
    for service, cost in rows[: args.top]:
        pct = (cost / total * 100) if total else 0
        print(f"{service[:42]:42} ${cost:>10.2f} {pct:5.1f}%  {'#' * int(pct / 4)}")
    print("-" * 78)
    print(f"{'TOTAL':42} ${total:>10.2f}")

    # Forecast for the rest of the month (needs some usage history)
    if label == "MONTH-TO-DATE":
        next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
        try:
            fc = ce.get_cost_forecast(
                TimePeriod={"Start": today.isoformat(), "End": next_month.isoformat()},
                Metric="UNBLENDED_COST",
                Granularity="MONTHLY",
            )
            remaining = float(fc["Total"]["Amount"])
            print(f"{'Forecast (rest of month)':42} ${remaining:>10.2f}")
            print(f"{'EXPECTED MONTH-END BILL':42} ${total + remaining:>10.2f}")
        except ClientError as e:
            print(f"\nForecast not available yet: {e.response['Error']['Message']}")


if __name__ == "__main__":
    main()
