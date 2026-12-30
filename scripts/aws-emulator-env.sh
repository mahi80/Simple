#!/usr/bin/env bash
# Source this file in the same shell where you run AWS CLI/Boto3 tests:
#   source scripts/aws-emulator-env.sh
# It intentionally points SDK calls to the local emulator, never to AWS.
set -euo pipefail

EMULATOR_DIR="${HOME}/.aws/emulator/9297"
for required_file in emulator_credentials config ca.pem; do
  if [[ ! -f "${EMULATOR_DIR}/${required_file}" ]]; then
    echo "AWS Emulator file missing: ${EMULATOR_DIR}/${required_file}" >&2
    echo "Start it with: docker compose --profile aws-tools up -d aws-emulator" >&2
    return 1
  fi
done

export AWS_ENDPOINT_URL="https://127.0.0.1:9297"
export AWS_SHARED_CREDENTIALS_FILE="${EMULATOR_DIR}/emulator_credentials"
export AWS_CONFIG_FILE="${EMULATOR_DIR}/config"
export AWS_CA_BUNDLE="${EMULATOR_DIR}/ca.pem"
export AWS_EC2_METADATA_DISABLED=true
export AWS_DISABLE_HOST_PREFIX_INJECTION=true
export AWS_REGION=us-east-1
export AWS_DEFAULT_REGION=us-east-1
unset AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_PROFILE
echo "AWS SDK/CLI pointed at local AWS Emulator (https://127.0.0.1:9297)."
