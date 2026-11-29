# In địa chỉ mọi cổng đang publish của dự án; cổng mở 0.0.0.0 thì in thêm IP LAN/VPN cho máy khác.
# Gọi bởi make urls/dev trên Windows; chỉ đọc trạng thái Docker, không đổi container.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8

# Đường dẫn mở trong trình duyệt theo cổng container; cổng không có ở đây in dạng host:port.
$web = @{ 15173 = @('Web', '/'); 18000 = @('API docs', '/docs'); 16333 = @('Qdrant UI', '/dashboard') }
$names = @{ 15433 = 'PostgreSQL'; 16379 = 'Redis'; 16334 = 'Qdrant gRPC' }

$lines = docker compose -f docker-compose.yml --profile app --profile discord ps --format json
$containers = foreach ($line in $lines) { if ($line.Trim()) { $line | ConvertFrom-Json } }
$rows = foreach ($c in $containers) {
    foreach ($p in $c.Publishers) {
        if ($p.PublishedPort -gt 0 -and $p.URL -notmatch ':') { $p }
    }
}
if (-not $rows) { Write-Host 'Chưa có cổng nào đang publish. Chạy make dev hoặc make up.'; exit 0 }

$public = @()
Write-Host ''
Write-Host 'Trên máy này:'
# Web và API lên đầu, hạ tầng xếp sau.
$order = @(15173, 18000, 16333, 16334, 15433, 16379)
$rows = $rows | Sort-Object TargetPort -Unique | Sort-Object { $i = $order.IndexOf([int]$_.TargetPort); if ($i -lt 0) { 99 } else { $i } }
foreach ($p in $rows) {
    $target = [int]$p.TargetPort
    if ($web.ContainsKey($target)) {
        $label = $web[$target][0]; $addr = "http://localhost:$($p.PublishedPort)$($web[$target][1])"
    } else {
        $label = if ($names.ContainsKey($target)) { $names[$target] } else { "Cổng $target" }
        $addr = "localhost:$($p.PublishedPort)"
    }
    Write-Host ('  {0,-13} {1}' -f $label, $addr)
    if ($p.URL -in @('0.0.0.0', '::') -and $web.ContainsKey($target)) { $public += $p }
}

if ($public) {
    # Bỏ card ảo của WSL/Hyper-V; máy khác chỉ vào được qua Wi-Fi/Ethernet hoặc VPN như Radmin.
    $ips = Get-NetIPAddress -AddressFamily IPv4 |
        Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254\.)' -and $_.InterfaceAlias -notmatch 'vEthernet|Loopback' }
    Write-Host 'Máy khác trong cùng mạng:'
    foreach ($p in $public) {
        $label = $web[[int]$p.TargetPort][0]
        foreach ($ip in $ips) {
            Write-Host ('  {0,-13} http://{1}:{2}{3}   ({4})' -f $label, $ip.IPAddress, $p.PublishedPort,
                $web[[int]$p.TargetPort][1], $ip.InterfaceAlias)
        }
    }
}
