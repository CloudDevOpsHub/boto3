"""
Count common AWS resources in one region. This is an inventory, not a bill estimate.
Some resources are billable even when idle; exact charges depend on configuration.
"""
import argparse
import boto3

parser = argparse.ArgumentParser()
parser.add_argument("--region", default="ap-south-1")
args = parser.parse_args()
region = args.region

ec2 = boto3.client("ec2", region_name=region)
rds = boto3.client("rds", region_name=region)
elbv2 = boto3.client("elbv2", region_name=region)

reservations = ec2.describe_instances()["Reservations"]
instances = [i for r in reservations for i in r["Instances"]]
running_ec2 = [i for i in instances if i["State"]["Name"] == "running"]

volumes = ec2.describe_volumes()["Volumes"]
unattached_volumes = [v for v in volumes if v["State"] == "available"]

addresses = ec2.describe_addresses()["Addresses"]
allocated_eips = len(addresses)
unassociated_eips = [a for a in addresses if "AssociationId" not in a]

dbs = rds.describe_db_instances()["DBInstances"]
running_rds = [d for d in dbs if d["DBInstanceStatus"] == "available"]

nat_gateways = ec2.describe_nat_gateways(
    Filter=[{"Name": "state", "Values": ["available", "pending"]}]
)["NatGateways"]

load_balancers = elbv2.describe_load_balancers()["LoadBalancers"]

print(f"\nAWS RESOURCE INVENTORY — {region}")
print("-" * 48)
print(f"EC2 instances (all states):       {len(instances)}")
print(f"EC2 instances running:            {len(running_ec2)}")
print(f"RDS DB instances (all states):    {len(dbs)}")
print(f"RDS DB instances available:       {len(running_rds)}")
print(f"EBS volumes (all states):         {len(volumes)}")
print(f"EBS volumes unattached:           {len(unattached_volumes)}")
print(f"Elastic IPs allocated:            {allocated_eips}")
print(f"Elastic IPs not associated:       {len(unassociated_eips)}")
print(f"NAT Gateways (available/pending): {len(nat_gateways)}")
print(f"Application/Network LBs:          {len(load_balancers)}")
print("-" * 48)
print("Review resources before deleting or stopping anything.")
