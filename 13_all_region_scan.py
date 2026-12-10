#!/usr/bin/env python3
"""
13 - All-Region Billable Resource Scanner ("Region Leak Finder")
---------------------------------------------------------------
Use case : The console shows ONE region at a time. Classic mistake: you clean up
           Mumbai, but an instance launched in N. Virginia during a tutorial keeps
           billing. This scans ALL enabled regions in parallel.
Run      : python 13_all_region_scan.py
IAM      : ec2:Describe*, rds:DescribeDBInstances, elasticloadbalancing:DescribeLoadBalancers,
           eks:ListClusters  (the AWS managed policy ReadOnlyAccess covers all of this)
"""
import argparse
from concurrent.futures import ThreadPoolExecutor

import boto3
from botocore.exceptions import ClientError

COLUMNS = ["ec2", "rds", "nat", "lb", "eks", "ebs_free", "eip"]


def count(client, op, key, **kwargs):
    return sum(len(page[key]) for page in client.get_paginator(op).paginate(**kwargs))


def scan_region(profile, region):
    # boto3 Sessions are not thread-safe -> one session per thread
    session = boto3.Session(profile_name=profile, region_name=region)
    result = {"region": region}
    try:
        ec2 = session.client("ec2")
        result["ec2"] = sum(
            len(r["Instances"])
            for page in ec2.get_paginator("describe_instances").paginate(
                Filters=[{"Name": "instance-state-name", "Values": ["running"]}])
            for r in page["Reservations"])
        result["ebs_free"] = count(ec2, "describe_volumes", "Volumes",
                                   Filters=[{"Name": "status", "Values": ["available"]}])
        result["nat"] = count(ec2, "describe_nat_gateways", "NatGateways",
                              Filter=[{"Name": "state", "Values": ["available"]}])
        result["eip"] = len(ec2.describe_addresses()["Addresses"])

        rds = session.client("rds")
        result["rds"] = sum(
            1 for page in rds.get_paginator("describe_db_instances").paginate()
            for db in page["DBInstances"] if db["DBInstanceStatus"] == "available")

        result["lb"] = count(session.client("elbv2"), "describe_load_balancers", "LoadBalancers")
        result["eks"] = count(session.client("eks"), "list_clusters", "clusters")
    except ClientError as e:
        result["error"] = e.response["Error"]["Code"]
    return result


def main():
    parser = argparse.ArgumentParser(description="Scan all regions for billable resources")
    parser.add_argument("--profile")
    args = parser.parse_args()

    ec2 = boto3.Session(profile_name=args.profile).client("ec2", region_name="us-east-1")
    regions = sorted(r["RegionName"] for r in ec2.describe_regions()["Regions"])
    print(f"Scanning {len(regions)} regions...")

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(lambda r: scan_region(args.profile, r), regions))

    header = f"\n{'REGION':16}" + "".join(f"{c.upper():>9}" for c in COLUMNS)
    print(header)
    print("-" * len(header))
    totals = dict.fromkeys(COLUMNS, 0)
    for r in results:
        if "error" in r:
            print(f"{r['region']:16} skipped ({r['error']})")
            continue
        if any(r.get(c, 0) for c in COLUMNS):
            print(f"{r['region']:16}" + "".join(f"{r.get(c, 0):>9}" for c in COLUMNS))
            for c in COLUMNS:
                totals[c] += r.get(c, 0)
    print("-" * len(header))
    print(f"{'TOTAL':16}" + "".join(f"{totals[c]:>9}" for c in COLUMNS))
    print("\nLegend: ec2=running, rds=available, nat=NAT GW, lb=ALB/NLB, "
          "eks=clusters, ebs_free=unattached volumes, eip=Elastic IPs")
    if not any(totals.values()):
        print("All regions clean. Zero billable compute found.")


if __name__ == "__main__":
    main()
