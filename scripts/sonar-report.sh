#!/usr/bin/env bash
set -euo pipefail
cd sonar-report
count=$(jq -er '.paging.total | numbers' priority.json)
gate=$(jq -er '.projectStatus.status' gate.json)
debt=$(jq -er '.component.measures[] | select(.metric=="sqale_index") | .value' measures.json)
{
  echo '# FleetSync technical debt'
  echo
  printf 'Commit `%s`\n' "$1"
  echo
  echo "Estimated remediation effort is $debt minutes. Open critical or blocker issues total $count. Sonar quality gate is $gate."
  echo
  echo '| Metric | Value |'
  echo '| --- | ---: |'
  jq -r '.component.measures[] | "| \(.metric) | \(.value) |"' measures.json
  echo
  echo '## Priority findings (first 500)'
  echo
  jq -r '.issues[] | "- \(.severity) · \(.rule) · \(.component) line \(.line // 0) — \(.message)"' priority.json
  if [[ $count == 0 ]]; then echo "No open critical or blocker issues."; fi
  echo
  echo '## Remediation list (first 500 open findings)'
  echo
  jq -r '.issues[] | "- \(.severity) · \(.rule) · \(.component) line \(.line // 0) · \(.effort // "unestimated") — \(.message)"' findings.json
} > report.md
cat report.md >> "${GITHUB_STEP_SUMMARY:-/dev/stdout}"
# A red gate and a nonzero priority count are independently visible in the artifact.
if [[ ${GITHUB_REF:-} == refs/heads/main || ${GITHUB_REF:-} == refs/tags/v* || ${GITHUB_BASE_REF:-} == main ]]; then
  [[ $count == 0 && $gate == OK ]]
fi
