# Run before opening the project, if the package was extracted somewhere other than C:\RetailBI_Fixed.
# This edits only the DataFolder Power Query parameter in the model definition, not the data.
$ErrorActionPreference = 'Stop'
$folder = Join-Path $PSScriptRoot 'data'
$path = Join-Path $PSScriptRoot 'Retail.SemanticModel\model.bim'
if (!(Test-Path (Join-Path $folder 'Historical.csv'))) { throw 'Extract the full ZIP before running this script.' }
$model = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
$p = @($model.model.expressions | Where-Object { $_.name -eq 'DataFolder' })
if ($p.Count -ne 1) { throw 'DataFolder parameter not found or ambiguous.' }
$p[0].expression = '"' + $folder.Replace('"','""') + '" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]'
$json = $model | ConvertTo-Json -Depth 100
[System.IO.File]::WriteAllText($path, $json, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "DataFolder set to $folder. Open Retail.pbip in Power BI Desktop."
