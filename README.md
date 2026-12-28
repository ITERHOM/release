# ITERHOM release

Use the [signing and notarization runbook](SIGNING.md) for credential setup, release verification, key rotation and incident recovery.

See [engineering checks and rulesets](ENGINEERING.md) for read-only CI, native stack checks and portable package verification.

Reusable GitHub Actions workflow for stable CLI releases. The release PR merge is the approval. Windows signing uses GitHub OIDC and Azure Artifact Signing. The Apple job signs both CLI binaries, notarizes and staples their installers, and puts the same signed binaries in the portable archives. Linux archives pass through unchanged.

## Onboard a repository

1. Pin `.github/workflows/windows.yml` to a reviewed full commit SHA. Call it from `.github/workflows/release.yml` on the first push run on main after tests. Use Release Please with draft and force-tag-creation enabled. Supply the draft ID, stable tag, Windows signing identifiers, apple-client and apple-vault. Pass no secrets. Omit application-url for automatic selection or supply a [public product page](ENGINEERING.md#eng-05-windows-signature-link).
2. Review and add the SHA-256 of the ASCII string `repositoryID:mergerID:botID` without a newline to POLICY. This digest is an identifier, not a secret. Pin the reviewed policy commit in the workflow. For each new workflow SHA, update the Azure trust rule and retire superseded grants.
3. Limit Azure trust to the exact repository, main branch subject and pinned reusable workflow. Use a profile-scoped signer identity. The caller needs contents write, actions read, pull requests read and id-token write. Each job reduces these permissions. Only signing and preflight jobs request Azure tokens. Use separate identities for Windows signing and Apple vault access. Both trust the same workflow revision. Azure checks the workflow, not an individual job.
4. Implement a local composite action at `.github/actions/build-release/action.yml`. Run it on macos-15 at the release commit with read-only access. Provide .github/actions/verify-release on Ubuntu to check the same candidate before signing. See the [native profile](ENGINEERING.md#eng-05-stable-native-cli-identity). Produce `dist/<repo>_<version>_<os>_<arch>.<ext>` for amd64 and arm64 on linux and darwin (tar.gz) and windows (zip). Include SHA-256 checksums in `dist/checksums.txt`. Windows archives contain `<repo>.exe` and optional Markdown docs. The uncompressed candidate limit is 128 MiB.

## Apple keychain regression

Import success and a keychain-specific identity lookup do not prove codesign can use a private key. Keep the ephemeral keychain in the user search list during signing. Restore the prior list on exit. The hosted Mac test compares explicit-keychain signing with search-list signing using a disposable certificate. It requires the second signature to verify. See [GitHub runner guidance](https://docs.github.com/en/actions/how-tos/deploy/deploy-to-third-party-platforms/sign-xcode-applications).

To adopt the fix, preserve the script commit when merging and review the pinned Apple checkout. Callers must separately approve the new workflow SHA and matching cloud federation. Keep existing production pins until that review. Only a live rehearsal can verify Developer ID, trusted timestamping and notarization.

## Verify and recover

For a login check, dispatch the caller on main with `preflight: true` and empty tag and draft ID. The default preflight checks both Azure logins. Set check-apple to true to import the identities into a temporary keychain and query notarization history without submitting software. It cannot build, sign or publish. The production path requires a push and a verified merge.

Run `python -m unittest discover -s tests -v`. GateTests checks the PR, merger and remote asset digests. CandidateTests checks input integrity and packaging. Verify both Authenticode signatures, Developer ID signatures and installer tickets after the first live release. The publisher compares GitHub asset digests before removing draft status. An upload failure can leave a partial draft. Inspect it and the workflow logs before recovery. Never overwrite existing assets. Reruns cannot sign.

## Apple distribution

Import exportable PKCS#12 identities into Key Vault **Certificates** as `apple-developer-id-application` and `apple-developer-id-installer`. Use the export passwords only during import. Configure the vault certificate contact and an EmailContacts action for each certificate before expiration. Store only the Base64 team API private key manually under **Secrets** as `apple-notary-p8`.

Set Actions variables `APPLE_TEAM_ID`, `APPLE_NOTARY_KEY_ID` and `APPLE_NOTARY_ISSUER_ID` on the calling repository. Vault Secrets User reads the certificate-backed PFX files with their private keys and the notary key. Use a dedicated vault. [Microsoft documents the blank export password](https://learn.microsoft.com/en-us/azure/key-vault/certificates/how-to-export-certificate). The hosted runner imports both into a temporary keychain and deletes it on exit.

Each installer writes the tool to `/usr/local/bin`. The job submits the signed packages to Apple, requires Accepted for each submission, staples and validates the tickets, then computes checksums. A missing ticket blocks publication. The nine assets include six portable archives, two installers and one checksum file. The portable tools can require online ticket lookup. See [Apple notarization](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow).

The macOS CI test compiles disposable tools, signs them ad hoc and checks the unpacked payloads without installing anything. Delivery tests simulate Apple acceptance and rejection. Neither test proves that production credentials work.

Review the entire source change since the last release, including workflows and dependencies, before merging the release PR. The approval covers the build instructions at that commit. Protect main and tags where available. Restrict repository write access because GitHub writers can publish outside this workflow.
