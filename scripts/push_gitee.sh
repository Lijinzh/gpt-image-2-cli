#!/usr/bin/env bash
# Run after a full checkout of the trusted main branch. Never push deletions.
set -euo pipefail
: "${GITEE_TOKEN:?Missing GITEE_TOKEN in the gitee-mirror environment}"
remote=https://gitee.com/shan-yujun/gpt-image-2-cli.git
askpass=$(mktemp)
trap 'rm -f "$askpass"' EXIT
cat > "$askpass" <<'EOF'
#!/bin/sh
case "$1" in
  "Password for 'https://shan-yujun@gitee.com':"*) printf '%s\n' "$GITEE_TOKEN" ;;
  *) exit 1 ;;
esac
EOF
chmod 700 "$askpass"
export GIT_ASKPASS="$askpass" GIT_TERMINAL_PROMPT=0 LC_ALL=C
unset GIT_TRACE GIT_TRACE_CURL GIT_CURL_VERBOSE
# No force or prune. Divergent branches and replaced tags require human review.
mapfile -t refs < <(git for-each-ref --format='%(refname)' refs/remotes/origin/ refs/tags/)
specs=()
for ref in "${refs[@]}"; do
  case "$ref" in
    refs/remotes/origin/HEAD) continue ;;
    refs/remotes/origin/*) specs+=("$ref:refs/heads/${ref#refs/remotes/origin/}") ;;
    refs/tags/*) specs+=("$ref:$ref") ;;
  esac
done
git show-ref --verify --quiet refs/remotes/origin/main
git -c credential.helper= -c credential.username=shan-yujun -c http.followRedirects=false \
  push "$remote" "${specs[@]}"
