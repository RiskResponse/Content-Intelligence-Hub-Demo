# Deployment Guide

Complete guide for deploying Content Intelligence Hub to Google Cloud Platform.

## Prerequisites

- Google Cloud account with billing enabled
- `gcloud` CLI installed and authenticated
- GCP Project created (ID: `content-intel-hub-prod`)

## Quick Start

```bash
# 1. Setup GCP (run once)
chmod +x deploy/setup-gcp.sh
./deploy/setup-gcp.sh

# 2. Deploy
chmod +x deploy/deploy.sh
./deploy/deploy.sh
```

## Detailed Setup

### Step 1: Authenticate with GCP

```bash
gcloud auth login
gcloud config set project content-intel-hub-prod
```

### Step 2: Enable Required APIs

```bash
gcloud services enable \
    run.googleapis.com \
    secretmanager.googleapis.com \
    cloudbuild.googleapis.com \
    containerregistry.googleapis.com
```

### Step 3: Create Secrets

The app requires the following secrets:

| Secret Name | Description | Example |
|-------------|-------------|---------|
| `weaviate-url` | Weaviate Cloud URL | `https://xxx.weaviate.cloud` |
| `weaviate-api-key` | Weaviate API Key | `abc123...` |
| `openai-api-key` | OpenAI API Key | `sk-abc123...` |
| `auth-secret-key` | Random 32-char string | `abc123xyz...` |
| `auth-admin-password` | Bcrypt-hashed admin password | `$2b$12$...` |
| `auth-user-password` | Bcrypt-hashed user password | `$2b$12$...` |

#### Generate Password Hashes

```bash
# Generate hashed passwords
python -m src.auth MySecurePassword123

# Output:
# Password: MySecurePassword123
# Hashed: $2b$12$abc...xyz
```

#### Create Secrets in GCP

```bash
# Create each secret
echo -n "https://your-cluster.weaviate.cloud" | \
    gcloud secrets create weaviate-url --data-file=-

echo -n "your-weaviate-api-key" | \
    gcloud secrets create weaviate-api-key --data-file=-

echo -n "your-openai-api-key" | \
    gcloud secrets create openai-api-key --data-file=-

echo -n "random-32-character-string-here" | \
    gcloud secrets create auth-secret-key --data-file=-

echo -n '$2b$12$your-hashed-admin-password' | \
    gcloud secrets create auth-admin-password --data-file=-

echo -n '$2b$12$your-hashed-user-password' | \
    gcloud secrets create auth-user-password --data-file=-
```

#### Grant Cloud Run Access to Secrets

```bash
PROJECT_NUMBER=$(gcloud projects describe content-intel-hub-prod --format='value(projectNumber)')

for SECRET in weaviate-url weaviate-api-key openai-api-key auth-secret-key auth-admin-password auth-user-password; do
    gcloud secrets add-iam-policy-binding $SECRET \
        --member="serviceAccount:$PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
        --role="roles/secretmanager.secretAccessor"
done
```

### Step 4: Deploy

#### Option A: Quick Deploy (Recommended)

```bash
./deploy/deploy.sh
```

#### Option B: One-Command Deploy

```bash
gcloud run deploy content-intel-hub \
    --source . \
    --region us-central1 \
    --allow-unauthenticated \
    --memory 2Gi \
    --cpu 2 \
    --timeout 900 \
    --set-secrets WEAVIATE_URL=weaviate-url:latest \
    --set-secrets WEAVIATE_API_KEY=weaviate-api-key:latest \
    --set-secrets OPENAI_API_KEY=openai-api-key:latest \
    --set-secrets AUTH_SECRET_KEY=auth-secret-key:latest \
    --set-secrets AUTH_ADMIN_PASSWORD=auth-admin-password:latest \
    --set-secrets AUTH_USER_PASSWORD=auth-user-password:latest
```

#### Option C: Cloud Build (CI/CD)

