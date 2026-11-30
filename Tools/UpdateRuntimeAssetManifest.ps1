# Static inventory of exactly the MSBuild runtime copy list. Does not build/run.
$ErrorActionPreference='Stop'
$workspace=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$projectPath=Join-Path $workspace 'Project_Tarkov\src\Project_Tarkov.vcxproj'
[xml]$project=Get-Content -LiteralPath $projectPath -Raw
$ns=[Xml.XmlNamespaceManager]::new($project.NameTable)
$ns.AddNamespace('m','http://schemas.microsoft.com/developer/msbuild/2003')
$copyList=$project.SelectSingleNode('//m:RuntimeAsset',$ns).Include
$projectDir=(Split-Path $projectPath)+'\'
$assetRoot=Join-Path $workspace 'Assets'
$files=[Collections.Generic.Dictionary[string,object]]::new([StringComparer]::OrdinalIgnoreCase)
foreach ($pattern in $copyList.Split(';')) {
    $expanded=$pattern.Replace('$(MSBuildThisFileDirectory)',$projectDir)
    $recursive=$expanded.Contains('**')
    if ($recursive) {
        $root=$expanded.Substring(0,$expanded.IndexOf('**')).TrimEnd('\')
        $filter=Split-Path $expanded -Leaf
        $matches=Get-ChildItem -LiteralPath $root -Recurse -File -Filter $filter
    } else { $matches=Get-ChildItem -Path $expanded -File }
    foreach ($file in $matches) {
        $relative=$file.FullName.Substring($assetRoot.Length+1).Replace('\','/')
        $files[$relative]=[pscustomobject]@{path=$relative;bytes=$file.Length;sha256=(Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant()}
    }
}
$manifest=[ordered]@{format=1;description='Files copied by CopyRuntimeAssets; game-specific private development repository';files=@($files.Values | Sort-Object path)}
$manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $assetRoot 'RuntimeAssets.json') -Encoding utf8
Write-Output "Recorded $($files.Count) runtime files."
