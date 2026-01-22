#!/bin/bash
# =============================================================================
# Deploy Script for Content Intelligence Hub
# =============================================================================
# Deploys the application to Google Cloud Run
#
# Usage:
#   ./deploy/deploy.sh              # Quick deploy
#   ./deploy/deploy.sh --build      # Force rebuild
#   ./deploy/deploy.sh --ci         # Use Cloud Build (CI/CD)
#
# Prerequisites:
#   - GCP setup completed (run setup-gcp.sh first)
#   - gcloud CLI installed and authenticated
# =============================================================================

set -e  # Exit on any error

# Configuration
PROJECT_ID="${GCP_PROJECT_ID:-content-intel-hub-prod}"
REGION="${GCP_REGION:-us-central1}"
SERVICE_NAME="content-intel-hub"
MEMORY="2Gi"
CPU="2"
TIMEOUT="900"
MIN_INSTANCES="0"
MAX_INSTANCES="10"

# Parse arguments
USE_CLOUD_BUILD=false
FORCE_BUILD=false

for arg in "$@"; do
    case $arg in
        --ci|--cloud-build)
            USE_CLOUD_BUILD=true
            shift
            ;;
        --build|--force-build)
            FORCE_BUILD=true
            shift
            ;;
        *)
            ;;
    esac
done

echo "=============================================="
echo "Content Intelligence Hub - Deploy"
echo "=============================================="
echo "Project ID: $PROJECT_ID"
echo "Region: $REGION"
echo "Service: $SERVICE_NAME"
echo ""

# Set the project
gcloud config set project $PROJECT_ID

if [ "$USE_CLOUD_BUILD" = true ]; then
    # Use Cloud Build for CI/CD
    echo "🏗️  Deploying via Cloud Build..."
    gcloud builds submit --config cloudbuild.yaml
else
    # Direct deploy from source (simpler)
    echo "🚀 Deploying from source..."
    
    gcloud run deploy $SERVICE_NAME \
        --source . \
        --region $REGION \
        --platform managed \
        --allow-unauthenticated \
        --memory $MEMORY \
        --cpu $CPU \
        --timeout $TIMEOUT \
        --min-instances $MIN_INSTANCES \
        --max-instances $MAX_INSTANCES \
        --set-secrets "WEAVIATE_URL=weaviate-url:latest" \
        --set-secrets "WEAVIATE_API_KEY=weaviate-api-key:latest" \
        --set-secrets "OPENAI_API_KEY=openai-api-key:latest" \
        --set-secrets "AUTH_SECRET_KEY=auth-secret-key:latest" \
        --set-secrets "AUTH_ADMIN_PASSWORD=auth-admin-password:latest" \
        --set-secrets "AUTH_USER_PASSWORD=auth-user-password:latest" \
        --set-env-vars "GCP_PROJECT_ID=$PROJECT_ID" \
        --set-env-vars "GCP_REGION=$REGION"
fi

# Get the service URL
echo ""
echo "🔗 Getting service URL..."
SERVICE_URL=$(gcloud run services describe $SERVICE_NAME --region=$REGION --format='value(status.url)')

echo ""
echo "=============================================="
echo "✅ Deployment Complete!"
echo "=============================================="
echo ""
echo "🌐 Application URL: $SERVICE_URL"
echo ""
echo "Default credentials:"
echo "  - Admin: admin / admin123"
echo "  - User: marketing / user123"
echo ""
echo "⚠️  Remember to update passwords in GCP Secret Manager!"
echo ""
