#!/usr/bin/env bash
# Disposable SonarQube instance for a single commit on a Linux Docker runner.
set -euo pipefail
server="fleet-sonar-$$"
work=$(mktemp -d)
trap 'docker rm -fv "$server" >/dev/null 2>&1 || true; rm -rf "$work"' EXIT
mkdir -p sonar-report
docker run -d --name "$server" -p 127.0.0.1::9000 \
  -e SONAR_ES_BOOTSTRAP_CHECKS_DISABLE=true sonarqube:community
SONAR_HOST_URL="http://$(docker port "$server" 9000/tcp | head -1)"
export SONAR_HOST_URL
for attempt in {1..90}; do
  if curl -fsS "$SONAR_HOST_URL/api/system/status" 2>/dev/null | jq -e '.status=="UP"' >/dev/null; then
    break
  fi
  if [[ $attempt == 90 ]]; then
    docker logs --tail 80 "$server"
    exit 1
  fi
  sleep 3
done

password="Fs9!$(openssl rand -hex 24)"
curl -fsS -u admin:admin -X POST "$SONAR_HOST_URL/api/users/change_password" \
  -d login=admin -d previousPassword=admin --data-urlencode "password=$password"
SONAR_TOKEN=$(curl -fsS -u "admin:$password" -X POST "$SONAR_HOST_URL/api/user_tokens/generate" \
  -d name=ci | jq -er .token)
export SONAR_TOKEN
if [[ -n ${GITHUB_ACTIONS:-} ]]; then echo "::add-mask::$SONAR_TOKEN"; fi
sha=${GITHUB_SHA:-$(git rev-parse HEAD)}
# Mount only the two source trees and the project settings. No checkout credentials.
mkdir -p "$work/backend" "$work/frontend"
cp -R backend/app "$work/backend/"
cp -R frontend/src "$work/frontend/"
cp sonar-project.properties "$work/"
chmod 755 "$work"
mkdir "$work/.scannerwork"
chmod 777 "$work/.scannerwork"
docker run --rm --network host -e SONAR_HOST_URL -e SONAR_TOKEN \
  -v "$work:/usr/src:ro" -v "$work/.scannerwork:/usr/src/.scannerwork" \
  sonarsource/sonar-scanner-cli -Dsonar.scanner.metadataFilePath=/usr/src/.scannerwork/report-task.txt -Dsonar.scm.disabled=true -Dsonar.projectVersion="$sha"
task=$(sed -n 's/^ceTaskId=//p' "$work/.scannerwork/report-task.txt")
test -n "$task"
api() { curl -fsS -u "$SONAR_TOKEN:" "$SONAR_HOST_URL/api/$1"; }
for attempt in {1..100}; do
  state=$(api "ce/task?id=$task" | jq -er .task.status)
  case "$state" in
    SUCCESS) break ;;
    PENDING|IN_PROGRESS) sleep 3 ;;
    *) echo "Analysis task ended with $state"; exit 1 ;;
  esac
done
[[ $state == SUCCESS ]]
api 'measures/component?component=fleetsync&metricKeys=sqale_index,bugs,vulnerabilities,code_smells,duplicated_lines_density,ncloc' > sonar-report/measures.json
api 'issues/search?componentKeys=fleetsync&resolved=false&severities=BLOCKER,CRITICAL&ps=500' > sonar-report/priority.json
api 'qualitygates/project_status?projectKey=fleetsync' > sonar-report/gate.json
api 'issues/search?componentKeys=fleetsync&resolved=false&ps=500' > sonar-report/findings.json
bash scripts/sonar-report.sh "$sha"