```bash
gcloud builds submit --config cloudbuild.yaml
```

### Step 5: Access the Application

After deployment, gcloud will output the service URL:

```
Service URL: https://content-intel-hub-xxxxx-uc.a.run.app
```

**Default Credentials:**
- Admin: `admin` / `admin123`
- User: `marketing` / `user123`

⚠️ **Change these passwords immediately after first login!**

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `GCP_PROJECT_ID` | GCP Project ID | `content-intel-hub-prod` |
| `GCP_REGION` | GCP Region | `us-central1` |
| `AUTH_COOKIE_EXPIRY_DAYS` | Session duration | `30` |
| `DEBUG_MODE` | Enable debug logging | `false` |

### Scaling

Configured in `cloudbuild.yaml` or deploy command:

| Parameter | Default | Description |
|-----------|---------|-------------|
| `--memory` | 2Gi | Memory per instance |
| `--cpu` | 2 | vCPUs per instance |
| `--timeout` | 900s | Request timeout |
| `--min-instances` | 0 | Minimum instances (0 = scale to zero) |
| `--max-instances` | 10 | Maximum instances |

## Updating the Deployment

### Update Code

```bash
./deploy/deploy.sh
```

### Update Secrets

```bash
# Update a secret value
echo -n "new-secret-value" | \
    gcloud secrets versions add SECRET_NAME --data-file=-
```

### View Logs

```bash
gcloud run logs read content-intel-hub --region=us-central1
```

### Check Status

```bash
gcloud run services describe content-intel-hub --region=us-central1
```

## Troubleshooting

### Application Won't Start

1. Check logs: `gcloud run logs read content-intel-hub`
2. Verify secrets are set: `gcloud run services describe content-intel-hub`
3. Test locally with Docker: `docker build -t test . && docker run -p 8080:8080 test`

### Authentication Issues

1. Verify password hashes are bcrypt format
2. Check AUTH_SECRET_KEY is set
3. Clear browser cookies and retry

### Connection to Weaviate Fails

1. Verify WEAVIATE_URL is correct
2. Check WEAVIATE_API_KEY has correct permissions
3. Ensure Weaviate cluster is running

### OpenAI Errors

1. Verify OPENAI_API_KEY is valid
2. Check API quota/limits in OpenAI dashboard
3. Ensure key has access to required models

## Cost Optimization

### Scale to Zero

The default config uses `--min-instances=0`, so you pay nothing when idle.

### Cold Start Warning

With min-instances=0, first request after idle period may take 10-30 seconds (cold start).

To avoid cold starts for production:
```bash
gcloud run services update content-intel-hub \
    --min-instances=1 \
    --region=us-central1
```

### Estimated Costs

| Usage | Estimated Cost |
|-------|----------------|
| Idle (min-instances=0) | $0/month |
| Light (10 hrs/month) | $2-5/month |
| Active (100 hrs/month) | $15-30/month |

Plus:
- Weaviate Cloud: $0-99+/month
- OpenAI API: Usage-based

## Security Checklist

- [ ] Changed default passwords
- [ ] Set strong AUTH_SECRET_KEY (32+ chars)
- [ ] Enabled HTTPS (automatic with Cloud Run)
- [ ] Secrets in Secret Manager (not env vars)
- [ ] Limited max-instances to control costs
- [ ] Reviewed IAM permissions
- [ ] Set up budget alerts

## CI/CD with GitHub Actions

For automated deployments from GitHub:

```yaml
# .github/workflows/deploy.yml
name: Deploy to Cloud Run

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - uses: google-github-actions/auth@v1
        with:
          credentials_json: ${{ secrets.GCP_SA_KEY }}
      
      - uses: google-github-actions/deploy-cloudrun@v1
        with:
          service: content-intel-hub
          region: us-central1
          source: ./
```

## Support

For issues:
1. Check this guide
2. Review Cloud Run logs
3. Verify all secrets are configured
4. Test locally with Docker
