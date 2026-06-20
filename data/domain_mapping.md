# CloudFlow Domain Mapping Guide

## Overview
Configure custom domains for your CloudFlow applications. This guide covers DNS configuration and domain verification.

## Quick Setup

### Step 1: Add Domain in CloudFlow
1. Navigate to Domains → Custom Domains
2. Click "Add Domain"
3. Enter your domain (e.g., app.yourcompany.com)
4. Select application to map

### Step 2: Configure DNS Records
Add the following DNS records with your provider:

**A Record (Primary)**
```
Type: A
Name: @ or app
Value: 192.168.1.100 (CloudFlow IP)
TTL: 300
```

**CNAME Record (Subdomain)**
```
Type: CNAME
Name: app
Value: cloudflow.io
TTL: 300
```

### Step 3: Verify DNS Propagation
Wait 2-5 minutes for DNS propagation, then verify:

```bash
# Check DNS resolution
nslookup app.yourcompany.com

# Verify HTTP response
curl -I http://app.yourcompany.com
```

## Root Domain Configuration

### Option 1: A Record (Recommended)
```
Type: A
Name: @
Value: 192.168.1.100
TTL: 300
```

### Option 2: ALIAS/ANAME Record
```
Type: ALIAS
Name: @
Value: cloudflow.io
TTL: 300
```

## Subdomain Configuration

### Primary Subdomain
```
Type: CNAME
Name: www
Value: cloudflow.io
TTL: 300
```

### Path-based Routing
```
Type: CNAME
Name: app
Value: cloudflow.io
```

## Troubleshooting

### DNS Not Propagating
**Check**: 
1. Verify DNS record syntax
2. Check TTL value (lower = faster propagation)
3. Use dnschecker.org to verify propagation

### SSL Certificate Issues
**After DNS mapping**:
1. Wait for SSL provisioning (2-5 minutes)
2. Verify domain in SSL management
3. Force HTTPS redirect

### 404 Not Found
**Causes**:
- Incorrect DNS record
- App not deployed
- Wrong path configuration

**Solutions**:
1. Verify DNS records
2. Check application deployment
3. Review domain path settings