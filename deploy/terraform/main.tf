terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project = var.name
    }
  }
}

variable "aws_region" {
  description = "AWS region containing the existing S3 bucket."
  type        = string
  default     = "ap-southeast-2"
}

variable "name" {
  description = "Prefix used to name AWS resources."
  type        = string
  default     = "genai-upload"
}

variable "s3_bucket_name" {
  description = "Existing bucket used by rag/main.py (injected as S3_BUCKET_NAME)."
  type        = string
  default     = "indian-pharma"
}

variable "image_tag" {
  description = "Tag of the application image pushed to the ECR repository. Pin a unique tag per release so ECS picks up new images."
  type        = string
  default     = "latest"
}

variable "allowed_ingress_cidrs" {
  description = "IPv4 CIDRs allowed to access the upload UI over HTTP. The default exposes it to all IPv4 addresses; restrict this for production."
  type        = list(string)
  default     = ["0.0.0.0/0"]

  validation {
    condition     = alltrue([for cidr in var.allowed_ingress_cidrs : can(cidrnetmask(cidr))])
    error_message = "Every allowed_ingress_cidrs entry must be a valid IPv4 CIDR."
  }
}

variable "desired_count" {
  description = "Number of Fargate tasks for each service."
  type        = number
  default     = 1
}

variable "task_cpu" {
  description = "Fargate CPU units per task."
  type        = string
  default     = "512"
}

variable "task_memory" {
  description = "Fargate memory in MiB per task."
  type        = string
  default     = "1024"
}

data "aws_availability_zones" "available" {
  state = "available"
}

data "aws_s3_bucket" "uploads" {
  bucket = var.s3_bucket_name
}

data "aws_caller_identity" "current" {}

data "aws_lambda_function" "ingestion" {
  function_name = "ingestion"
}

resource "aws_lambda_permission" "s3_invoke_ingestion" {
  statement_id   = "AllowIngestionFromIndianPharmaBucket"
  action         = "lambda:InvokeFunction"
  function_name  = data.aws_lambda_function.ingestion.function_name
  principal      = "s3.amazonaws.com"
  source_arn     = data.aws_s3_bucket.uploads.arn
  source_account = data.aws_caller_identity.current.account_id
}

resource "aws_s3_bucket_notification" "uploads" {
  bucket = data.aws_s3_bucket.uploads.id

  lambda_function {
    lambda_function_arn = data.aws_lambda_function.ingestion.arn
    events              = ["s3:ObjectCreated:*"]
    filter_suffix       = ".csv"
  }

  depends_on = [aws_lambda_permission.s3_invoke_ingestion]
}

locals {
  availability_zones = slice(data.aws_availability_zones.available.names, 0, 2)
  public_subnet_cidrs = [
    "10.40.1.0/24",
    "10.40.2.0/24",
  ]
  api_base_url = "http://${aws_service_discovery_service.api.name}.${aws_service_discovery_private_dns_namespace.internal.name}:8000"
  app_image    = "${aws_ecr_repository.app.repository_url}:${var.image_tag}"
}

resource "aws_ecr_repository" "app" {
  name                 = "${var.name}-app"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "app" {
  repository = aws_ecr_repository.app.name

  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the most recent 10 images"
      selection = {
        tagStatus   = "any"
        countType   = "imageCountMoreThan"
        countNumber = 10
      }
      action = {
        type = "expire"
      }
    }]
  })
}

resource "aws_vpc" "main" {
  cidr_block           = "10.40.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = "${var.name}-vpc"
  }
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name = "${var.name}-igw"
  }
}

resource "aws_subnet" "public" {
  count                   = length(local.availability_zones)
  vpc_id                  = aws_vpc.main.id
  availability_zone       = local.availability_zones[count.index]
  cidr_block              = local.public_subnet_cidrs[count.index]
  map_public_ip_on_launch = false

  tags = {
    Name = "${var.name}-public-${count.index + 1}"
  }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }

  tags = {
    Name = "${var.name}-public"
  }
}

