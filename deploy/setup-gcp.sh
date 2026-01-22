#!/bin/bash
# =============================================================================
# GCP Setup Script for Content Intelligence Hub
# =============================================================================
# This script sets up the GCP project with required APIs and secrets.
# Run this once before your first deployment.
#
# Usage:
#   ./deploy/setup-gcp.sh
#
# Prerequisites:
#   - gcloud CLI installed and authenticated
#   - GCP project created
# =============================================================================

set -e  # Exit on any error

# Configuration
PROJECT_ID="${GCP_PROJECT_ID:-content-intel-hub-prod}"
REGION="${GCP_REGION:-us-central1}"

echo "=============================================="
echo "Content Intelligence Hub - GCP Setup"
echo "=============================================="
echo "Project ID: $PROJECT_ID"
echo "Region: $REGION"
echo ""

# Confirm before proceeding
read -p "Continue with this configuration? (y/n) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Aborted."
    exit 1
fi

# Set the project
echo ""
echo "📌 Setting GCP project..."
gcloud config set project $PROJECT_ID

# Enable required APIs
echo ""
echo "🔧 Enabling required APIs..."
gcloud services enable \
    run.googleapis.com \
    secretmanager.googleapis.com \
    cloudbuild.googleapis.com \
    containerregistry.googleapis.com \
    --quiet

echo "✓ APIs enabled"

# Get the project number for IAM
PROJECT_NUMBER=$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')
echo ""
echo "📋 Project Number: $PROJECT_NUMBER"

# Create secrets (interactive prompts)
echo ""
echo "🔐 Setting up secrets..."
echo "You'll be prompted to enter each secret value."
echo ""

# Function to create or update a secret
create_secret() {
    local SECRET_NAME=$1
    local DESCRIPTION=$2
    
    echo "---"
    echo "Secret: $SECRET_NAME"
    echo "Description: $DESCRIPTION"
    
    # Check if secret exists
    if gcloud secrets describe $SECRET_NAME --project=$PROJECT_ID &> /dev/null; then
        read -p "Secret exists. Update it? (y/n) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            read -sp "Enter value for $SECRET_NAME: " SECRET_VALUE
            echo
            echo -n "$SECRET_VALUE" | gcloud secrets versions add $SECRET_NAME --data-file=- --project=$PROJECT_ID
            echo "✓ Secret updated"
        else
            echo "→ Skipped"
        fi
    else
        read -sp "Enter value for $SECRET_NAME: " SECRET_VALUE
        echo
        echo -n "$SECRET_VALUE" | gcloud secrets create $SECRET_NAME --data-file=- --project=$PROJECT_ID
        echo "✓ Secret created"
    fi
}

# Create each secret
create_secret "weaviate-url" "Weaviate Cloud URL (e.g., https://xxx.weaviate.cloud)"
create_secret "weaviate-api-key" "Weaviate Cloud API Key"
create_secret "openai-api-key" "OpenAI API Key"
create_secret "auth-secret-key" "Random 32-char string for auth cookies"
create_secret "auth-admin-password" "Bcrypt-hashed admin password"
create_secret "auth-user-password" "Bcrypt-hashed user password"

# Grant Cloud Run access to secrets
echo ""
echo "🔑 Granting Cloud Run access to secrets..."

SECRETS=("weaviate-url" "weaviate-api-key" "openai-api-key" "auth-secret-key" "auth-admin-password" "auth-user-password")

for SECRET in "${SECRETS[@]}"; do
    gcloud secrets add-iam-policy-binding $SECRET \
        --member="serviceAccount:$PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
        --role="roles/secretmanager.secretAccessor" \
        --project=$PROJECT_ID \
        --quiet
    echo "  ✓ $SECRET"
done

echo ""
echo "=============================================="
echo "✅ GCP Setup Complete!"
echo "=============================================="
echo ""
echo "Next steps:"
echo "  1. Generate password hashes: python auth.py <password>"
echo "  2. Deploy the app: ./deploy/deploy.sh"
echo ""
