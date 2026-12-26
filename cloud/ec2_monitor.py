
from botocore.exceptions import BotoCoreError, ClientError
from cloud.aws_client import AWSClient


class EC2Monitor:

    def __init__(self):
        self.aws = AWSClient()
        self.ec2 = self.aws.get_ec2_client()

    def get_instances(self):
        try:
            response = self.ec2.describe_instances()

            instances = []

            for reservation in response.get("Reservations", []):
                for instance in reservation.get("Instances", []):
                    instances.append({
                        "instance_id": instance.get("InstanceId"),
                        "instance_type": instance.get("InstanceType"),
                        "state": instance.get("State", {}).get("Name"),
                        "availability_zone": instance.get(
                            "Placement", {}
                        ).get("AvailabilityZone"),
                        "private_ip": instance.get("PrivateIpAddress"),
                        "public_ip": instance.get("PublicIpAddress")
                    })

            return {
                "success": True,
                "count": len(instances),
                "instances": instances
            }

        except (BotoCoreError, ClientError) as error:
            return {
                "success": False,
                "error": str(error)
            }


if __name__ == "__main__":
    monitor = EC2Monitor()
    result = monitor.get_instances()

    print("\nOpsPilot EC2 Monitoring")
    print("-----------------------")
    print(result)
