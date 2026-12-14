#!/usr/bin/env bash
set -e

SHARD_ID="${SHARD_INDEX:-0}"
mkdir -p reports

adb shell settings put secure show_ime_with_hard_keyboard 0 || true

appium --address 127.0.0.1 --port 4723 --relaxed-security > "reports/appium_server_${SHARD_ID}.log" 2>&1 &
APPIUM_PID=$!

for i in $(seq 1 30); do
  if curl -sf http://127.0.0.1:4723/status >/dev/null; then
    break
  fi
  sleep 1
done

set +e
SHARD_COUNT=6 SHARD_INDEX="${SHARD_ID}" APK_PATH="$PWD/web_to_app/build/app/outputs/flutter-apk/app-debug.apk" \
  pytest tests/appium --junitxml="reports/appium_junit_shard_${SHARD_ID}.xml" -v
TEST_EXIT=$?
set -e

kill "${APPIUM_PID}" || true
exit "${TEST_EXIT}"
