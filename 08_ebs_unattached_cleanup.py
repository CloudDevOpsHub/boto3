#!/usr/bin/env python3
"""
08 - Find & Delete Unattached EBS Volumes
-----------------------------------------
Use case : You terminated an EC2 instance but its extra volume stayed behind
           (DeleteOnTermination=false). It keeps billing every month, silently.
Run      : python 08_ebs_unattached_cleanup.py --region ap-south-1          (report only)
           python 08_ebs_unattached_cleanup.py --region ap-south-1 --apply --snapshot
IAM      : ec2:DescribeVolumes, ec2:DeleteVolume, ec2:CreateSnapshot, ec2:DescribeSnapshots
"""
import argparse
from datetime import datetime, timezone

import boto3

# Approx USD per GB-month (us-east-1). Good enough for a demo estimate.
PRICE_PER_GB = {"gp3": 0.08, "gp2": 0.10, "io1": 0.125, "io2": 0.125,
                "st1": 0.045, "sc1": 0.015, "standard": 0.05}


def name_tag(tags):
    return next((t["Value"] for t in tags or [] if t["Key"] == "Name"), "-")


def pick(items, key):
    raw = input("\nEnter IDs to delete (comma separated) or 'all': ").strip()
    if raw.lower() == "all":
        return items
    wanted = {x.strip() for x in raw.split(",") if x.strip()}
    return [i for i in items if i[key] in wanted]


def main():
    parser = argparse.ArgumentParser(description="Unattached EBS volume cleanup")
    parser.add_argument("--region")
    parser.add_argument("--profile")
    parser.add_argument("--min-age-days", type=int, default=0, help="Only volumes older than N days")
    parser.add_argument("--snapshot", action="store_true", help="Snapshot before deleting (safe)")
    parser.add_argument("--apply", action="store_true", help="Actually delete (default: report only)")
    args = parser.parse_args()

    ec2 = boto3.Session(profile_name=args.profile).client("ec2", region_name=args.region)
    now = datetime.now(timezone.utc)

    volumes = []
    for page in ec2.get_paginator("describe_volumes").paginate(
            Filters=[{"Name": "status", "Values": ["available"]}]):
        for v in page["Volumes"]:
            age = (now - v["CreateTime"]).days
            if age >= args.min_age_days:
                v["AgeDays"] = age
                v["MonthlyCost"] = v["Size"] * PRICE_PER_GB.get(v["VolumeType"], 0.10)
                volumes.append(v)

    if not volumes:
        print("No unattached EBS volumes found. Clean account!")
        return

    print(f"\n{'VOLUME ID':24} {'SIZE':>6} {'TYPE':8} {'AGE(d)':>7} {'~$/MONTH':>9}  NAME")
    for v in volumes:
        print(f"{v['VolumeId']:24} {v['Size']:>4}GB {v['VolumeType']:8} {v['AgeDays']:>7} "
              f"{v['MonthlyCost']:>9.2f}  {name_tag(v.get('Tags'))}")
    print(f"\nTotal: {len(volumes)} volumes, ~${sum(v['MonthlyCost'] for v in volumes):.2f}/month wasted")

    if not args.apply:
        print("\nReport only. Re-run with --apply to delete (add --snapshot to keep a backup).")
        return

    selected = pick(volumes, "VolumeId")
    if not selected or input(f"Delete {len(selected)} volume(s)? Type 'yes': ") != "yes":
        print("Cancelled.")
        return

    for v in selected:
        vid = v["VolumeId"]
        if args.snapshot:
            snap = ec2.create_snapshot(
                VolumeId=vid, Description=f"Backup before cleanup of {vid}",
                TagSpecifications=[{"ResourceType": "snapshot",
                                    "Tags": [{"Key": "CreatedBy", "Value": "ebs-cleanup-script"}]}])
            print(f"Snapshot {snap['SnapshotId']} started for {vid}, waiting...")
            ec2.get_waiter("snapshot_completed").wait(SnapshotIds=[snap["SnapshotId"]])
        ec2.delete_volume(VolumeId=vid)
        print(f"Deleted {vid}")


if __name__ == "__main__":
    main()
