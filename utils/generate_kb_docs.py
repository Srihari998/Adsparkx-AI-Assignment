import os

def generate_kb():
    docs_dir = "data"
    os.makedirs(docs_dir, exist_ok=True)
    
    getting_started = """# Getting Started with CloudFlow

Welcome to CloudFlow, the unified platform for web application hosting, managed databases, and automated DevOps workflows.

## Overview
CloudFlow enables developers to deploy applications directly from Git repositories. We support Docker, Node.js, Python, Go, and Ruby runtimes natively.

## Quick Start Steps
1. **Connect your repository**: Link your GitHub or GitLab account in the CloudFlow dashboard.
2. **Configure your build settings**: Define your build command (e.g., `npm run build` or `pip install -r requirements.txt`) and your start command.
3. **Set Environment Variables**: Add environment variables securely in the Settings tab.
4. **Deploy**: Click "Deploy" to build and run your application on our globally distributed edge network.

## Dashboard Overview
The CloudFlow Dashboard features four main sections:
- **Deployments**: Monitor active builds, logs, and rollback history.
- **Databases**: Manage PostgreSQL, Redis, and MongoDB clusters.
- **Domains**: Point custom domains and configure SSL certificates.
- **Metrics**: Track live CPU, RAM, bandwidth, and HTTP response codes.
"""
    
    api_auth = """# API Authentication and Configuration Guide

This guide details how to authenticate requests to the CloudFlow REST API.

## Authentication Headers
All API requests must include a `Bearer` token in the `Authorization` header. Example:
```bash
Authorization: Bearer cf_live_abc123xyz789
```

## Creating an API Key
1. Navigate to **Account Settings** > **API Keys** in the dashboard.
2. Click **Generate New Key**.
3. Select permissions: Read-Only, Deploy-Only, or Full-Access.
4. Copy the generated key. *Note: For security reasons, the key will only be shown once.*

## Common Error Codes
- **401 Unauthorized**: Missing or invalid Bearer token. Ensure the `Authorization` header is formatted correctly.
- **403 Forbidden**: The API key is valid but lacks the required permission scope.
- **429 Too Many Requests**: Rate limit exceeded. Standard keys are limited to 1,000 requests per minute.

## Troubleshooting Authentication Failures
If you receive persistent 401 errors:
1. Verify that your token has not expired or been revoked in the dashboard.
2. Ensure you are sending the header over HTTPS. HTTP requests are rejected.
3. Confirm that no trailing spaces or newline characters are present in your env configuration.
"""

    db_scaling = """# Database Scaling and Clustering Policy

CloudFlow offers fully managed database instances with automatic backup and scaling capabilities.

## Scaling Options
There are two primary methods to scale database clusters on CloudFlow:

### 1. Vertical Scaling (Instance Upgrades)
Upgrade your database's CPU, RAM, and Storage capacity.
- **Process**: Navigate to your database cluster, select **Scale**, and choose a larger resource plan.
- **Downtime**: Database upgrades trigger a failover. Expect approximately 10-15 seconds of read/write interruption while the secondary replica becomes primary.

### 2. Horizontal Scaling (Read Replicas)
Offload read-heavy traffic by provisioning read-only replicas.
- **Process**: Click **Add Replica** in the database dashboard.
- **Routing**: Point your analytical queries or search tools to the replica connection string (`-replica.cloudflow.db`).
- **Lag**: Replicas maintain near real-time replication with a typical lag of under 100ms.

## Automatic Storage Scaling
If enabled, CloudFlow automatically increases storage size by 20% when disk capacity falls below 10%. This prevents data corruption due to out-of-disk space errors.
"""

    ssl_certs = """# Managing SSL/TLS Certificates on CloudFlow

Secure communication is enforced across the CloudFlow network. All custom domains are served over HTTPS.

## Automated SSL (Let's Encrypt)
CloudFlow automatically provisions and renews Let's Encrypt certificates free of charge.
- **Requirements**: Your custom domain must be successfully pointed to CloudFlow's DNS (A or CNAME records).
- **Renewal**: Let's Encrypt certificates renew automatically 30 days before expiration. No manual action is required.

## Custom SSL Certificates
Enterprise customers can upload custom SSL/TLS certificates (e.g., wildcard certificates or organization-validated certificates).
- **Upload Steps**:
  1. Go to **Domains** > **Custom SSL**.
  2. Paste your Certificate (PEM format) and Private Key.
  3. Include any intermediate certificates in the certificate chain field.
  4. Save changes.

## Troubleshooting SSL Errors
- **SSL Handshake Failed**: Typically indicates that the DNS propagation is incomplete. Wait 15-30 minutes for new domains.
- **Certificate Expired**: Check if Let's Encrypt was unable to complete the ACME HTTP-01 challenge. Verify your firewall rules do not block paths containing `/.well-known/acme-challenge/`.
"""

    domain_mapping = """# Custom Domain Mapping Guidelines

To connect a custom domain (e.g., `www.example.com` or `app.example.com`) to your CloudFlow application, follow these configuration instructions.

## DNS Settings
Configure your DNS provider (Cloudflare, GoDaddy, Route53, etc.) with the following records:

### 1. For Subdomains (e.g., www.example.com)
Create a CNAME record pointing to your application's default URL:
- **Type**: `CNAME`
- **Name**: `www` (or your subdomain prefix)
- **Target**: `app-name.cloudflow.app`

### 2. For Apex/Root Domains (e.g., example.com)
Create an A record pointing to CloudFlow's routing servers, or use ALIAS/ANAME if supported by your provider:
- **Type**: `A`
- **Name**: `@`
- **IP Address**: `76.76.21.21` (Global Route Server)

## Adding the Domain in CloudFlow
1. Open your project dashboard.
2. Select **Domains** > **Add Domain**.
3. Type your domain name and click **Verify**.
4. The system will query your DNS record. Once verified, SSL setup will start.
"""

    backup_restore = """# Backup and Point-in-Time Recovery

Protecting your application data is our highest priority. CloudFlow maintains automatic backups for all databases.

## Automated Backup Schedule
- **Daily Snapshots**: Automated full snapshots are taken every 24 hours at 02:00 UTC.
- **Retention**: Snapshots are retained for 30 days on standard accounts, and 365 days on Enterprise accounts.
- **Location**: Backups are stored in geo-replicated offsite storage, encrypted at rest using AES-256.

## Point-in-Time Recovery (PITR)
Managed database clusters support Point-in-Time Recovery (PITR) with transaction log archiving.
- **Availability**: Restores can be completed to any specific second within the last 7 days.
- **Process**:
  1. Navigate to **Database** > **Backups**.
  2. Select **Point-in-Time Recovery**.
  3. Specify the target date and time.
  4. Select **Restore to New Cluster** (recommended to avoid overwriting production data) or **Overwrite Cluster**.
  5. Click **Verify and Restore**.
"""

    email_config = """# Email Relay and SMTP Configuration

CloudFlow applications can send emails using custom SMTP configurations or external APIs.

## Custom SMTP Rules
For security, outgoing SMTP traffic on standard mail ports is regulated:
- **Port 25 (Blocked)**: Direct SMTP routing on Port 25 is blocked across the network to prevent spam.
- **Port 587 (Allowed)**: Secured SMTP submissions over TLS are fully open. Use this port for services like SendGrid, Mailgun, or AWS SES.
- **Port 465 (Allowed)**: SSL submissions are permitted.

## DNS Authentication (SPF, DKIM, DMARC)
When sending email from your domain, you must configure DNS records to ensure delivery:
- **SPF**: Add `include:relay.cloudflow.net` to your domain's TXT SPF record.
- **DKIM**: Generate a DKIM key in your email provider's settings and add the TXT record.
- **DMARC**: Set up a DMARC policy (e.g., `v=DMARC1; p=none`) to monitor spoofing attempts.
"""

    uptime_sla = """# Service Level Agreement (SLA) Details

CloudFlow guarantees a Monthly Uptime Percentage of at least 99.9% for all paid production resources.

## Uptime Definitions
- **Service Outage**: An incident where our hosting servers fail to respond to standard health check requests for more than 5 consecutive minutes.
- **Scheduled Maintenance**: Planned maintenance windows announced at least 48 hours in advance are excluded from downtime calculations.

## SLA Credit Tiers
If the Monthly Uptime Percentage drops below our commitment, you are eligible for the following credits:
- **99.9% or higher**: 0% credit
- **99.0% to 99.89%**: 10% credit of the monthly invoice
- **95.0% to 98.99%**: 25% credit of the monthly invoice
- **Below 95.0%**: 50% credit of the monthly invoice

## Claiming Credits
To receive SLA credits, you must file a billing ticket containing the dates and times of the outage within 30 days of the incident.
"""

    refund_policy = """# Subscription Cancellation and Refund Policy

CloudFlow values customer satisfaction. Please review our policy on refunds and plan cancellations.

## Refund Rules
- **Monthly Plans**: Full refunds are only provided if requested within 7 days of initial signup. Subsequent monthly renewals are non-refundable.
- **Annual Plans**: Eligible for a prorated refund (minus a 10% processing fee) if requested within 30 days of the annual renewal invoice date.
- **Add-on Services**: Bandwidth overage fees, dedicated computing nodes, and third-party database add-ons are non-refundable.

## How to Request a Refund
1. Go to **Billing** in your CloudFlow dashboard.
2. Select the invoice in question.
3. Click **Request Refund/Dispute**.
4. Enter the reason for the request.
5. Our billing team will review and respond within 3 business days.
"""

    security_bp = """# CloudFlow Security Best Practices

Keep your deployments secure by following these foundational configuration guidelines.

## IAM User Management
- **Role-Based Access Control**: Assign roles (Viewer, Developer, Administrator) based on the principle of least privilege.
- **Multi-Factor Authentication (MFA)**: Enforce MFA for all team members. Accounts without MFA enabled are flagged.

## Network Protection
- **IP Whitelisting**: Lock down database access to specific IP ranges (such as your corporate office IP) or CloudFlow build servers.
- **Web Application Firewall (WAF)**: Enable the default WAF to mitigate DDoS attacks and SQL injection attempts.

## SSH Access
- **Key-Based Auth Only**: Password authentication is disabled on all hosting nodes.
- **Adding SSH Keys**: Paste public keys (`~/.ssh/id_rsa.pub`) in the **SSH Keys** section of the project settings before attempting connections.
"""

    monitoring_alerts = """# Configuring Monitoring and Slack Alerts

Track the health of your CloudFlow deployments with integrated metric monitoring and automated alerts.

## Setting Up Metrics
Metrics are collected automatically for all hosting nodes:
- **CPU Utilization**: Percentage of allocated CPU cycles used.
- **Memory Usage**: Current RAM load. Warning alert triggers at 85%.
- **Response Rates**: Count of 2xx, 3xx, 4xx, and 5xx HTTP codes.

## Configuring Alerts
1. Go to **Monitoring** > **Alert Rules**.
2. Click **Create Alert**.
3. Select metric (e.g., HTTP 5xx rate > 5% for 3 minutes).
4. Set destination: Email or Webhook (e.g., Slack, PagerDuty).

## Slack Integration Steps
1. Create an Incoming Webhook in your Slack workspace.
2. Paste the Webhook URL in the CloudFlow alerts integration page.
3. Select the channels to post notifications (e.g., `#devops-alerts`).
"""

    files = {
        "getting_started.md": getting_started,
        "api_authentication.md": api_auth,
        "database_scaling.md": db_scaling,
        "ssl_certificates.md": ssl_certs,
        "domain_mapping.md": domain_mapping,
        "backup_restore.md": backup_restore,
        "email_configuration.md": email_config,
        "uptime_sla.md": uptime_sla,
        "refund_policy.md": refund_policy,
        "security_best_practices.md": security_bp,
        "monitoring_alerts.md": monitoring_alerts
    }
    
    for filename, content in files.items():
        filepath = os.path.join(docs_dir, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content.strip())
        print(f"Created knowledge base file: {filepath}")

if __name__ == "__main__":
    generate_kb()
