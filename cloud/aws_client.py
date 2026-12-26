
import boto3
from botocore.exceptions import BotoCoreError, ClientError


class AWSClient:

    def __init__(self, region="ap-south-1"):
        self.region = region
        self.session = boto3.Session(
            profile_name="opspilot",
            region_name=region
        )

    def test_connection(self):
        try:
            sts = self.session.client("sts")
            identity = sts.get_caller_identity()

            return {
                "connected": True,
                "account": identity["Account"],
                "user_arn": identity["Arn"],
                "region": self.region
            }

        except (BotoCoreError, ClientError) as error:
            return {
                "connected": False,
                "error": str(error)
            }

    def get_ec2_client(self):
        return self.session.client("ec2")

    def get_cloudwatch_client(self):
        return self.session.client("cloudwatch")


if __name__ == "__main__":
    aws = AWSClient()
    result = aws.test_connection()

    print("\nOpsPilot AWS Connection Test")
    print("----------------------------")
    print(result)
