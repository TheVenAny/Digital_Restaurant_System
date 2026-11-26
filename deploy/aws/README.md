# AWS production deployment

This is the approved production path for the initial release. It uses:

- Amazon ECS on Fargate for separate API and worker services
- an Application Load Balancer (ALB) with HTTPS for the API and WebSockets
- Amazon RDS for PostgreSQL in private subnets with automated backups
- Amazon ElastiCache for Redis in private subnets with TLS and authentication
- AWS Secrets Manager for database, Redis, JWT, payment, messaging, and map credentials
- CloudWatch Logs, metrics, alarms, and an external HTTPS availability check
- Amazon S3 and CloudFront for Flutter web
- the Apple App Store and Google Play for signed Flutter mobile releases

The API, worker, and migration task use the same immutable backend image. Never deploy
the `latest` tag; use a Git commit SHA or another immutable release identifier.

## 1. One-time infrastructure

Provision these resources through the organization's infrastructure repository or approved
AWS process:

1. A VPC spanning at least two Availability Zones. Put the ALB in public subnets and ECS,
   RDS, and ElastiCache in private subnets. Do not assign public IPs to ECS tasks.
2. PostgreSQL 16 on RDS with storage encryption, deletion protection, automated backups,
   Multi-AZ for production, and a security group accepting port 5432 only from ECS.
3. Redis 7 on ElastiCache with in-transit and at-rest encryption, authentication enabled,
   automatic failover, and a security group accepting port 6379 only from ECS.
4. An ECR repository for the backend image and an ECS cluster with Container Insights.
5. Three CloudWatch log groups: `/restaurant/production/api`,
   `/restaurant/production/worker`, and `/restaurant/production/migration`. Set an approved
   retention period instead of retaining logs forever.
6. An internet-facing HTTPS ALB. Redirect HTTP to HTTPS, forward API and WebSocket traffic to
   port 8000, and use `/api/v1/ready` as the target-group health check. Use sticky sessions
   only if later testing proves they are needed; Redis carries event fan-out between tasks.
7. A private S3 bucket and CloudFront distribution for `client/flutter/build/web`. Configure
   the distribution's origin access control and single-page-app fallback to `index.html`.
8. DNS names such as `api.example.com` and `app.example.com`, with ACM certificates in the
   required regions.

The ECS execution role needs ECR pull, CloudWatch Logs, and `secretsmanager:GetSecretValue`
for the application secret. The task role starts with no AWS permissions and receives only
permissions required by a concrete provider integration.

## 2. Environment and secrets

Copy `env.production.example` into the CI/CD system and replace the example identifiers.
It contains only non-secret values and secret ARNs.

Create one Secrets Manager JSON secret named `restaurant/production/app` with these keys:

```json
{
  "DATABASE_URL": "postgresql+psycopg://USER:PASSWORD@RDS_HOST:5432/restaurant?sslmode=require",
  "REDIS_URL": "rediss://default:PASSWORD@REDIS_HOST:6379/0",
  "JWT_SECRET": "AT_LEAST_32_RANDOM_BYTES",
  "STRIPE_SECRET_KEY": "PROVIDER_VALUE",
  "STRIPE_WEBHOOK_SECRET": "PROVIDER_VALUE",
  "MESSAGING_API_KEY": "PROVIDER_VALUE",
  "MAPS_API_KEY": "PROVIDER_VALUE"
}
```

Never place the JSON above, `.env` files, service-account files, signing keys, or provider
credentials in Git, Docker build arguments, Flutter `--dart-define` values, or CloudWatch
logs. Flutter contains only the public API origin. Provider calls and credentials remain on
the backend.

Rotate a credential by writing a new Secrets Manager version, testing it in a non-production
environment, and forcing new API and worker deployments. Keep the prior version available
until the rollout is healthy. Configure provider webhook endpoints at:

```text
https://api.example.com/api/v1/webhooks/payments/stripe
```

Use the exact webhook path exposed in `/openapi.json` if the provider route changes.

