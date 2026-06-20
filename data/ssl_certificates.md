# CloudFlow SSL Certificate Setup Guide

## Overview
Secure your custom domains with SSL/TLS certificates. CloudFlow supports auto-renewal and manual certificate management.

## Automatic SSL (Recommended)
CloudFlow automatically provisions and renews certificates for:
- All *.cloudflow.io subdomains
- Custom domains with DNS verification

**Setup Steps:**
1. Navigate to Domains → SSL Management
2. Click "Enable Auto-SSL"
3. Verify DNS records (A record pointing to CloudFlow IP)
4. Wait 2-5 minutes for certificate issuance

## Manual SSL Upload
For custom certificates or special requirements:

**Requirements:**
- Certificate file (.crt)
- Private key (.key)
- CA bundle (optional)

**Steps:**
1. Navigate to Domains → SSL Management
2. Select "Upload Certificate"
3. Fill in:
   - Certificate (paste .crt contents)
   - Private Key (paste .key contents)
   - CA Bundle (optional)
4. Click "Upload and Activate"

## Certificate Types Supported

| Type | Auto-Renewal | Cost |
|------|--------------|------|
| Let's Encrypt | Yes | Free |
| CloudFlare Origin | Yes | Free |
| Custom CA | No | Depends |

## Common Issues

### Certificate Mismatch
**Error**: "Certificate does not match domain"
**Fix**: Ensure CN (Common Name) matches your domain

### Expired Certificate
**Error**: "SSL certificate expired"
**Fix**: 
1. Enable auto-renewal
2. Or upload new certificate manually

### Mixed Content Warnings
**Fix**: 
1. Update all resource URLs to HTTPS
2. Use relative protocols (//)
3. Enable HSTS

## Verification Commands
```bash
# Check SSL certificate
openssl s_client -connect your-domain.com:443 -servername your-domain.com

# Test SSL configuration
curl -I https://your-domain.com

# Verify certificate chain
openssl s_client -connect your-domain.com:443 -showcerts
```