# AWS engineering instructions for coding agents

For all AWS-related work in this repository, follow [docs/AWS_AGENT_WORKFLOW.md](docs/AWS_AGENT_WORKFLOW.md).

Before making AWS architecture, Terraform, IAM, Glue, S3, MSK, OpenSearch, Bedrock, or deployment changes:
- Use the official AWS Agent Toolkit `aws-core` skills and AWS MCP Server where available.
- For data lake and analytics work, load `aws-data-analytics` skills as well.
- For Bedrock AgentCore application runtime work, load `aws-agents` skills as well.
- Verify current service behavior and resource schemas against AWS documentation.
- Do not deploy or mutate live AWS resources without explicit user approval.
- Report validation evidence and unresolved limitations accurately.

Do not assume the AWS MCP Server is connected merely because this file references it. If it is unavailable in the current agent environment, state that limitation and do not claim live AWS verification.