resource "aws_route_table_association" "public" {
  count          = length(aws_subnet.public)
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

resource "aws_security_group" "alb" {
  name        = "${var.name}-alb"
  description = "Allow configured client CIDRs to reach the upload UI."
  vpc_id      = aws_vpc.main.id

  dynamic "ingress" {
    for_each = var.allowed_ingress_cidrs
    content {
      description = "HTTP from approved client CIDR"
      from_port   = 80
      to_port     = 80
      protocol    = "tcp"
      cidr_blocks = [ingress.value]
    }
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "ui" {
  name        = "${var.name}-ui"
  description = "Allow the ALB to reach Streamlit."
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port       = 8501
    to_port         = 8501
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "api" {
  name        = "${var.name}-api"
  description = "Allow only the Streamlit task to reach the API."
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.ui.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_lb" "upload" {
  name                       = "${var.name}-alb"
  internal                   = false
  load_balancer_type         = "application"
  security_groups            = [aws_security_group.alb.id]
  subnets                    = aws_subnet.public[*].id
  idle_timeout               = 300
  drop_invalid_header_fields = true
}

resource "aws_lb_target_group" "ui" {
  name        = "${var.name}-ui"
  port        = 8501
  protocol    = "HTTP"
  target_type = "ip"
  vpc_id      = aws_vpc.main.id

  health_check {
    enabled             = true
    path                = "/_stcore/health"
    protocol            = "HTTP"
    matcher             = "200"
    interval            = 30
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.upload.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.ui.arn
  }
}

resource "aws_service_discovery_private_dns_namespace" "internal" {
  name = "${var.name}.internal"
  vpc  = aws_vpc.main.id
}

resource "aws_service_discovery_service" "api" {
  name = "upload-api"

  dns_config {
    namespace_id   = aws_service_discovery_private_dns_namespace.internal.id
    routing_policy = "MULTIVALUE"

    dns_records {
      ttl  = 10
      type = "A"
    }
  }

  health_check_custom_config {}
}

data "aws_iam_policy_document" "ecs_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "execution" {
  name               = "${var.name}-execution"
  assume_role_policy = data.aws_iam_policy_document.ecs_assume_role.json
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role" "api_task" {
  name               = "${var.name}-api-task"
  assume_role_policy = data.aws_iam_policy_document.ecs_assume_role.json
}

resource "aws_iam_role_policy" "api_s3_put" {
  name = "${var.name}-s3-put"
  role = aws_iam_role.api_task.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:PutObject"]
      Resource = "${data.aws_s3_bucket.uploads.arn}/*"
    }]
  })
}

resource "aws_cloudwatch_log_group" "api" {
  name              = "/ecs/${var.name}/api"
  retention_in_days = 14
}

resource "aws_cloudwatch_log_group" "ui" {
  name              = "/ecs/${var.name}/ui"
  retention_in_days = 14
}

resource "aws_ecs_cluster" "main" {
  name = var.name
}

resource "aws_ecs_task_definition" "api" {
  family                   = "${var.name}-api"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.task_cpu
  memory                   = var.task_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.api_task.arn

  container_definitions = jsonencode([{
    name      = "upload-api"
    image     = local.app_image
    essential = true
    command   = ["uvicorn", "rag.main:app", "--host", "0.0.0.0", "--port", "8000"]
    portMappings = [{
      containerPort = 8000
      protocol      = "tcp"
    }]
    environment = [
      {
        name  = "AWS_DEFAULT_REGION"
        value = var.aws_region
      },
      {
        name  = "S3_BUCKET_NAME"
        value = data.aws_s3_bucket.uploads.id
      }
    ]
    healthCheck = {
      command = [
        "CMD-SHELL",
        "python -c 'import urllib.request; urllib.request.urlopen(\"http://localhost:8000/health\", timeout=5)' || exit 1"
      ]
      interval    = 30
      timeout     = 5
      retries     = 3
      startPeriod = 20
    }
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.api.name
        "awslogs-region"        = var.aws_region
        "awslogs-stream-prefix" = "ecs"
      }
    }
  }])
}

resource "aws_ecs_task_definition" "ui" {
  family                   = "${var.name}-ui"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.task_cpu
  memory                   = var.task_memory
  execution_role_arn       = aws_iam_role.execution.arn

  container_definitions = jsonencode([{
    name      = "upload-ui"
    image     = local.app_image
    essential = true
    command = [
      "streamlit", "run", "ui/upload.py",
      "--server.address=0.0.0.0",
      "--server.port=8501",
      "--server.headless=true"
    ]
    portMappings = [{
      containerPort = 8501
      protocol      = "tcp"
    }]
    environment = [
      {
        name  = "RAG_API_BASE_URL"
        value = local.api_base_url
      }
    ]
    healthCheck = {
      command = [
        "CMD-SHELL",
        "python -c 'import urllib.request; urllib.request.urlopen(\"http://localhost:8501/_stcore/health\", timeout=5)' || exit 1"
      ]
      interval    = 30
      timeout     = 5
      retries     = 3
      startPeriod = 30
    }
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.ui.name
        "awslogs-region"        = var.aws_region
        "awslogs-stream-prefix" = "ecs"
      }
    }
  }])
}

resource "aws_ecs_service" "api" {
  name            = "${var.name}-api"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.api.arn
  desired_count   = var.desired_count
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.api.id]
    assign_public_ip = true
  }

  service_registries {
    registry_arn = aws_service_discovery_service.api.arn
  }

  depends_on = [
    aws_iam_role_policy.api_s3_put,
    aws_iam_role_policy_attachment.execution,
  ]
}

resource "aws_ecs_service" "ui" {
  name            = "${var.name}-ui"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.ui.arn
  desired_count   = var.desired_count
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.ui.id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.ui.arn
    container_name   = "upload-ui"
    container_port   = 8501
  }

  depends_on = [
    aws_iam_role_policy_attachment.execution,
    aws_lb_listener.http,
  ]
}

output "ecr_repository_url" {
  description = "Push the built application image to this ECR repository."
  value       = aws_ecr_repository.app.repository_url
}

output "upload_ui_url" {
  description = "HTTP URL of the upload UI; ingress is limited to allowed_ingress_cidrs."
  value       = "http://${aws_lb.upload.dns_name}"
}

output "internal_api_url" {
  description = "Private service-discovery URL used by the UI task."
  value       = local.api_base_url
}
