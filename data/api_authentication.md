# CloudFlow API Authentication Guide

## Overview
CloudFlow API uses JWT (JSON Web Token) based authentication for all endpoints. This guide explains how to obtain and use API keys.

## API Key Types

### Personal Access Tokens (PAT)
- For individual developer accounts
- Expire after 90 days
- Can be scoped to specific permissions

### Service Account Keys
- For automated services
- Never expire (manual rotation required)
- Full account access

## Authentication Methods

### 1. Bearer Token (Recommended)
```bash
curl -X GET https://api.cloudflow.io/v1/instances \
  -H "Authorization: Bearer YOUR_API_KEY"
```

### 2. API Key Header
```bash
curl -X GET https://api.cloudflow.io/v1/instances \
  -H "X-API-Key: YOUR_API_KEY"
```

## Error Codes

| Code | Description | Resolution |
|------|-------------|------------|
| 401 | Invalid API Key | Generate new key in dashboard |
| 403 | Insufficient Permissions | Check IAM role assignments |
| 429 | Rate Limited | Implement exponential backoff |
| 500 | Server Error | Retry with exponential backoff |

## Rate Limits
- **Free Tier**: 100 requests/hour
- **Pro Tier**: 10,000 requests/hour
- **Enterprise**: Custom limits

## Best Practices
1. Store API keys in environment variables
2. Rotate keys every 90 days
3. Use different keys for development and production
4. Monitor API usage in CloudFlow dashboard