variable "aws_region" {
  description = "AWS region for ECS, RDS, Cognito, and networking."
  type        = string
  default     = "ap-south-1"
}

variable "environment" {
  description = "Environment name used in resource names."
  type        = string
  default     = "prod"

  validation {
    condition     = can(regex("^[a-z0-9-]{2,12}$", var.environment))
    error_message = "Use 2-12 lowercase letters, digits, or hyphens."
  }
}

variable "public_domain_name" {
  description = "DNS name routed to the application ALB, e.g. bharatdoc.example.com."
  type        = string

  validation {
    condition     = var.public_domain_name == lower(var.public_domain_name) && can(regex("^[a-z0-9.-]+\\.[a-z]{2,}$", var.public_domain_name))
    error_message = "Provide a lowercase fully qualified public DNS name."
  }
}

variable "acm_certificate_arn" {
  description = "Existing ACM certificate ARN for public_domain_name in aws_region."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:acm:", var.acm_certificate_arn))
    error_message = "Provide an ACM certificate ARN in the selected region."
  }
}

variable "cognito_domain_prefix" {
  description = "Globally unique Cognito hosted UI domain prefix."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9-]{3,48}$", var.cognito_domain_prefix))
    error_message = "Use 3-48 lowercase letters, digits, or hyphens."
  }
}

variable "vpc_cidr" {
  description = "CIDR block for the isolated application VPC."
  type        = string
  default     = "10.40.0.0/16"
}

variable "postgres_engine_version" {
  description = "Supported Amazon RDS PostgreSQL engine version."
  type        = string
  default     = "17.4"
}

variable "postgres_instance_class" {
  description = "Amazon RDS PostgreSQL instance class."
  type        = string
  default     = "db.t4g.medium"
}

variable "postgres_allocated_storage" {
  description = "Initial encrypted gp3 database storage in GiB."
  type        = number
  default     = 100
}

variable "postgres_max_allocated_storage" {
  description = "Maximum gp3 database storage in GiB for autoscaling."
  type        = number
  default     = 500
}

variable "patram_endpoint_url" {
  description = "Deployed OpenAI-compatible multimodal Patram endpoint base URL."
  type        = string
  default     = ""
}

variable "patram_model_id" {
  description = "Model identifier accepted by the deployed Patram endpoint."
  type        = string
  default     = "bharatgenai/Patram1.5-7B"
}

variable "hf_token" {
  description = "Hugging Face token only if the deployed inference endpoint requires it."
  type        = string
  sensitive   = true
  default     = ""
}

variable "ai_chat_provider" {
  description = "Reviewer assistant provider. Disabled avoids relying on ChatGPT consumer Free access."
  type        = string
  default     = "disabled"

  validation {
    condition     = contains(["disabled", "openai"], var.ai_chat_provider)
    error_message = "Production supports disabled or openai; Ollama is not provisioned in this stack."
  }
}

variable "openai_base_url" {
  description = "OpenAI API-compatible base URL."
  type        = string
  default     = "https://api.openai.com/v1"
}

variable "openai_model" {
  description = "Model identifier available to the configured OpenAI API project."
  type        = string
  default     = "gpt-4o-mini"
}

variable "openai_api_key" {
  description = "OpenAI API key; API usage can be billed separately from ChatGPT Free."
  type        = string
  sensitive   = true
  default     = ""
}

variable "create_services" {
  description = "Create ECS services after container images have been pushed to ECR."
  type        = bool
  default     = false
}

variable "desired_count" {
  description = "Desired task count per ECS service. Use at least 2 for production."
  type        = number
  default     = 2

  validation {
    condition     = var.desired_count >= 2
    error_message = "Production ECS services must run at least two tasks."
  }
}

variable "api_image_tag" {
  description = "Immutable image tag for the API image."
  type        = string
  default     = "initial"
}

variable "web_image_tag" {
  description = "Immutable image tag for the frontend image."
  type        = string
  default     = "initial"
}

