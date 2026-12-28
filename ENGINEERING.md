# Engineering checks v1

Use these actions with contents read, no secrets and a clean hosted runner. Pin all references to the same reviewed full SHA. Do not run on pull_request_target. Use a separate job for publishing or signing. Keep private project data out of this repository.

## Adoption

Copy [the workflow example](examples/engineering.yml) and substitute the reviewed commit. Set the required job name to Engineering. Preserve the dependency on all native checks and fail if any were skipped. Enable edited events so title changes get checked. Fetch full history, including the PR head. The repository action checks README.md and AGENTS.md, conventional PR titles and non-merge commit subjects in the PR. It checks ordinary single-line uses declarations under .github/workflows and .github/actions. It is a lint check, not a parser for arbitrary YAML or a substitute for GitHub permission rules. Keep actions in block form. Add repository-specific tests for product behavior.

## Native checks

Install a pinned toolchain in the calling repository before invoking ITERHOM/release/check-stack@FULL_SHA. Set stack and optionally directory for each component. See [commands](check-stack/action.yml).

| Stack | Setup | Distribution identity |
|---|---|---|
| go | go.mod, Linux with CGO for race checks | Link version fields and read VCS data in local builds |
| rust | rust-toolchain.toml, rustfmt, clippy, Cargo.lock | Cargo version plus source revision and build metadata |
| dotnet | global.json, package lock files, solution and test projects | PackageVersion and InformationalVersion with SourceRevisionId |
| node | Pinned Node and npm, package-lock.json and required scripts | Package version and bundle metadata |
| Other | Add equivalent native checks as required jobs | Use platform-native identity and checks |

Unknown stack values fail. Libraries may use native checks without the CLI packaging action. For nonstandard projects use the same Engineering job with their own native jobs. Validate actual test discovery. A command exit status alone cannot establish coverage.

## Portable CLI profile

Use ITERHOM/release/verify-cli@FULL_SHA in an Ubuntu x64 build job after packaging, with project and tag inputs. This executes the packaged Linux AMD64 CLI. Never invoke it in signing, publishing or privileged jobs. It validates six archive digests, allowed entries, README, Unix executable permissions, target headers, native version and full commit. Other architectures still need native smoke tests where supported. This profile expects the archive layout in [the README](README.md). Use native validators for other formats.

## Repository controls

Review [default branch](rules/branch.json) and [release tags](rules/tag.json) before importing in GitHub Settings → Rules → Rulesets. Both templates start disabled. The branch template requires PRs and the Engineering check. It permits single-maintainer operation with zero mandatory approvals. Set one or more when independent reviewers are available. Verify the check name and source app after the first successful PR. Add other required checks if they are outside Engineering. The tag template permits creation and blocks updates, force pushes and deletion for v* tags. Restrict creation separately to approved publishers after testing bot access. Check plan support, test with a disposable branch and tag, and obtain owner authorization before activation. Review release immutability separately. Never add credentials, bypass identities or customer names to these templates.

## Operations

Follow the [signing and notarization runbook](SIGNING.md) before changing a signing identity, workflow pin or vault version.

Maintain the shared actions through PRs. Test pinned consumers before promotion. Roll back by reverting the consumer pin to the last approved SHA. Review OIDC trust separately for signing workflow revisions. For a failed signing run, stop publication, record the stage, source SHA, artifact ID, digest and expiry, then obtain separate approval for any recovery. Do not move tags or reuse a version for different bytes.

ENG-01 through ENG-08 were requested by the maintainer on 2026-12-20. Tests in test_engineering.py and test_packages.py exercise the repository and package checks. These checks cannot certify a product or activate repository settings.

## ENG-05 offline CLI contract v1

Run ITERHOM/release/check-version@FULL_SHA on Ubuntu x64 in a disposable contents-read job without secrets, credentials, OIDC or publish rights. This action executes consumer code. Set binary to the native executable path, project to its name, channel to development, snapshot, prerelease or release, and version to the expected bare value (dev locally, optional for snapshots). Use client-only: 'true' for networked CLIs. The action compares GITHUB_SHA to the full source revision. Use a checkout of that exact commit. Install dependencies from the hashed CPython 3.12 Linux lock when running [tests](check-version/test_contract.py) locally.

Emit the [v1 envelope](check-version/version-v1.schema.json) for offline JSON and equivalent YAML. Dates use RFC 3339. Use unknown for unavailable development dates and untagged gitTag. Tagged versions require clean source and v followed by the bare version. The full human report uses one label: value line per field. Use case-insensitive schema keys as labels. OS/Arch is also accepted for platform. Publisher and repository describe the project. Verify signatures separately.

Check development, snapshot and tagged builds before granting signing access. Project tests still cover native package metadata, bare command defaults, offline isolation and server negotiation, errors and redaction. The check uses a temporary directory and minimal environment. It cannot prevent network access. Pin this validator independently of production signing workflows.

## ENG-05 stable native CLI identity

For tagged releases run the consumer build-release composite on macos-15 and verify-release on Ubuntu x64 against the uploaded candidate. Use native.py with project, bare stable version, full revision, UTC build time, company or repository and output directory. Feed the resulting versioninfo.json to goversioninfo and embed Info.plist via Apple's linker. Use the same timestamp as the CLI. Numeric version components must fit Windows fields. This profile uses a three-part CFBundleVersion for standalone tools. Use separate platform build numbering for App Store distribution.

Default to the public company URL. Match the disclose-repository input to the reviewed source URL policy in the build. Both signature links and resource fields are visible to recipients. Check compiler module paths separately. Run native.ps1 resource checks on both Windows targets. Validate embedded plists on both Apple targets. The signing jobs repeat checks before and after signing, including the signed Authenticode title and selected description URL. Test SignedCms on a disposable hosted Windows runner with tests/native.ps1. No candidate executes in a privileged job. Pin the new workflow separately and update scoped federation before activation.

### ENG-05 Windows signature link

Set the optional application-url input on the reusable workflow to a reviewed public product page. If omitted, the [resolver](signing-url/action.yml) uses https://github.com/OWNER/REPO for a public ITERHOM repository and https://iterhom.com for private, internal or unknown visibility. Visibility comes from GitHub's event repository. Keep the issuer and source disclosure policy independent of this link. A link in the signature is public.

Use an HTTPS domain with an optional plain path. No credentials, ports, IP literals, query, fragment, whitespace or encoded characters. Invalid overrides fail the job before Azure login. All DNS answers for the override must be public at check time. The resolver makes no web request. Review the page, ownership and redirects manually before setting it. An empty input selects the default. Verify the signed URL against the same resolved value on both architectures. Run tests/test_signing_url.py and the hosted Windows signature fixture before changing the policy.
