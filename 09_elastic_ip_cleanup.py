#!/usr/bin/env python3
"""
09 - Release Unused Elastic IPs
-------------------------------
Use case : Since Feb 2024 AWS charges for EVERY public IPv4 (~$0.005/hr,
           ~$3.6/month each). An Elastic IP not attached to anything is pure waste.
Run      : python 09_elastic_ip_cleanup.py --region ap-south-1
           python 09_elastic_ip_cleanup.py --region ap-south-1 --apply
IAM      : ec2:DescribeAddresses, ec2:ReleaseAddress
"""
import argparse

import boto3

IPV4_MONTHLY = 0.005 * 730  # ~$3.65 per IP per month


def main():
    parser = argparse.ArgumentParser(description="Elastic IP cleanup")
    parser.add_argument("--region")
    parser.add_argument("--profile")
    parser.add_argument("--apply", action="store_true", help="Release unused IPs")
    args = parser.parse_args()

    ec2 = boto3.Session(profile_name=args.profile).client("ec2", region_name=args.region)
    addresses = ec2.describe_addresses()["Addresses"]

    if not addresses:
        print("No Elastic IPs in this region.")
        return

    unused = []
    print(f"\n{'PUBLIC IP':16} {'ALLOCATION ID':28} {'STATUS':10} ATTACHED TO")
    for a in addresses:
        attached = a.get("InstanceId") or a.get("NetworkInterfaceId")
        status = "IN USE" if a.get("AssociationId") else "UNUSED"
        if status == "UNUSED":
            unused.append(a)
        print(f"{a['PublicIp']:16} {a['AllocationId']:28} {status:10} {attached or '-'}")

    print(f"\nTotal IPs: {len(addresses)} (~${len(addresses) * IPV4_MONTHLY:.2f}/month), "
          f"unused: {len(unused)} (~${len(unused) * IPV4_MONTHLY:.2f}/month wasted)")

    if not unused:
        return
    if not args.apply:
        print("Report only. Re-run with --apply to release unused IPs.")
        return

    print("\nWARNING: A released IP is gone for good. If it's in DNS or a whitelist, keep it.")
    raw = input("Enter allocation IDs to release (comma separated) or 'all': ").strip()
    targets = unused if raw.lower() == "all" else [
        a for a in unused if a["AllocationId"] in {x.strip() for x in raw.split(",")}]
    if not targets or input(f"Release {len(targets)} IP(s)? Type 'yes': ") != "yes":
        print("Cancelled.")
        return

    for a in targets:
        ec2.release_address(AllocationId=a["AllocationId"])
        print(f"Released {a['PublicIp']} ({a['AllocationId']})")


if __name__ == "__main__":
    main()
