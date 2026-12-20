$ErrorActionPreference = 'Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Requires disposable hosted runner' }
. ./native.ps1
$env:DISPOSABLE_SIGNATURE_TEST = 'true'
$tool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" | Sort-Object FullName | Select-Object -Last 1
$exe = "$env:RUNNER_TEMP\test.exe"
Copy-Item -LiteralPath "$env:WINDIR\System32\whoami.exe" -Destination $exe
$cert = New-SelfSignedCertificate -Subject 'CN=Disposable CI' -Type CodeSigningCert -CertStoreLocation Cert:\CurrentUser\My
& $tool.FullName sign /fd SHA256 /sha1 $cert.Thumbprint /d 'ITERHOM sample' /du 'https://iterhom.com' $exe
if ($LASTEXITCODE) { throw 'Test signing failed' }
Assert-SignedDescription $exe 'ITERHOM sample' 'https://iterhom.com'
try { Assert-SignedDescription $exe 'Other' 'https://iterhom.com' } catch { return }
throw 'Accepted the wrong title'
