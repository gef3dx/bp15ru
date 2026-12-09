$content = Get-Content 'D:\Desk\WORK\bp15ru\home_raw.txt' -Raw
$matches = [regex]::Matches($content, 'data-title="([^"]+)".*?transform="translate\(([^)]+)\)')
foreach ($m in $matches) {
    Write-Output "$($m.Groups[1].Value) => $($m.Groups[2].Value)"
}
