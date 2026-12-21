# Inspect PE resources and the signed Authenticode SpcSpOpusInfo attribute without loading executable code.
function Assert-NativeResource([string] $Path, [string] $Project, [string] $Version, [string] $Revision, [string] $SourceUrl) {
    $info = [System.Diagnostics.FileVersionInfo]::GetVersionInfo($Path)
    $parts = $info.Comments -split ' \| '
    if ($parts.Count -ne 5 -or $parts[3] -cnotmatch '^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$') {
        throw 'Invalid build comment'
    }
    $date = $parts[3]
    $null = [datetime]::ParseExact($date, "yyyy-MM-ddTHH:mm:ssZ", [cultureinfo]::InvariantCulture)
    $expected = @{
        FileVersion = "$Version.0"
        ProductVersion = $Version
        InternalName = $Project
        OriginalFilename = "$Project.exe"
        CompanyName = 'ITERHOM LTD'
        ProductName = $Project
        FileDescription = "ITERHOM $Project"
        LegalCopyright = "© $($date.Substring(0,4)) ITERHOM LTD"
        Comments = "$SourceUrl | v$Version | $Revision | $date | release"
    }
    foreach ($field in $expected.Keys) {
        if ($info.$field -cne $expected[$field]) { throw "Incorrect native $field" }
    }
    if ("$($info.FileMajorPart).$($info.FileMinorPart).$($info.FileBuildPart).$($info.FilePrivatePart)" -cne "$Version.0" -or
        "$($info.ProductMajorPart).$($info.ProductMinorPart).$($info.ProductBuildPart).$($info.ProductPrivatePart)" -cne "$Version.0") {
        throw 'Incorrect fixed version'
    }
    return $date
}

function Assert-SignedDescription([string] $Path, [string] $Title, [string] $Url, [string] $Thumbprint) {
    $stream = [IO.File]::OpenRead($Path)
    try {
        $pe = [System.Reflection.PortableExecutable.PEReader]::new($stream)
        $dir = $pe.PEHeaders.PEHeader.CertificateTableDirectory
        if ($dir.Size -lt 9 -or $dir.Size -gt 1MB) { throw 'Unexpected certificate table size' }
        $stream.Position = $dir.RelativeVirtualAddress
        $reader = [IO.BinaryReader]::new($stream)
        $length = $reader.ReadUInt32()
        if ($length -lt 9 -or $length -gt $dir.Size -or $dir.Size - $length -ge 8 -or $reader.ReadUInt32() -ne 0x00020200) { throw 'Invalid WIN_CERTIFICATE' }
        $cms = [Security.Cryptography.Pkcs.SignedCms]::new()
        $cms.Decode($reader.ReadBytes($length - 8))
    } finally {
        if ($pe) { $pe.Dispose() }
        $stream.Dispose()
    }
    if ($cms.SignerInfos.Count -ne 1) { throw 'Unexpected signer count' }
    $cms.CheckSignature($true)
    if (!$Thumbprint -or $cms.SignerInfos[0].Certificate.Thumbprint -ne $Thumbprint) { throw 'Unexpected CMS signer' }
    $attr = @($cms.SignerInfos[0].SignedAttributes | Where-Object { $_.Oid.Value -eq '1.3.6.1.4.1.311.2.1.12' })
    if ($attr.Count -ne 1 -or $attr[0].Values.Count -ne 1) { throw 'Missing signed description' }
    # SignTool encodes the program name as Unicode and the link as an IA5 URL.
    # SignTool can pad an odd-length IA5 URL with one ASCII space (hosted Windows fixture).
    $urls = @($Url)
    if ($Url.Length % 2) { $urls += "$Url " }
    foreach ($candidate in $urls) {
        $der = [System.Formats.Asn1.AsnWriter]::new('DER')
        $outer = [System.Formats.Asn1.Asn1Tag]::new('ContextSpecific', 0, $true)
        $link = [System.Formats.Asn1.Asn1Tag]::new('ContextSpecific', 1, $true)
        $inner = [System.Formats.Asn1.Asn1Tag]::new('ContextSpecific', 0)
        $null = $der.PushSequence()
        $null = $der.PushSequence($outer)
        $der.WriteCharacterString('BMPString', $Title, $inner)
        $der.PopSequence($outer)
        $null = $der.PushSequence($link)
        $der.WriteCharacterString('IA5String', $candidate, $inner)
        $der.PopSequence($link)
        $der.PopSequence()
        if ([Convert]::ToHexString($der.Encode()) -ceq [Convert]::ToHexString($attr[0].Values[0].RawData)) { return }
    }
    throw 'Signed description or URL mismatch'
}

function Confirm-NativeIdentity([string] $Path, [switch] $Signed) {
    $project = $env:RELEASE_PROJECT
    $source = if ($env:DISCLOSE_REPOSITORY -eq 'true') { "https://github.com/ITERHOM/$project" } else { 'https://iterhom.com' }
    $date = Assert-NativeResource $Path $project $env:TAG.Substring(1) $env:GITHUB_SHA $source
    if ($date -cne $env:NATIVE_DATE) { throw 'Resource timestamp differs from CLI build' }
    if ($Signed) {
        $signer = (Get-AuthenticodeSignature -LiteralPath $Path).SignerCertificate
        if (!$env:SIGNING_URL) { throw 'Missing expected signing URL' }
        Assert-SignedDescription $Path "ITERHOM $project" $env:SIGNING_URL $signer.Thumbprint
    }
    return $date
}
