# Code signing, notarization and key rotation

ENG-07 and ENG-08 cover direct distribution of stable CLI releases. This procedure targets the [reviewed workflow](https://github.com/ITERHOM/release/blob/2637973b3aa4a1d0ba1460aaf8d8b10d10182919/.github/workflows/windows.yml) reviewed on 2026-12-28. Compare the caller's full pin and its internal script pins before use. Store distribution needs separate credentials and review.

## Before a change

The release maintainer coordinates all callers. The credential owner handles private material on a trusted workstation. A second reviewer checks scope and evidence. Keep the change record in the private operations tracker.

1. Inventory every caller sharing the vault, profile, API key or managed identity. Include inactive callers before re-enabling them. Record the approval, operator, UTC window, old and proposed versions, expiry dates, certificate fingerprints, public identifiers, workflow pins and rollback owner.
2. Pause release merges and production dispatches across affected callers. Let active jobs finish. Confirm no queued signing jobs. Keep preflight available. Record a successful baseline where safe.
3. Confirm the previous valid material can be restored privately. Keep protected backups and export passwords separate. Never put keys, passwords, Base64 values or tokens in Git, chat, command arguments, logs or tickets. Base64 is reversible.
4. Rotate one dependency at a time. [apple.sh](apple.sh) reads unversioned vault secrets. An upload changes subsequent reads immediately. There is no atomic switch with GitHub variables. Do not assume disabling a version restores the previous one.

## Credential map

| Purpose | Owner and location | Change trigger |
|---|---|---|
| Windows executable | Azure Artifact Signing manages certificates and keys. The Windows managed identity has Certificate Profile Signer on the approved profile | Identity validation renewal, profile change or incident |
| Mac executable | Apple Developer ID Application in Key Vault Certificates as `apple-developer-id-application` | Expiry, replacement or incident |
| Mac package | Apple Developer ID Installer in Certificates as `apple-developer-id-installer` | Expiry, replacement or incident |
| Apple notarization | App Store Connect team API key in Key Vault Secrets as `apple-notary-p8` | Scheduled review, personnel or access change, loss or incident |
| GitHub to Azure | Two managed identities with separate federated credentials | Workflow SHA, repository identity or access change |

Use a dedicated Apple vault. Grant the importing operator Certificates Officer and the key uploader Secrets Officer only as needed. The Apple identity needs Secrets User to read the two certificate-backed secrets and the API key. Keep these permissions off the Windows identity. Both identities trust the same workflow, so review every job with OIDC access. Keep credentials out of build and publish jobs.

## Issue or replace a Developer ID certificate

1. Check the actual expiry of **each** certificate. Configure the vault certificate contact and an EmailContacts lifetime action on each object. Verify the recipient and alert lead time after import. Set an independent calendar reminder. An alert does not renew an Apple certificate.
2. On a Mac, create a fresh key pair and [CSR](https://developer.apple.com/help/account/certificates/create-a-certificate-signing-request/) for the role being replaced. In Keychain Access use Certificate Assistant, enter the operator email and a distinct role label, leave CA Email blank and save to disk. Use separate requests when replacing both roles.
3. As Account Holder select the company team in [Apple Certificates](https://developer.apple.com/account/resources/certificates/list). Choose the matching [Developer ID type](https://developer.apple.com/help/account/certificates/create-developer-id-certificates/). Upload only the CSR. Import the issued certificate into the login keychain on the same Mac. In My Certificates expand it and confirm its private key, team, role, trust chain, fingerprint and expiry. Resolve missing Apple intermediates before export. Never force trust.
4. Export only that identity with its private key as a password-protected PKCS#12 file. In Azure Key Vault open Certificates and import it under the exact role name above as a new version. Use the password only at import. Require an exportable key and PKCS#12 backing secret. Check the new version, fingerprint, expiry and alert policy. The runner receives a [blank export password](https://learn.microsoft.com/en-us/azure/key-vault/certificates/how-to-export-certificate).
5. Run the Apple preflight below. Check the actual signing fingerprint during the next approved signing run. Keep the previous valid version for controlled rollback. Routine replacement does not require revoking a certificate used by distributed software.

## Issue or rotate the notarization key

1. In App Store Connect open Users and Access → Integrations → App Store Connect API → Team Keys. Request access if necessary. Generate a dedicated **Developer** team key. Record its Key ID and the team's Issuer ID. [Apple permits one download](https://developer.apple.com/help/app-store-connect/get-started/app-store-connect-api/). Secure the original file before proceeding.
2. On a trusted Mac use a private terminal with tracing and recording off. Set `P8_PATH` to the local file path and `APPLE_VAULT` to the approved vault. Verify the Azure account, tenant and subscription first. This Bash example writes a new secret version. It sends one Base64 encoding of the complete file through a protected temporary file.

   ```bash
   (
     set -euo pipefail
     umask 077
     test -s "${P8_PATH:?}"
     encoded=$(mktemp)
     trap 'rm -f "$encoded"' EXIT
     base64 < "$P8_PATH" | tr -d '\r\n' > "$encoded"
     az keyvault secret set --vault-name "${APPLE_VAULT:?}" \
       --name apple-notary-p8 --file "$encoded" --encoding utf-8 \
       --only-show-errors --output none
   )
   ```

3. In **each** caller's Settings → Secrets and variables → Actions → Variables set `APPLE_NOTARY_KEY_ID` and `APPLE_NOTARY_ISSUER_ID` to the matching identifiers. Verify `APPLE_TEAM_ID` against the Developer ID certificates. The Team ID and Issuer ID are different. Never upload the private key to GitHub.
4. Run Apple preflight for every caller. Confirm the new key's use in App Store Connect when available. After successful cutover and approval, revoke the superseded API key in Apple and retire its vault version. Revocation ends rollback to that key. A lost or compromised key requires incident handling.

## Windows and workflow trust

Azure manages [short-lived signing certificates](https://learn.microsoft.com/en-us/azure/artifact-signing/concept-certificate-management). Monitor [identity validation expiry](https://learn.microsoft.com/en-us/azure/artifact-signing/how-to-renew-identity-validation) and renew through the signing account. Confirm validation completion, linked profile status, publisher subject, approved address disclosure, profile role and regional endpoint. The current workflow uses Switzerland North. An endpoint change requires workflow review. No Windows PFX is uploaded.

For a reusable workflow change, follow [onboarding](README.md#onboard-a-repository). Review the full SHA, policy and script pins, caller permissions and tests. For each identity add a new federated credential with issuer `https://token.actions.githubusercontent.com` and audience `api://AzureADTokenExchange`. Require all three conditions below. Substitute verified values from the caller's approved OIDC configuration.

- Exact subject for the approved repository on `refs/heads/main`, including immutable owner and repository IDs when configured.
- Exact `repository_id` for that caller.
- Exact `job_workflow_ref` of `ITERHOM/release/.github/workflows/windows.yml@<40-character-reviewed-SHA>`.

Reject wildcard or branch-based workflow trust. Merge the reviewed caller pin while releases are paused. Run both logins, then remove only the superseded rules for that caller on both identities. Verify the remaining expressions. A vault version change alone needs no new federation rule.

## Preflight and release verification

In the calling repository select Actions → release → Run workflow → main. Use a reviewed main commit. Pass no tag or draft ID. Check the job steps and commit, including skipped steps.

| Inputs | Required evidence |
|---|---|
| `preflight=true`, `check-apple=false` | Windows and Apple Azure logins succeed. Apple key import, production signing and publication stay skipped |
| `preflight=true`, `check-apple=true` | Both logins plus both valid Developer ID identities in the temporary keychain and authenticated `notarytool history`. No submission or publication |

Preflight cannot prove private key signing, timestamp service availability or notarization acceptance. Use a separately approved private rehearsal for live validation. Never merge a release PR just to test credentials. Record results for every caller before reopening release merges.

For an approved release, review all changes since the last version. Merging the release PR starts the production path. Check the run against the approved tag, commit and candidate digest.

1. Verify both Windows executables have valid Authenticode signatures, the approved publisher, SHA-256 RFC 3161 timestamps and the [selected public URL](ENGINEERING.md#eng-05-windows-signature-link). Compare the workflow's native metadata checks before and after signing.
2. [apple.py](apple.py) signs each Mac executable with hardened runtime and a secure timestamp, verifies the identifier and metadata, then signs its installer. Each installer installs the tool under `/usr/local/bin`. The portable archive carries the same signed executable.
3. Record both Apple submission IDs privately. Require matching **Accepted** results, stapling, ticket validation and Gatekeeper assessment for each installer. Portable executables can require online ticket lookup. See [Apple notarization](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow).
4. [The publisher](release.py) checks the six archives, two installers and checksum file against the draft's remote digests and publishes automatically. There is no manual pause. After publication compare all nine downloaded SHA-256 digests against the final files from the trusted Apple job artifact. In an isolated directory containing the downloads run `shasum -a 256 -c checksums.txt` on macOS for the eight payloads. Check the manifest digest independently against the trusted run. Verify provenance separately.

For a private rehearsal or post-publication audit, repeat for each architecture on the appropriate platform using absolute paths to installers and extracted binaries. Check signer details and timestamps as well as exit status. Apple preflight checks identity names and team. To verify the actual certificate versions, run the Mac commands in a fresh empty private directory per binary. Compare the application leaf SHA-256 and the installer leaf SHA-256 from `pkgutil` with the respective approved fingerprints.

```powershell
signtool verify /pa /all /v /tw "$Exe"
Get-AuthenticodeSignature -FilePath $Exe | Format-List Status,SignerCertificate,TimeStamperCertificate
```

```bash
codesign --verify --strict --verbose=2 "$EXE"
codesign -dv --verbose=4 "$EXE"
codesign -d --extract-certificates "$EXE"
openssl x509 -inform DER -in codesign0 -noout -fingerprint -sha256
pkgutil --check-signature "$PKG"
xcrun stapler validate "$PKG"
spctl --assess --type install --verbose=4 "$PKG"
```

## Failure and rollback

- **Failed rotation** — Keep releases paused. Restore a known-good unexpired identity through a new certificate import or restore the previous valid API key as a new secret version with its matching variables across callers. For OIDC restore the approved exact rule and matching caller pin through review. Repeat preflight. Never restore compromised material.
- **Suspected exposure** — Stop affected jobs, remove access and escalate immediately. Revoke exposed API keys. Contact Apple for Developer ID compromise or the Azure signing administrator for Windows revocation. Assess previously distributed builds before resuming. Preserve redacted audit evidence.
- **Signing or Apple failure** — Check certificate chain, expiry, temporary keychain search list and timestamp service. For a pending submission query its ID before resubmitting. For rejection inspect `xcrun notarytool log "$SUBMISSION_ID" --keychain-profile "$PROFILE"` on an authorized Mac with a local profile. Keep logs private.
- **Partial draft** — Preserve the tag and assets. Record run URL, stage, draft ID, commit, artifact ID, digest and retention deadline. Follow [recovery controls](ENGINEERING.md#operations). Production reruns cannot sign. Require separate recovery approval. Never replace published bytes.

Close the private record with the reviewer, run links, redacted results, retired versions or rules, outstanding live tests and next review date. Remove temporary exports under the credential owner's retention policy.
