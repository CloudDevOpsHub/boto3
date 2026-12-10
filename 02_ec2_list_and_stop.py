"""
List running EC2 instances. Stop only IDs explicitly supplied on the command line.

Examples:
  python 02_ec2_list_and_stop.py
  python 02_ec2_list_and_stop.py --stop i-0123456789abcdef0 i-0abcdef1234567890
Stopping an instance can interrupt workloads. EBS, Elastic IP, snapshots and
other attached resources may continue to incur charges.
"""
import argparse
import boto3

parser = argparse.ArgumentParser()
parser.add_argument("--region", default="ap-south-1")
parser.add_argument("--stop", nargs="*", default=[], help="Explicit EC2 instance IDs to stop")
args = parser.parse_args()

ec2 = boto3.client("ec2", region_name=args.region)
instances = ec2.describe_instances(
    Filters=[{"Name": "instance-state-name", "Values": ["running"]}]
)["Reservations"]

running = []
for reservation in instances:
    for item in reservation["Instances"]:
        running.append(item)
        name = next((t["Value"] for t in item.get("Tags", []) if t["Key"] == "Name"), "-")
        print(f'{item["InstanceId"]} | {name} | {item["InstanceType"]} | {item["State"]["Name"]}')

print(f"\nRunning EC2 instances: {len(running)}")

running_ids = {item["InstanceId"] for item in running}
to_stop = sorted(set(args.stop) & running_ids)
unknown = sorted(set(args.stop) - running_ids)

if unknown:
    print("Not running / not found in this region:", ", ".join(unknown))

if to_stop:
    confirm = input(f"Type STOP to stop {', '.join(to_stop)}: ")
    if confirm == "STOP":
        ec2.stop_instances(InstanceIds=to_stop)
        print("Stop request submitted.")
    else:
        print("Cancelled. No instances were stopped.")
else:
    print("No stop action requested. Use --stop with exact instance IDs.")
