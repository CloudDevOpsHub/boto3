#!/usr/bin/env python3
"""
15 - S3 Bucket Size & Cost Report (with lifecycle/versioning red flags)
----------------------------------------------------------------------
Use case : "S3 is cheap" - until a bucket with versioning ON and no lifecycle
           rule quietly keeps every old copy forever. This report shows size,
           object count and est. cost per bucket, and flags risky setups.
           Uses CloudWatch daily storage metrics, so no object listing (fast, cheap).
Run      : python 15_s3_storage_report.py
IAM      : s3:ListAllMyBuckets, s3:GetBucketLocation, s3:GetLifecycleConfiguration,
           s3:GetBucketVersioning, cloudwatch:GetMetricStatistics
Note     : Size covers STANDARD storage class only; metrics update once a day.
"""
import argparse
from datetime import datetime, timedelta, timezone

import boto3
from botocore.exceptions import ClientError

STANDARD_PER_GB = 0.023


def latest_metric(cw, bucket, metric, storage_type):
    end = datetime.now(timezone.utc)
    resp = cw.get_metric_statistics(
        Namespace="AWS/S3", MetricName=metric,
        Dimensions=[{"Name": "BucketName", "Value": bucket},
                    {"Name": "StorageType", "Value": storage_type}],
        StartTime=end - timedelta(days=3), EndTime=end,
        Period=86400, Statistics=["Average"])
    points = sorted(resp["Datapoints"], key=lambda d: d["Timestamp"])
    return points[-1]["Average"] if points else 0


def lifecycle_rules(s3, bucket):
    try:
        return len(s3.get_bucket_lifecycle_configuration(Bucket=bucket)["Rules"])
    except ClientError as e:
        if e.response["Error"]["Code"] == "NoSuchLifecycleConfiguration":
            return 0
        raise


def main():
    parser = argparse.ArgumentParser(description="S3 storage & cost report")
    parser.add_argument("--profile")
    args = parser.parse_args()

    session = boto3.Session(profile_name=args.profile)
    s3 = session.client("s3")
    clients = {}  # region -> (s3, cloudwatch)

    rows = []
    for b in s3.list_buckets()["Buckets"]:
        name = b["Name"]
        try:
            region = s3.get_bucket_location(Bucket=name)["LocationConstraint"] or "us-east-1"
            region = "eu-west-1" if region == "EU" else region
            if region not in clients:
                clients[region] = (session.client("s3", region_name=region),
                                   session.client("cloudwatch", region_name=region))
            rs3, cw = clients[region]
            size_gb = latest_metric(cw, name, "BucketSizeBytes", "StandardStorage") / 1024**3
            objects = int(latest_metric(cw, name, "NumberOfObjects", "AllStorageTypes"))
            versioning = rs3.get_bucket_versioning(Bucket=name).get("Status", "Off")
            rules = lifecycle_rules(rs3, name)
            flag = "VERSIONING WITHOUT LIFECYCLE" if versioning == "Enabled" and rules == 0 else ""
            rows.append((name, region, size_gb, objects, versioning, rules, flag))
        except ClientError as e:
            rows.append((name, "?", 0, 0, "?", 0, f"ERROR {e.response['Error']['Code']}"))

    if not rows:
        print("No S3 buckets in this account.")
        return

    rows.sort(key=lambda r: r[2], reverse=True)
    print(f"\n{'BUCKET':40} {'REGION':14} {'SIZE(GB)':>9} {'OBJECTS':>9} {'~$/MO':>7} "
          f"{'VERSION':>9} {'LC':>3}  FLAG")
    for name, region, gb, objs, ver, rules, flag in rows:
        print(f"{name[:40]:40} {region:14} {gb:>9.2f} {objs:>9} {gb * STANDARD_PER_GB:>7.2f} "
              f"{ver:>9} {rules:>3}  {flag}")

    total_gb = sum(r[2] for r in rows)
    print(f"\n{len(rows)} buckets, {total_gb:.2f} GB in STANDARD (~${total_gb * STANDARD_PER_GB:.2f}/month)")
    print("Tip: add a lifecycle rule (move to IA/Glacier, expire noncurrent versions) "
          "to any bucket flagged above.")


if __name__ == "__main__":
    main()
