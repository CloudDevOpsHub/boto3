"""
Show AWS daily costs using Cost Explorer.
Cost Explorer must be enabled. Cost Explorer API calls are billed separately
according to AWS pricing. Uses the default AWS credentials/profile.
"""
from datetime import date, timedelta
import boto3

ce = boto3.client("ce", region_name="us-east-1")  # Cost Explorer endpoint

end = date.today()
start = end - timedelta(days=7)

response = ce.get_cost_and_usage(
    TimePeriod={"Start": start.isoformat(), "End": end.isoformat()},
    Granularity="DAILY",
    Metrics=["UnblendedCost"],
)

print(f"\nAWS DAILY COSTS: {start} to {end - timedelta(days=1)}")
print("-" * 55)

total = 0.0
for day in response["ResultsByTime"]:
    amount = float(day["Total"]["UnblendedCost"]["Amount"])
    unit = day["Total"]["UnblendedCost"]["Unit"]
    total += amount
    print(f'{day["TimePeriod"]["Start"]}: {amount:10.2f} {unit}')

print("-" * 55)
print(f"7-day total: {total:.2f} {unit if response['ResultsByTime'] else ''}")
