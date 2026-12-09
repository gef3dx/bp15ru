$pages = @("home","bureau","ossetia","dmc-mice","programs","exclusive")
foreach ($p in $pages) {
    $path = "D:\Desk\WORK\bp15ru\${p}_raw.txt"
    $content = Get-Content $path -Raw
    Write-Output "=== $p ==="
    $matches = [regex]::Matches($content, 'class="section[^"]*"')
    foreach ($m in $matches) { Write-Output "  Section class: $($m.Value)" }
    $h2s = [regex]::Matches($content, '<h2>([^<]*)</h2>')
    foreach ($h in $h2s) { Write-Output "  H2: $($h.Groups[1].Value)" }
    $ebs = [regex]::Matches($content, '<div class="eyebrow[^"]*">([^<]*)</div>')
    foreach ($e in $ebs) { Write-Output "  Eyebrow: $($e.Groups[1].Value)" }
    Write-Output ""
}
