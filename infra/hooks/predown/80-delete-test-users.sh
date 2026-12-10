#!/usr/bin/env bash
# Deletes the test users of infra/scripts/create-test-users.sh, if any, before the environment goes.
set -euo pipefail

for name in TEST_READER_OBJECT_ID TEST_NO_ROLE_OBJECT_ID; do
  object_id=$(azd env get-value "$name" 2>/dev/null || true)
  [[ -z "$object_id" || "$object_id" == ERROR* ]] && continue
  az ad user delete --id "$object_id" 2>/dev/null && echo "Deleted test user $object_id" || echo "Test user $object_id already gone"
done
