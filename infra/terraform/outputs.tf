output "application_url" {
  description = "Configure the public DNS record for this URL after certificate validation."
  value       = "https://${var.public_domain_name}"
}

output "load_balancer_dns_name" {
  value = aws_lb.app.dns_name
}

output "ecr_api_repository_url" {
  value = aws_ecr_repository.api.repository_url
}

output "ecr_web_repository_url" {
  value = aws_ecr_repository.web.repository_url
}

output "ecs_cluster_name" {
  value = aws_ecs_cluster.app.name
}

output "ecs_api_task_definition" {
  value = aws_ecs_task_definition.api.arn
}

output "ecs_web_task_definition" {
  value = aws_ecs_task_definition.web.arn
}

output "ecs_api_service_name" {
  value = "${local.name}-api"
}

output "ecs_web_service_name" {
  value = "${local.name}-web"
}

output "private_subnet_ids" {
  value = [for subnet in aws_subnet.private : subnet.id]
}

output "ecs_tasks_security_group_id" {
  value = aws_security_group.tasks.id
}

output "cognito_user_pool_id" {
  value = aws_cognito_user_pool.app.id
}

output "cognito_user_pool_client_id" {
  value = aws_cognito_user_pool_client.alb.id
}

output "cognito_hosted_domain" {
  value = aws_cognito_user_pool_domain.app.domain
}
