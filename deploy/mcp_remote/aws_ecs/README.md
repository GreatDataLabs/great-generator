# AWS ECS deployment note

Run the generic image as a non-root ECS task behind an HTTPS Application Load
Balancer. Store secrets in AWS Secrets Manager and apply task CPU/memory limits.
Do not pass arbitrary S3 destinations or database credentials through MCP tools.
This target is a deployment template, not a tested claim.
