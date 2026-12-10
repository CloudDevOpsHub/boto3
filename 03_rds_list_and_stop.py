"""
List available RDS DB instances and optionally stop explicitly selected DBs.

Example:
  python 03_rds_list_and_stop.py --region ap-south-1
  python 03_rds_list_and_stop.py --region ap-south-1 --stop my-test-db

Important: RDS stop is temporary. AWS automatically starts a stopped DB after
the service's stop limit (commonly 7 days). Aurora clusters and some RDS
configurations have different stop behavior/limitations.
"""
import argparse
import boto3

parser = argparse.ArgumentParser()
parser.add_argument("--region", default="ap-south-1")
parser.add_argument("--stop", nargs="*", default=[], help="Explicit DB instance identifiers")
args = parser.parse_args()

rds = boto3.client("rds", region_name=args.region)
dbs = rds.describe_db_instances()["DBInstances"]

available = [db for db in dbs if db["DBInstanceStatus"] == "available"]
for db in dbs:
    print(
        f'{db["DBInstanceIdentifier"]} | {db["DBInstanceClass"]} | '
        f'{db["Engine"]} | {db["DBInstanceStatus"]}'
    )

print(f"\nTotal RDS DB instances: {len(dbs)}")
print(f"Available (running) DB instances: {len(available)}")

available_ids = {db["DBInstanceIdentifier"] for db in available}
to_stop = sorted(set(args.stop) & available_ids)
unknown = sorted(set(args.stop) - available_ids)

if unknown:
    print("Not available / not found:", ", ".join(unknown))

for db_id in to_stop:
    confirm = input(f"Type STOP to stop RDS instance {db_id}: ")
    if confirm == "STOP":
        rds.stop_db_instance(DBInstanceIdentifier=db_id)
        print(f"Stop request submitted for {db_id}")
    else:
        print(f"Skipped {db_id}")
