"""Infraestructura de CloudPOS en AWS.

    CloudFront ─┬─ /*        → S3 (frontend estático)
                └─ /api/*, /ws/* → ALB → ECS Fargate (FastAPI) ─┬─ RDS PostgreSQL 16 (Row-Level Security)
                                                                └─ ElastiCache Redis (eventos en tiempo real)

Sin NAT Gateway: las tareas de Fargate van en subredes públicas (con IP pública, solo para salir a ECR y Secrets Manager;
su grupo de seguridad solo admite tráfico del ALB). RDS y Redis están en subredes aisladas, sin salida a internet.
"""
from pathlib import Path

from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    Stack,
    aws_cloudfront as cloudfront,
    aws_cloudfront_origins as origins,
    aws_ec2 as ec2,
    aws_ecr_assets as ecr_assets,
    aws_ecs as ecs,
    aws_ecs_patterns as ecs_patterns,
    aws_elasticache as elasticache,
    aws_logs as logs,
    aws_rds as rds,
    aws_s3 as s3,
    aws_s3_deployment as s3deploy,
    aws_secretsmanager as secretsmanager,
)
from constructs import Construct

ROOT = Path(__file__).resolve().parents[2]


class CloudPosStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Contexto: `-c service_count=0` crea la infraestructura sin tareas (primer despliegue, antes de preparar la base de datos).
        service_count = int(self.node.try_get_context("service_count") or 2)
        demo_users = str(self.node.try_get_context("demo_users") or "1")
        dist_dir = ROOT / "frontend" / "dist"
        if not (dist_dir / "index.html").exists():
            raise RuntimeError("Falta frontend/dist: compila el front antes (deploy/deploy.sh lo hace)")

        # ---------- Red ----------
        vpc = ec2.Vpc(
            self, "Vpc", max_azs=2, nat_gateways=0,
            subnet_configuration=[
                ec2.SubnetConfiguration(name="public", subnet_type=ec2.SubnetType.PUBLIC, cidr_mask=24),
                ec2.SubnetConfiguration(name="data", subnet_type=ec2.SubnetType.PRIVATE_ISOLATED, cidr_mask=24),
            ],
        )
        app_sg = ec2.SecurityGroup(self, "AppSg", vpc=vpc, description="API and database init tasks")
        db_sg = ec2.SecurityGroup(self, "DbSg", vpc=vpc, description="RDS PostgreSQL", allow_all_outbound=False)
        redis_sg = ec2.SecurityGroup(self, "RedisSg", vpc=vpc, description="ElastiCache Redis", allow_all_outbound=False)
        db_sg.add_ingress_rule(app_sg, ec2.Port.tcp(5432), "PostgreSQL from the API")
        redis_sg.add_ingress_rule(app_sg, ec2.Port.tcp(6379), "Redis from the API")

        # ---------- Datos ----------
        database = rds.DatabaseInstance(
            self, "Database",
            engine=rds.DatabaseInstanceEngine.postgres(version=rds.PostgresEngineVersion.VER_16),
            instance_type=ec2.InstanceType.of(ec2.InstanceClass.BURSTABLE4_GRAVITON, ec2.InstanceSize.MICRO),
            vpc=vpc, vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED),
            security_groups=[db_sg], publicly_accessible=False, multi_az=False,
            credentials=rds.Credentials.from_generated_secret("cloudpos_admin"),  # administrador: solo lo usa la tarea de preparación
            database_name="cloudpos", allocated_storage=20, storage_type=rds.StorageType.GP3, storage_encrypted=True,
            backup_retention=Duration.days(1), delete_automated_backups=True,
            removal_policy=RemovalPolicy.DESTROY, deletion_protection=False,
        )

        redis_subnets = elasticache.CfnSubnetGroup(
            self, "RedisSubnets", description="CloudPOS Redis",
            subnet_ids=vpc.select_subnets(subnet_type=ec2.SubnetType.PRIVATE_ISOLATED).subnet_ids,
        )
        redis = elasticache.CfnReplicationGroup(
            self, "Redis", replication_group_description="CloudPOS realtime events between API instances",
            engine="redis", engine_version="7.1", cache_node_type="cache.t4g.micro",
            num_cache_clusters=1, automatic_failover_enabled=False,
            cache_subnet_group_name=redis_subnets.ref, security_group_ids=[redis_sg.security_group_id],
        )
        redis.add_resource_dependency(redis_subnets)

        # ---------- Secretos (nunca en el repositorio ni en variables en claro) ----------
        app_db_password = secretsmanager.Secret(
            self, "AppDbPassword", description="Password of the cloudpos_app role (not the owner, so RLS always applies)",
            generate_secret_string=secretsmanager.SecretStringGenerator(password_length=32, exclude_punctuation=True),
        )
        jwt_secret = secretsmanager.Secret(
            self, "JwtSecret", description="JWT signing key",
            generate_secret_string=secretsmanager.SecretStringGenerator(password_length=64, exclude_punctuation=True),
        )

        # ---------- API en ECS Fargate ----------
        image = ecs.ContainerImage.from_docker_image_asset(
            ecr_assets.DockerImageAsset(self, "ApiImage", directory=str(ROOT / "backend"), platform=ecr_assets.Platform.LINUX_AMD64)
        )
        cluster = ecs.Cluster(self, "Cluster", vpc=vpc)
        db_env = {
            "DB_HOST": database.instance_endpoint.hostname,
            "DB_PORT": "5432",
            "DB_NAME": "cloudpos",
            "DB_USER": "cloudpos_app",
        }
        service = ecs_patterns.ApplicationLoadBalancedFargateService(
            self, "Api", cluster=cluster, cpu=512, memory_limit_mib=1024, desired_count=max(service_count, 1),  # las versiones nuevas de CDK rechazan 0; se ajusta justo debajo
            task_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC), assign_public_ip=True,
            security_groups=[app_sg], public_load_balancer=True, listener_port=80, idle_timeout=Duration.seconds(300),
            min_healthy_percent=100, max_healthy_percent=200,
            circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True),
            task_image_options=ecs_patterns.ApplicationLoadBalancedTaskImageOptions(
                image=image, container_port=8000,
                environment={**db_env, "REDIS_URL": f"redis://{redis.attr_primary_end_point_address}:6379/0",
                             "ENVIRONMENT": "production", "DEMO_USERS": demo_users},
                secrets={
                    "DB_PASSWORD": ecs.Secret.from_secrets_manager(app_db_password),
                    "JWT_SECRET": ecs.Secret.from_secrets_manager(jwt_secret),
                },
                log_driver=ecs.LogDrivers.aws_logs(stream_prefix="api", log_retention=logs.RetentionDays.ONE_WEEK),
            ),
        )
        # Primer despliegue: sin tareas hasta preparar la base de datos (override sobre el recurso L1 de ECS)
        service.service.node.default_child.desired_count = service_count
        service.service.node.add_dependency(redis)
        service.target_group.configure_health_check(path="/api/health", healthy_threshold_count=2, interval=Duration.seconds(15), timeout=Duration.seconds(5))
        service.target_group.set_attribute("deregistration_delay.timeout_seconds", "10")

        # Tarea puntual (se lanza desde deploy.sh): crea el esquema en RDS vacío y, si se pide, los datos de ejemplo.
        init_logs = logs.LogGroup(self, "InitLogs", retention=logs.RetentionDays.ONE_WEEK, removal_policy=RemovalPolicy.DESTROY)
        init_task = ecs.FargateTaskDefinition(self, "InitTask", cpu=512, memory_limit_mib=1024)
        init_task.add_container(
            "init", image=image, command=["python", "-m", "app.db_init", "--demo-data"],
            environment=db_env,
            secrets={
                "DB_PASSWORD": ecs.Secret.from_secrets_manager(app_db_password),
                "DB_ADMIN_USER": ecs.Secret.from_secrets_manager(database.secret, "username"),
                "DB_ADMIN_PASSWORD": ecs.Secret.from_secrets_manager(database.secret, "password"),
            },
            logging=ecs.LogDrivers.aws_logs(stream_prefix="init", log_group=init_logs),
        )

        # ---------- Frontend: S3 privado + CloudFront (un solo dominio para front, API y WebSocket) ----------
        bucket = s3.Bucket(
            self, "Site", block_public_access=s3.BlockPublicAccess.BLOCK_ALL, enforce_ssl=True,
            removal_policy=RemovalPolicy.DESTROY, auto_delete_objects=True,
        )
        spa_fallback = cloudfront.Function(
            self, "SpaFallback", runtime=cloudfront.FunctionRuntime.JS_2_0,
            comment="SPA routes without extension to index.html. Default behavior only, API 404s are untouched.",
            code=cloudfront.FunctionCode.from_inline(
                "function handler(event) { var r = event.request; if (r.uri.indexOf('.') === -1) { r.uri = '/index.html'; } return r; }"
            ),
        )
        api_origin = origins.LoadBalancerV2Origin(
            service.load_balancer, protocol_policy=cloudfront.OriginProtocolPolicy.HTTP_ONLY,
            read_timeout=Duration.seconds(60), keepalive_timeout=Duration.seconds(60),
        )
        dynamic = dict(
            origin=api_origin, viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
            allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
            cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
            origin_request_policy=cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
        )
        distribution = cloudfront.Distribution(
            self, "Cdn", comment="CloudPOS", default_root_object="index.html", price_class=cloudfront.PriceClass.PRICE_CLASS_100,
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.S3BucketOrigin.with_origin_access_control(bucket),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                function_associations=[cloudfront.FunctionAssociation(function=spa_fallback, event_type=cloudfront.FunctionEventType.VIEWER_REQUEST)],
            ),
            additional_behaviors={"/api/*": cloudfront.BehaviorOptions(**dynamic), "/ws/*": cloudfront.BehaviorOptions(**dynamic)},
        )
        s3deploy.BucketDeployment(
            self, "SiteFiles", sources=[s3deploy.Source.asset(str(dist_dir))], destination_bucket=bucket,
            distribution=distribution, distribution_paths=["/*"],
        )

        # ---------- Salidas que lee deploy.sh ----------
        CfnOutput(self, "SiteUrl", value=f"https://{distribution.distribution_domain_name}")
        CfnOutput(self, "ClusterName", value=cluster.cluster_name)
        CfnOutput(self, "ServiceName", value=service.service.service_name)
        CfnOutput(self, "InitTaskDefinition", value=init_task.task_definition_arn)
        CfnOutput(self, "InitLogGroup", value=init_logs.log_group_name)
        CfnOutput(self, "AppSubnets", value=",".join(vpc.select_subnets(subnet_type=ec2.SubnetType.PUBLIC).subnet_ids))
        CfnOutput(self, "AppSecurityGroup", value=app_sg.security_group_id)
        CfnOutput(self, "AlbUrl", value=f"http://{service.load_balancer.load_balancer_dns_name}")
