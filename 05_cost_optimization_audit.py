"""
Find common resources worth reviewing for possible cost savings.
This script is REPORT-ONLY: it does not stop or delete anything.
Run once per region; extend the region list if required.
"""
import argparse
import boto3

parser = argparse.ArgumentParser()
parser.add_argument("--region", default="ap-south-1")
args = parser.parse_args()
region = args.region

ec2 = boto3.client("ec2", region_name=region)
elbv2 = boto3.client("elbv2", region_name=region)

# EBS volumes in 'available' state are not attached to an instance.
unused_volumes = [
    v for v in ec2.describe_volumes()["Volumes"] if v["State"] == "available"
]

# Elastic IPs not associated with an instance or network interface.
unused_eips = [
    a for a in ec2.describe_addresses()["Addresses"]
    if "AssociationId" not in a
]

# NAT Gateways can incur hourly and data-processing charges while provisioned.
nat_gateways = ec2.describe_nat_gateways(
    Filter=[{"Name": "state", "Values": ["available"]}]
)["NatGateways"]

# Load balancers can incur hourly and capacity/data charges.
load_balancers = elbv2.describe_load_balancers()["LoadBalancers"]

print(f"\nCOST OPTIMIZATION REVIEW — {region}")
print("=" * 58)

print(f"\nUnattached EBS volumes: {len(unused_volumes)}")
for v in unused_volumes:
    print(f'  {v["VolumeId"]} | {v["Size"]} GiB | {v["VolumeType"]}')

print(f"\nUnassociated Elastic IPs: {len(unused_eips)}")
for a in unused_eips:
    print(f'  {a.get("PublicIp", "-")} | {a.get("AllocationId", "-")}')

print(f"\nAvailable NAT Gateways: {len(nat_gateways)}")
for n in nat_gateways:
    print(f'  {n["NatGatewayId"]} | {n["VpcId"]} | {n["SubnetId"]}')

print(f"\nLoad Balancers: {len(load_balancers)}")
for lb in load_balancers:
    print(f'  {lb["LoadBalancerName"]} | {lb["Type"]} | {lb["State"]["Code"]}')

print("\nNo resources were modified. Verify ownership, dependencies and traffic")
print("before taking action. Deleting NAT Gateways, EIPs, EBS or LBs can break apps.")
