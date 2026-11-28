# Deploying to AWS (suggested path)
1. **Registry**: create two ECR repos (`bharatvoice-backend`, `bharatvoice-ai`), push images built by CI.
2. **Data**: RDS PostgreSQL (Multi-AZ), ElastiCache Redis, MSK Serverless (Kafka).
3. **Compute**: ECS Fargate services behind an ALB — `backend` (8080, internal), `ai-service` (8000, public via ALB/WAF).
4. **Secrets**: `SARVAM_API_KEY`, `JWT_SECRET`, DB password in Secrets Manager, injected as ECS task secrets.
5. **Observability**: CloudWatch logs; scrape `/metrics` and `/actuator/prometheus` with Managed Prometheus + Grafana.
6. **Region**: `ap-south-1` (Mumbai) for latency to Indian callers.
Cheapest demo path: one EC2 `t3.medium` + `docker compose up -d` and a security group opening 8000 only.
