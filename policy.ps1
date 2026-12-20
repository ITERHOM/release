function Assert-InputFile([string] $Path, [string] $Architecture, [string] $Digest) {
    $machines = @{ amd64 = 0x8664; arm64 = 0xaa64 }
    if (!$machines.ContainsKey($Architecture) -or $Digest -notmatch '\A[0-9a-f]{64}\z' -or
        (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $Digest) {
        throw "Unapproved input for $Architecture"
    }
    $reader = [IO.BinaryReader]::new([IO.File]::OpenRead($Path))
    try {
        if ($reader.ReadUInt16() -ne 0x5a4d) { throw 'Invalid DOS header' }
        $reader.BaseStream.Position = 60
        $reader.BaseStream.Position = $reader.ReadUInt32()
        if ($reader.ReadUInt32() -ne 0x4550 -or $reader.ReadUInt16() -ne $machines[$Architecture]) {
            throw "Unexpected PE architecture for $Architecture"
        }
    } finally { $reader.Dispose() }
}

function Assert-SignedFile([string] $Path) {
    $sig = Get-AuthenticodeSignature -LiteralPath $Path
    if ($sig.Status -ne 'Valid' -or $sig.SignatureType -ne 'Authenticode' -or
        !$sig.TimeStamperCertificate -or
        $sig.SignerCertificate.Subject -notmatch '(?:^|,\s*)O=ITERHOM LTD(?:,|$)' -or
        $sig.SignerCertificate.Subject -notmatch '^CN=ITERHOM LTD,' -or
        $sig.SignerCertificate.Subject -match '(?:^|,\s*)(STREET|PostalCode|PC|2\.5\.4\.(9|17))=') {
        throw "Expected a timestamped ITERHOM LTD Authenticode signature on $Path"
    }
}
