$ErrorActionPreference = 'Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Requires disposable hosted runner' }
. ./native.ps1
$tool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" | Sort-Object FullName | Select-Object -Last 1
$exe = "$env:RUNNER_TEMP\test.exe"
$cert = New-SelfSignedCertificate -Subject 'CN=Disposable CI' -Type CodeSigningCert -CertStoreLocation Cert:\CurrentUser\My
foreach ($url in @('https://iterhom.com', 'https://github.com/ITERHOM/sample', 'https://iterhom.com/apps/sample')) {
    Copy-Item -LiteralPath "$env:WINDIR\System32\whoami.exe" -Destination $exe -Force
    & $tool.FullName sign /fd SHA256 /sha1 $cert.Thumbprint /d 'ITERHOM sample' /du $url $exe
    if ($LASTEXITCODE) { throw 'Test signing failed' }
    Assert-SignedDescription $exe 'ITERHOM sample' $url $cert.Thumbprint
    try { Assert-SignedDescription $exe 'ITERHOM sample' "$url/wrong" $cert.Thumbprint } catch { continue }
    throw 'Accepted the wrong URL'
}
try { Assert-SignedDescription $exe 'Other' $url $cert.Thumbprint } catch { return }
throw 'Accepted the wrong title'
