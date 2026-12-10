#!/usr/bin/env python3
"""
07 - Create a Monthly Budget with Email Alerts
----------------------------------------------
Use case : The FIRST thing to do in any new/learning AWS account.
           Email alerts at 50% and 80% of actual spend, plus one when the
           FORECAST crosses 100% (you get warned before the bill lands).
Run      : python 07_create_budget_alert.py --amount 20 --email you@example.com
           python 07_create_budget_alert.py --list
IAM      : budgets:ViewBudget, budgets:ModifyBudget, sts:GetCallerIdentity
"""
import argparse

import boto3
from botocore.exceptions import ClientError


def notification(kind, threshold, email):
    return {
        "Notification": {
            "NotificationType": kind,            # ACTUAL or FORECASTED
            "ComparisonOperator": "GREATER_THAN",
            "Threshold": threshold,
            "ThresholdType": "PERCENTAGE",
        },
        "Subscribers": [{"SubscriptionType": "EMAIL", "Address": email}],
    }


def list_budgets(client, account):
    try:
        budgets = client.describe_budgets(AccountId=account).get("Budgets", [])
    except ClientError as e:
        if e.response["Error"]["Code"] == "NotFoundException":
            budgets = []
        else:
            raise
    if not budgets:
        print("No budgets found. Create one with --amount and --email.")
        return
    print(f"\n{'BUDGET':30} {'LIMIT':>10} {'ACTUAL':>10} {'FORECAST':>10}")
    for b in budgets:
        spend = b.get("CalculatedSpend", {})
        actual = spend.get("ActualSpend", {}).get("Amount", "0")
        forecast = spend.get("ForecastedSpend", {}).get("Amount", "-")
        limit = b["BudgetLimit"]["Amount"]
        print(f"{b['BudgetName'][:30]:30} {float(limit):>10.2f} {float(actual):>10.2f} "
              f"{forecast if forecast == '-' else f'{float(forecast):.2f}':>10}")


def main():
    parser = argparse.ArgumentParser(description="Create AWS monthly cost budget")
    parser.add_argument("--profile")
    parser.add_argument("--amount", type=float, help="Monthly limit in USD, e.g. 20")
    parser.add_argument("--email", help="Email address for alerts")
    parser.add_argument("--name", default="monthly-cost-guardrail")
    parser.add_argument("--list", action="store_true", help="List existing budgets")
    args = parser.parse_args()

    session = boto3.Session(profile_name=args.profile)
    account = session.client("sts").get_caller_identity()["Account"]
    client = session.client("budgets", region_name="us-east-1")

    if args.list:
        list_budgets(client, account)
        return
    if not (args.amount and args.email):
        parser.error("--amount and --email are required (or use --list)")

    try:
        client.create_budget(
            AccountId=account,
            Budget={
                "BudgetName": args.name,
                "BudgetLimit": {"Amount": f"{args.amount:.2f}", "Unit": "USD"},
                "TimeUnit": "MONTHLY",
                "BudgetType": "COST",
            },
            NotificationsWithSubscribers=[
                notification("ACTUAL", 50, args.email),
                notification("ACTUAL", 80, args.email),
                notification("FORECASTED", 100, args.email),
            ],
        )
        print(f"Budget '{args.name}' created: ${args.amount:.2f}/month for account {account}")
        print(f"Alerts -> {args.email} at 50% / 80% actual and 100% forecast")
    except client.exceptions.DuplicateRecordException:
        print(f"Budget '{args.name}' already exists. Use --list to see it or pass --name.")


if __name__ == "__main__":
    main()
