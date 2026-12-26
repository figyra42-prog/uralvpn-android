#!/usr/bin/env bash
set -euo pipefail
build_number="$1"
source_commit="$2"
notes_file="$3"
[[ "$build_number" =~ ^[0-9]+$ ]]
[[ "$source_commit" =~ ^[0-9a-f]{40}$ ]]
tag="v0.0.0-test$build_number"
test -s "$notes_file"
test -s delivery/UralVPN-arm64-v8a.apk
test -s delivery/UralVPN-universal.apk
if gh release view "$tag" -R "$GITHUB_REPOSITORY" --json tagName >/dev/null 2>&1; then
  echo "Release $tag already exists; existing files were preserved."
  exit 0
fi
printf '{"version_code":%d}\n' "$((4001000 + build_number))" > delivery/SFA-version-metadata.json
(cd delivery && sha256sum UralVPN-arm64-v8a.apk UralVPN-universal.apk SFA-version-metadata.json > SHA256SUMS.txt)
gh release create "$tag" -R "$GITHUB_REPOSITORY" \
  --target "$source_commit" --draft --prerelease \
  --title "UralVPN 1.2.34 test$build_number" --notes-file "$notes_file" \
  delivery/UralVPN-arm64-v8a.apk delivery/UralVPN-universal.apk \
  delivery/SFA-version-metadata.json delivery/SHA256SUMS.txt
