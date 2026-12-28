# Fits a screenshot onto exactly 1280 x 800, the size the Chrome Web Store asks for, without stretching it.
# Usage: powershell -ExecutionPolicy Bypass -File docs\store\fit-screenshot.ps1 IN.png OUT.png
param([Parameter(Mandatory)][string]$In, [Parameter(Mandatory)][string]$Out)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing
$here = (Get-Location).Path
$source = [System.Drawing.Image]::FromFile([IO.Path]::GetFullPath([IO.Path]::Combine($here, $In)))
# 24-bit colour: the store doesn't want transparency.
$canvas = New-Object System.Drawing.Bitmap 1280, 800, ([System.Drawing.Imaging.PixelFormat]::Format24bppRgb)
$graphics = [System.Drawing.Graphics]::FromImage($canvas)
$graphics.Clear([System.Drawing.ColorTranslator]::FromHtml("#e8eef3"))
$graphics.InterpolationMode = "HighQualityBicubic"
$graphics.PixelOffsetMode = "HighQuality"
$scale = [Math]::Min(1280 / $source.Width, 800 / $source.Height)
$width = [int]($source.Width * $scale)
$height = [int]($source.Height * $scale)
$graphics.DrawImage($source, [int]((1280 - $width) / 2), [int]((800 - $height) / 2), $width, $height)
$canvas.Save([IO.Path]::GetFullPath([IO.Path]::Combine($here, $Out)), [System.Drawing.Imaging.ImageFormat]::Png)
$graphics.Dispose(); $canvas.Dispose(); $source.Dispose()
Write-Host "Saved $Out (1280 x 800)"
