#!/usr/bin/env bash
# Source this file in the terminal that will run the server and demo.
# These deliberately public tokens are for localhost demonstration ONLY.
export REGISTRY_EDITOR_TOKEN='local-editor-token-123456'
export REGISTRY_REVIEWER_TOKEN='local-reviewer-token-123456'
export REGISTRY_DEPLOYER_TOKEN='local-deployer-token-123456'
export REGISTRY_READER_TOKEN='local-reader-token-123456'
export PROMPT_REGISTRY_TOKENS_JSON="$(python - <<'PY'
import json, os
print(json.dumps({os.environ[f"REGISTRY_{role.upper()}_TOKEN"]:
                  {"actor": f"demo-{role}", "role": role}
                  for role in ("editor", "reviewer", "deployer", "reader")}))
PY
)"
export PROMPT_REGISTRY_URL='http://127.0.0.1:8000'
export PROMPT_REGISTRY_DB='registry.db'
