# Creates a Temporary Access Pass for each given user and prints it once, for the operator (create-test-users.sh).
# The Azure CLI's Graph token cannot manage authentication methods: this signs in to Microsoft Graph with the
# UserAuthenticationMethod.ReadWrite.All scope instead (device code).
param(
    # Comma-separated object IDs (one argument, as bash passes it).
    [Parameter(Mandatory)] [string] $UserIds,
    [int] $LifetimeInMinutes = 120
)
$ErrorActionPreference = 'Stop'
Import-Module Microsoft.Graph.Authentication
Connect-MgGraph -UseDeviceCode -NoWelcome -Scopes 'UserAuthenticationMethod.ReadWrite.All'

foreach ($userId in $UserIds.Split(',')) {
    $body = @{ lifetimeInMinutes = $LifetimeInMinutes; isUsableOnce = $false }
    $pass = Invoke-MgGraphRequest -Method POST -Body $body `
        -Uri "https://graph.microsoft.com/v1.0/users/$userId/authentication/temporaryAccessPassMethods"
    # By object ID: reading the user's name would need one more scope (User.Read.All).
    Write-Output "${userId}: $($pass.temporaryAccessPass) (valid $LifetimeInMinutes minutes)"
}
Disconnect-MgGraph | Out-Null
