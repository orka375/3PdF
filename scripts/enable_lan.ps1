# Run once as administrator to permit access only from the local subnet.
#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$lanRuleName = '3PdF-LAN-HTTP-8000'
$existingLanRule = Get-NetFirewallRule -Name $lanRuleName -ErrorAction SilentlyContinue
if ($existingLanRule) {
    Set-NetFirewallRule -Name $lanRuleName -Enabled True -Direction Inbound -Action Allow -Profile Any -ErrorAction Stop
    $existingLanRule | Get-NetFirewallPortFilter | Set-NetFirewallPortFilter -Protocol TCP -LocalPort 8000 -ErrorAction Stop
    $existingLanRule | Get-NetFirewallAddressFilter | Set-NetFirewallAddressFilter -RemoteAddress LocalSubnet -ErrorAction Stop
} else {
    New-NetFirewallRule -Name $lanRuleName -DisplayName '3 PdF - Zugriff im lokalen Netz (TCP 8000)' `
        -Direction Inbound -Action Allow -Enabled True -Profile Any -Protocol TCP -LocalPort 8000 `
        -RemoteAddress LocalSubnet -ErrorAction Stop | Out-Null
}
Write-Output 'LAN-Zugriff auf TCP 8000 für Geräte im lokalen Subnetz freigegeben.'