For order emails and texts, set `MESSAGING_WEBHOOK_URL` to the HTTPS messaging gateway and
`MESSAGING_PUBLIC_API_BASE_URL` to the public API URL including `/api/v1`. The worker uses
`MESSAGING_API_KEY` from the application secret. The gateway must support the idempotency protocol
in the [quickstart](../../specs/001-restaurant-digital-platform/quickstart.md#test-optional-email-and-text-updates).

## 3. Build and publish the backend

Run tests before producing the release image. From the repository root:

```sh
cd backend
python -m pytest tests
cd ../client/flutter
flutter analyze
flutter test
cd ../..
```

Build the same image for the API, worker, and migration task, then push it with an immutable
tag:

```sh
export AWS_REGION=us-east-1
export AWS_ACCOUNT_ID=123456789012
export BACKEND_REPOSITORY=restaurant-backend
export RELEASE_SHA="$(git rev-parse HEAD)"
export BACKEND_IMAGE="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${BACKEND_REPOSITORY}:${RELEASE_SHA}"

aws ecr get-login-password --region "$AWS_REGION" \
  | docker login --username AWS --password-stdin \
    "${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"
docker build --platform linux/amd64 -f deploy/docker/Dockerfile.api -t "$BACKEND_IMAGE" .
docker push "$BACKEND_IMAGE"
```

Record the image digest from ECR in the release evidence.

## 4. Render and register ECS task definitions

Export the non-secret variables from `env.production.example`, plus `BACKEND_IMAGE`. Render
the checked-in templates to a temporary directory so generated definitions are not committed:

```sh
set -a
. deploy/aws/env.production.example
set +a
export BACKEND_IMAGE

python3 deploy/aws/render_task_definitions.py \
  --output-directory /tmp/restaurant-release

aws ecs register-task-definition \
  --cli-input-json file:///tmp/restaurant-release/api-task-definition.json
aws ecs register-task-definition \
  --cli-input-json file:///tmp/restaurant-release/worker-task-definition.json
aws ecs register-task-definition \
  --cli-input-json file:///tmp/restaurant-release/migration-task-definition.json
```

Review the rendered files before registration. They should contain secret ARNs, never secret
values.

## 5. Run migrations before application rollout

Take or verify an RDS snapshot, review the Alembic upgrade, and run the newly registered
`restaurant-migration` task in the same private subnets and security group as the API. For
example:

```sh
aws ecs run-task \
  --cluster "$ECS_CLUSTER" \
  --launch-type FARGATE \
  --task-definition restaurant-migration \
  --network-configuration \
  "awsvpcConfiguration={subnets=[${PRIVATE_SUBNET_IDS}],securityGroups=[${API_SECURITY_GROUP_ID}],assignPublicIp=DISABLED}"
```

Wait for the task to stop and require container exit code `0` before updating either service.
If it fails, inspect `/restaurant/production/migration`, correct the problem, and rerun it. Do
not deploy the new API against a failed or partially reviewed schema migration.

## 6. Deploy API and worker

Create the services once with desired count at least two for the API and at least one for the
worker. Configure the API service with the ALB target group and enable the ECS deployment
circuit breaker with rollback. On each release:

```sh
aws ecs update-service \
  --cluster "$ECS_CLUSTER" \
  --service "$API_SERVICE" \
  --task-definition restaurant-api \
  --force-new-deployment

aws ecs update-service \
  --cluster "$ECS_CLUSTER" \
  --service "$WORKER_SERVICE" \
  --task-definition restaurant-worker \
  --force-new-deployment

aws ecs wait services-stable \
  --cluster "$ECS_CLUSTER" \
  --services "$API_SERVICE" "$WORKER_SERVICE"
```

Verify both endpoints through the public HTTPS origin:

```sh
curl --fail --show-error "${API_PUBLIC_ORIGIN}/api/v1/health"
curl --fail --show-error "${API_PUBLIC_ORIGIN}/api/v1/ready"
```

`/health` is a liveness check and intentionally does not contact dependencies. `/ready`
returns HTTP 503 until both PostgreSQL and Redis are reachable, so it is appropriate for the
ALB and deployment health checks.

## 7. Build and release Flutter clients

The API URL is compile-time public configuration, not a secret. Build Flutter web against the
HTTPS API and publish the generated static files:

```sh
cd client/flutter
flutter build web --release \
  --dart-define="API_BASE_URL=${API_PUBLIC_ORIGIN}/api/v1"
aws s3 sync build/web "s3://${FLUTTER_WEB_BUCKET}" --delete
aws cloudfront create-invalidation \
  --distribution-id "$FLUTTER_CLOUDFRONT_DISTRIBUTION_ID" \
  --paths '/*'
```

Build mobile artifacts from the same tested commit and API origin. Signing material belongs
in the approved CI signing store, not this repository:

```sh
flutter build appbundle --release \
  --dart-define="API_BASE_URL=${API_PUBLIC_ORIGIN}/api/v1"
flutter build ipa --release \
  --dart-define="API_BASE_URL=${API_PUBLIC_ORIGIN}/api/v1"
```

Upload the Android App Bundle and iOS archive through the organization's Play Console and
App Store Connect release process. Perform staged rollout and production smoke tests before
increasing the rollout percentage.

## 8. Monitoring and rollback

Create alarms for:

- ALB unhealthy target count, 5xx rate, and p95 latency
- ECS API and worker running task count below desired count, CPU, memory, and task exits
- RDS CPU, storage, connections, replica lag (when applicable), and failed connections
- ElastiCache CPU, memory, evictions, connections, and replication health
- payment webhook failures, outbox publish failures, and repeated worker errors in logs
- an external HTTPS canary for `/api/v1/health` and one dependency-aware canary for `/api/v1/ready`

Logs are structured and must not include access tokens, database/Redis URLs, provider
credentials, payment instruments, or unnecessary customer data. Limit CloudWatch access and
set retention according to organizational policy.

For an application rollback, restore the previous API and worker task-definition revisions
and redeploy the previous Flutter web artifact. Database rollback is a separate decision:
prefer backward-compatible migrations, roll the application back first, and use Alembic
downgrade only after reviewing data-loss risk. Restore an RDS snapshot only under the
approved incident procedure.

## Local production-image smoke test

`deploy/docker/compose.production.yaml` uses the same image contract without pretending that
local containers replace managed RDS or ElastiCache. Supply disposable test service URLs and
secret values through the shell, run the migration profile once, and then start API/worker:

```sh
docker compose -f deploy/docker/compose.production.yaml \
  --profile migrate run --rm migrate
docker compose -f deploy/docker/compose.production.yaml up api worker
```

Do not use production credentials for this smoke test.
