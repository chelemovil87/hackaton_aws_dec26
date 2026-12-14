#!/usr/bin/env python3
"""Punto de entrada de CDK. Región: AWS_REGION (por defecto eu-west-1). Cuenta: la de las credenciales activas."""
import os

import aws_cdk as cdk

from cloudpos_stack import CloudPosStack

app = cdk.App()
CloudPosStack(
    app,
    "CloudPosStack",
    env=cdk.Environment(
        account=os.getenv("CDK_DEFAULT_ACCOUNT"),
        region=os.getenv("AWS_REGION") or os.getenv("CDK_DEFAULT_REGION") or "eu-north-1",
    ),
    description="CloudPOS multi-tenant POS (CloudFront, S3, ALB, ECS Fargate, RDS PostgreSQL, ElastiCache)",
)
app.synth()
