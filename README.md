# AWS Boto3 Cost & Resource Automation — 15 Scripts

## Scripts
1. `01_daily_aws_billing.py` — daily AWS spend for the last 7 days using Cost Explorer.
2. `02_ec2_list_and_stop.py` — list running EC2 instances; stop only explicitly selected IDs.
3. `03_rds_list_and_stop.py` — list RDS DB instances; stop only explicitly selected DB identifiers.
4. `04_billable_resource_inventory.py` — count common resources in one region.
5. `05_cost_optimization_audit.py` — report unattached EBS, unassociated Elastic IPs, NAT Gateways and Load Balancers.

## Setup
```bash
python -m pip install boto3
aws configure
aws sts get-caller-identity
```

Use an AWS IAM role/profile with least-privilege permissions. Do not hardcode access keys.

## Run
```bash
python 01_daily_aws_billing.py
python 02_ec2_list_and_stop.py --region ap-south-1
python 02_ec2_list_and_stop.py --region ap-south-1 --stop i-0123456789abcdef0
python 03_rds_list_and_stop.py --region ap-south-1
python 03_rds_list_and_stop.py --region ap-south-1 --stop my-test-db
python 04_billable_resource_inventory.py --region ap-south-1
python 05_cost_optimization_audit.py --region ap-south-1
```

## Important learning and safety notes
- Scripts 2 and 3 perform stop actions only when exact resource IDs are supplied and the operator types `STOP`.
- Stop is not the same as delete. EBS volumes, snapshots, Elastic IPs, NAT Gateways, Load Balancers and other resources can continue to cost money.
- RDS stop is temporary; AWS may automatically restart a stopped DB after its stop limit (commonly 7 days). Check current RDS documentation for engine/configuration-specific behavior.
- Script 4 counts selected common resources, not every AWS service and not a complete billing estimate.
- Script 5 is report-only. Review dependencies and owners before deleting anything.
- Cost Explorer data can be delayed and is not a real-time meter. The end date in Cost Explorer is exclusive.
- Run inventory scripts separately in each region where you operate resources.
- For production use, add logging, exception handling, pagination where applicable, tagging/owner filters, and approval workflows.

## IAM permissions (starting point)
Grant only the actions needed for the script being taught:
- Billing: `ce:GetCostAndUsage`
- EC2 inventory: `ec2:DescribeInstances`, `ec2:DescribeVolumes`, `ec2:DescribeAddresses`, `ec2:DescribeNatGateways`, `ec2:DescribeRegions`
- EC2 stop: `ec2:StopInstances`
- RDS inventory: `rds:DescribeDBInstances`
- RDS stop: `rds:StopDBInstance`
- Load balancer inventory: `elasticloadbalancing:DescribeLoadBalancers`


-----------------------------------------------

# AWS Cost Control with Python boto3 — Scripts 06 to 15

These 10 scripts continue scripts 01–05 (billing, EC2, RDS, inventory, cost report).
Each one is a standalone file with one real cost problem it solves.

| # | Script | Real-world use case | Demo "wow" moment |
|---|--------|--------------------|-------------------|
| 06 | `06_cost_by_service.py` | Month-to-date cost per service + month-end forecast | ASCII bar chart showing which service is eating the bill |
| 07 | `07_create_budget_alert.py` | Create a monthly budget with email alerts (50% / 80% / 100% forecast) | First guardrail for any new account |
| 08 | `08_ebs_unattached_cleanup.py` | Find EBS volumes left behind after terminating EC2 and delete them (with optional snapshot backup) | "Terminated EC2, still paying for disk" |
| 09 | `09_elastic_ip_cleanup.py` | Release unused Elastic IPs (all public IPv4 billed since Feb 2024) | ~$3.6/month per idle IP |
| 10 | `10_nat_gateway_cleanup.py` | Find idle NAT Gateways using 7-day CloudWatch traffic, delete selected | ~$33/month even with zero traffic |
| 11 | `11_asg_scale_down.py` | Scale Auto Scaling Groups to 0 and restore later (capacity saved in a tag) | "Why does my stopped EC2 keep coming back?" |
| 12 | `12_ec2_office_hours_scheduler.py` | Stop/start EC2 tagged `AutoStop=true`, runs locally or as a Lambda | Office-hours only = ~67% EC2 saving |
| 13 | `13_all_region_scan.py` | Scan ALL regions in parallel for running EC2, RDS, NAT, LB, EKS, EBS, EIP | Finds the forgotten instance in another region |
| 14 | `14_cloudwatch_logs_retention.py` | Find "Never Expire" log groups and set retention | Hidden cost that grows forever |
| 15 | `15_s3_storage_report.py` | Bucket size, objects, est. cost; flags versioning without lifecycle | No object listing needed, uses CloudWatch metrics |

## Setup

```bash
pip install boto3
aws configure                 # or: aws configure --profile demo
python 13_all_region_scan.py  # safe, read-only: a good first demo
```

Common flags: `--region ap-south-1`, `--profile demo`

## Safety design (worth explaining to students)

- **Report-only by default.** Nothing is changed unless you pass `--apply`.
- **Two-step confirmation.** Pick the IDs, then type `yes`.
- **Undo paths.** `--snapshot` before EBS delete; ASG capacity saved in a tag; scheduler has `--dry-run`.
- Prices are approximate us-east-1 rates, used for estimates only. Check Cost Explorer for real numbers.

## Suggested demo flow (about 45 min)

1. `07` create budget → `06` see where money goes
2. `13` scan all regions → find leftovers
3. `08`, `09`, `10` clean up the leftovers
4. `11`, `12` prevent waste going forward (scale to zero + scheduler)
5. `14`, `15` hidden storage costs

## Minimal IAM policy (lab use)

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": [
      "ce:GetCostAndUsage", "ce:GetCostForecast",
      "budgets:ViewBudget", "budgets:ModifyBudget", "sts:GetCallerIdentity",
      "ec2:Describe*", "ec2:DeleteVolume", "ec2:CreateSnapshot", "ec2:CreateTags",
      "ec2:ReleaseAddress", "ec2:DeleteNatGateway", "ec2:StopInstances", "ec2:StartInstances",
      "autoscaling:Describe*", "autoscaling:UpdateAutoScalingGroup",
      "autoscaling:CreateOrUpdateTags", "autoscaling:DeleteTags",
      "rds:DescribeDBInstances", "elasticloadbalancing:DescribeLoadBalancers", "eks:ListClusters",
      "logs:DescribeLogGroups", "logs:PutRetentionPolicy",
      "s3:ListAllMyBuckets", "s3:GetBucketLocation", "s3:GetLifecycleConfiguration",
      "s3:GetBucketVersioning", "cloudwatch:GetMetricStatistics"
    ],
    "Resource": "*"
  }]
}
```

## Ideas for the next level
