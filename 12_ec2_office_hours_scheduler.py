#!/usr/bin/env python3
"""
12 - EC2 Office-Hours Scheduler (Lambda-ready)
----------------------------------------------
Use case : Dev/test servers don't need to run nights and weekends.
           Running 9 AM-8 PM on weekdays instead of 24x7 saves ~67% of EC2 cost.
           Tag instances with  AutoStop = true  and this script stops/starts them.

Run locally : python 12_ec2_office_hours_scheduler.py stop --region ap-south-1 --dry-run
              python 12_ec2_office_hours_scheduler.py start --region ap-south-1

Deploy as Lambda (handler: 12_ec2_office_hours_scheduler.lambda_handler, Python 3.12):
  Rename the file to ec2_scheduler.py first (module names can't start with a digit),
  then create two EventBridge Scheduler schedules with timezone Asia/Kolkata:
    stop  -> cron(0 20 ? * MON-FRI *)   payload {"action": "stop"}
    start -> cron(0 9 ? * MON-FRI *)    payload {"action": "start"}

IAM      : ec2:DescribeInstances, ec2:StopInstances, ec2:StartInstances
           (+ kms:CreateGrant if volumes use a customer-managed KMS key)
"""
import argparse
import os

import boto3

TAG_KEY = os.environ.get("SCHEDULE_TAG_KEY", "AutoStop")
TAG_VALUE = os.environ.get("SCHEDULE_TAG_VALUE", "true")


def find_instances(ec2, state):
    ids = []
    paginator = ec2.get_paginator("describe_instances")
    for page in paginator.paginate(Filters=[
            {"Name": f"tag:{TAG_KEY}", "Values": [TAG_VALUE]},
            {"Name": "instance-state-name", "Values": [state]}]):
        for reservation in page["Reservations"]:
            ids.extend(i["InstanceId"] for i in reservation["Instances"])
    return ids


def run(action, region=None, dry_run=False, session=None):
    ec2 = (session or boto3).client("ec2", region_name=region)
    if action == "stop":
        ids = find_instances(ec2, "running")
        if ids and not dry_run:
            ec2.stop_instances(InstanceIds=ids)
    elif action == "start":
        ids = find_instances(ec2, "stopped")
        if ids and not dry_run:
            ec2.start_instances(InstanceIds=ids)
    else:
        raise ValueError(f"Unknown action: {action}")

    verb = "Would" if dry_run else "Did"
    print(f"{verb} {action} {len(ids)} instance(s) tagged {TAG_KEY}={TAG_VALUE}: {ids}")
    return {"action": action, "count": len(ids), "instances": ids, "dry_run": dry_run}


def lambda_handler(event, context):
    """Entry point for AWS Lambda. Event: {"action": "stop"} or {"action": "start"}"""
    return run((event or {}).get("action", "stop"), region=os.environ.get("AWS_REGION"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tag-based EC2 stop/start scheduler")
    parser.add_argument("action", choices=["stop", "start"])
    parser.add_argument("--region")
    parser.add_argument("--profile")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    run(args.action, args.region, args.dry_run, boto3.Session(profile_name=args.profile))
