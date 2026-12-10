#!/usr/bin/env python3
"""
10 - Find Idle NAT Gateways (the #1 surprise bill in lab accounts)
-----------------------------------------------------------------
Use case : NAT Gateway costs ~$0.045/hr (~$33/month) even with ZERO traffic,
           plus data processing. Students create one in a VPC lab and forget it.
           This script checks CloudWatch traffic for the last 7 days and flags idle ones.
Run      : python 10_nat_gateway_cleanup.py --region ap-south-1
           python 10_nat_gateway_cleanup.py --region ap-south-1 --apply
IAM      : ec2:DescribeNatGateways, ec2:DeleteNatGateway, cloudwatch:GetMetricStatistics
"""
import argparse
from datetime import datetime, timedelta, timezone

import boto3

NAT_MONTHLY = 0.045 * 730  # ~$32.85, us-east-1 hourly charge only
IDLE_BYTES = 1 * 1024 * 1024  # < 1 MB in 7 days = idle


def bytes_out_last_7_days(cw, nat_id):
    end = datetime.now(timezone.utc)
    resp = cw.get_metric_statistics(
        Namespace="AWS/NATGateway",
        MetricName="BytesOutToDestination",
        Dimensions=[{"Name": "NatGatewayId", "Value": nat_id}],
        StartTime=end - timedelta(days=7),
        EndTime=end,
        Period=86400,
        Statistics=["Sum"],
    )
    return sum(dp["Sum"] for dp in resp["Datapoints"])


def main():
    parser = argparse.ArgumentParser(description="NAT Gateway idle finder")
    parser.add_argument("--region")
    parser.add_argument("--profile")
    parser.add_argument("--apply", action="store_true", help="Delete selected NAT gateways")
    args = parser.parse_args()

    session = boto3.Session(profile_name=args.profile)
    ec2 = session.client("ec2", region_name=args.region)
    cw = session.client("cloudwatch", region_name=args.region)
    now = datetime.now(timezone.utc)

    nats = []
    for page in ec2.get_paginator("describe_nat_gateways").paginate(
            Filters=[{"Name": "state", "Values": ["available"]}]):
        nats.extend(page["NatGateways"])

    if not nats:
        print("No active NAT Gateways. Good!")
        return

    print(f"\n{'NAT GATEWAY ID':24} {'VPC':22} {'AGE(d)':>7} {'GB OUT(7d)':>11}  STATUS")
    for n in nats:
        sent = bytes_out_last_7_days(cw, n["NatGatewayId"])
        n["Idle"] = sent < IDLE_BYTES
        print(f"{n['NatGatewayId']:24} {n['VpcId']:22} {(now - n['CreateTime']).days:>7} "
              f"{sent / 1024**3:>11.3f}  {'IDLE' if n['Idle'] else 'active'}")

    print(f"\n{len(nats)} NAT Gateway(s) = ~${len(nats) * NAT_MONTHLY:.2f}/month before data charges")
    print(f"Idle: {sum(n['Idle'] for n in nats)}")

    if not args.apply:
        print("Report only. Re-run with --apply to delete.")
        return

    raw = input("\nEnter NAT Gateway IDs to delete (comma separated): ").strip()
    targets = [n for n in nats if n["NatGatewayId"] in {x.strip() for x in raw.split(",")}]
    if not targets or input(f"Delete {len(targets)} NAT Gateway(s)? Private subnets lose "
                            f"internet access. Type 'yes': ") != "yes":
        print("Cancelled.")
        return

    for n in targets:
        ec2.delete_nat_gateway(NatGatewayId=n["NatGatewayId"])
        eips = [a["AllocationId"] for a in n.get("NatGatewayAddresses", []) if a.get("AllocationId")]
        print(f"Deleting {n['NatGatewayId']} (takes ~1 min). Its Elastic IP(s) {eips} stay "
              f"allocated: release them with 09_elastic_ip_cleanup.py")
    print("Also remove the 0.0.0.0/0 -> nat-xxx routes from your private route tables.")


if __name__ == "__main__":
    main()
