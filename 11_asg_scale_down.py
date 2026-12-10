#!/usr/bin/env python3
"""
11 - Scale Auto Scaling Groups to Zero (and Restore Later)
----------------------------------------------------------
Use case : Stopping an instance inside an ASG doesn't work - the ASG just launches
           a new one. The right way: set Min/Desired to 0. This script SAVES the
           original capacity in a tag so you can restore it with one command.
Run      : python 11_asg_scale_down.py list
           python 11_asg_scale_down.py down --names dev-web-asg dev-worker-asg
           python 11_asg_scale_down.py up   --names dev-web-asg dev-worker-asg
IAM      : autoscaling:DescribeAutoScalingGroups, autoscaling:UpdateAutoScalingGroup,
           autoscaling:CreateOrUpdateTags, autoscaling:DeleteTags
Note     : For EKS managed node groups, scale with the EKS API (eks update-nodegroup-config).
"""
import argparse

import boto3

SAVE_TAG = "cdh:original-capacity"  # value format: "min,max,desired"


def get_groups(client, names):
    kwargs = {"AutoScalingGroupNames": names} if names else {}
    groups = []
    for page in client.get_paginator("describe_auto_scaling_groups").paginate(**kwargs):
        groups.extend(page["AutoScalingGroups"])
    return groups


def saved_capacity(group):
    return next((t["Value"] for t in group.get("Tags", []) if t["Key"] == SAVE_TAG), None)


def main():
    parser = argparse.ArgumentParser(description="Scale ASGs down to 0 and back")
    parser.add_argument("action", choices=["list", "down", "up"])
    parser.add_argument("--names", nargs="*", help="ASG names")
    parser.add_argument("--all", action="store_true", help="Apply to ALL ASGs in region")
    parser.add_argument("--region")
    parser.add_argument("--profile")
    args = parser.parse_args()

    asg = boto3.Session(profile_name=args.profile).client("autoscaling", region_name=args.region)

    if args.action != "list" and not (args.names or args.all):
        parser.error("down/up need --names or --all")

    groups = get_groups(asg, args.names)
    if not groups:
        print("No Auto Scaling Groups found.")
        return

    if args.action == "list":
        print(f"\n{'ASG NAME':36} {'MIN':>4} {'MAX':>4} {'DESIRED':>8} {'RUNNING':>8}  SAVED")
        for g in groups:
            print(f"{g['AutoScalingGroupName'][:36]:36} {g['MinSize']:>4} {g['MaxSize']:>4} "
                  f"{g['DesiredCapacity']:>8} {len(g['Instances']):>8}  {saved_capacity(g) or '-'}")
        return

    names = ", ".join(g["AutoScalingGroupName"] for g in groups)
    if input(f"Scale {args.action.upper()}: {names}\nType 'yes': ") != "yes":
        print("Cancelled.")
        return

    for g in groups:
        name = g["AutoScalingGroupName"]
        if args.action == "down":
            if g["DesiredCapacity"] == 0 and g["MinSize"] == 0:
                print(f"{name}: already at 0, skipping")
                continue
            asg.create_or_update_tags(Tags=[{
                "ResourceId": name, "ResourceType": "auto-scaling-group", "Key": SAVE_TAG,
                "Value": f"{g['MinSize']},{g['MaxSize']},{g['DesiredCapacity']}",
                "PropagateAtLaunch": False}])
            asg.update_auto_scaling_group(AutoScalingGroupName=name, MinSize=0, DesiredCapacity=0)
            print(f"{name}: {g['DesiredCapacity']} -> 0 instances (capacity saved in tag)")
        else:
            saved = saved_capacity(g)
            if not saved:
                print(f"{name}: no saved capacity tag, skipping")
                continue
            mn, mx, desired = (int(x) for x in saved.split(","))
            asg.update_auto_scaling_group(AutoScalingGroupName=name, MinSize=mn,
                                          MaxSize=mx, DesiredCapacity=desired)
            asg.delete_tags(Tags=[{"ResourceId": name, "ResourceType": "auto-scaling-group",
                                   "Key": SAVE_TAG}])
            print(f"{name}: restored to min={mn} max={mx} desired={desired}")


if __name__ == "__main__":
    main()
