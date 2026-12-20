# ITERHOM release

Reusable GitHub Actions workflow for stable CLI releases. The release PR merge is the approval. Windows signing uses GitHub OIDC and Azure Artifact Signing. Linux and macOS archives pass through unchanged. This version does not notarize Apple software or sign development builds.

## Onboard a repository

1. Pin `.github/workflows/windows.yml` to a reviewed full commit SHA. Call it from `.github/workflows/release.yml` on the first push run on main after tests. Use Release Please with draft and force-tag-creation enabled. Supply the draft ID, stable tag and Azure resource identifiers. Pass no secrets.
2. Review and add the SHA-256 of the ASCII string `repositoryID:mergerID:botID` without a newline to POLICY. This digest is an identifier, not a secret. Pin the reviewed policy commit in the workflow. For each new workflow SHA, update the Azure trust rule and retire superseded grants.
3. Limit Azure trust to the exact repository, main branch subject and pinned reusable workflow. Use a profile-scoped signer identity. The caller needs contents write, actions read, pull requests read and id-token write. Each job reduces these permissions. Only the Windows signer can request an Azure token.
4. Implement a local composite action at `.github/actions/build-release/action.yml`. It runs on Ubuntu at the release commit with read-only access. Produce `dist/<repo>_<version>_<os>_<arch>.<ext>` for amd64 and arm64 on linux and darwin (tar.gz) and windows (zip). Include SHA-256 checksums in `dist/checksums.txt`. Windows archives contain `<repo>.exe` and optional Markdown docs. The uncompressed candidate limit is 128 MiB.

## Verify and recover

For a login check, dispatch the caller on main with `preflight: true` and empty tag and draft ID. This job runs only Azure login and an account check. It cannot build, sign or publish. The production path requires a push and a verified merge.

Run `python -m unittest discover -s tests -v`. GateTests checks the PR, merger and remote asset digests. CandidateTests checks input integrity and packaging. Verify both Authenticode signatures and timestamps after the first live release. The publisher compares GitHub asset digests before removing draft status. An upload failure can leave a partial draft. Inspect it and the workflow logs before recovery. Never overwrite existing assets. Reruns cannot sign.

Review the entire source change since the last release, including workflows and dependencies, before merging the release PR. The approval covers the build instructions at that commit. Protect main and tags where available. Restrict repository write access because GitHub writers can publish outside this workflow.
