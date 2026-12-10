#!/usr/bin/env python3
"""
14 - CloudWatch Logs "Never Expire" Fixer
-----------------------------------------
Use case : Every Lambda, EKS cluster and API Gateway creates log groups with
           retention = Never Expire by default. Storage (~$0.03/GB-month) grows
           forever. This finds them and sets a sane retention (e.g. 30 days).
Run      : python 14_cloudwatch_logs_retention.py --region ap-south-1
           python 14_cloudwatch_logs_retention.py --region ap-south-1 --apply --days 30
IAM      : logs:DescribeLogGroups, logs:PutRetentionPolicy
"""
import argparse

import boto3

VALID_DAYS = [1, 3, 5, 7, 14, 30, 60, 90, 120, 150, 180, 365, 400, 545, 731,
              1096, 1827, 2192, 2557, 2922, 3288, 3653]
STORAGE_PER_GB = 0.03


def main():
    parser = argparse.ArgumentParser(description="Set retention on never-expiring log groups")
    parser.add_argument("--region")
    parser.add_argument("--profile")
    parser.add_argument("--days", type=int, default=30, choices=VALID_DAYS)
    parser.add_argument("--prefix", default="", help="Only log groups starting with this, e.g. /aws/lambda/")
    parser.add_argument("--apply", action="store_true", help="Apply retention policy")
    args = parser.parse_args()

    logs = boto3.Session(profile_name=args.profile).client("logs", region_name=args.region)

    kwargs = {"logGroupNamePrefix": args.prefix} if args.prefix else {}
    groups = []
    for page in logs.get_paginator("describe_log_groups").paginate(**kwargs):
        groups.extend(g for g in page["logGroups"] if "retentionInDays" not in g)

    if not groups:
        print("All log groups already have a retention policy.")
        return

    groups.sort(key=lambda g: g.get("storedBytes", 0), reverse=True)
    total_gb = sum(g.get("storedBytes", 0) for g in groups) / 1024**3

    print(f"\n{'LOG GROUP (Never Expire)':60} {'SIZE(MB)':>10}")
    for g in groups[:50]:
        print(f"{g['logGroupName'][:60]:60} {g.get('storedBytes', 0) / 1024**2:>10.1f}")
    if len(groups) > 50:
        print(f"... and {len(groups) - 50} more")
    print(f"\n{len(groups)} log groups, {total_gb:.2f} GB stored (~${total_gb * STORAGE_PER_GB:.2f}/month, growing)")

    if not args.apply:
        print(f"Report only. Re-run with --apply --days {args.days} to fix.")
        return
    if input(f"Set {args.days}-day retention on {len(groups)} log groups? "
             f"Older logs will be DELETED. Type 'yes': ") != "yes":
        print("Cancelled.")
        return

    for g in groups:
        logs.put_retention_policy(logGroupName=g["logGroupName"], retentionInDays=args.days)
    print(f"Done. {len(groups)} log groups now expire after {args.days} days.")


if __name__ == "__main__":
    main()
