param([string]$OutputPath = (Join-Path $PSScriptRoot 'share-card.png'))

Add-Type -AssemblyName System.Drawing
$bitmap = [System.Drawing.Bitmap]::new(1200, 630)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$graphics.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
function Get-CardColor([string]$Hex) { [System.Drawing.ColorTranslator]::FromHtml($Hex) }
function Draw-CardText([string]$Text, [float]$Size, [string]$Color, [float]$X, [float]$Y, [bool]$Bold = $false) {
    $style = if ($Bold) { [System.Drawing.FontStyle]::Bold } else { [System.Drawing.FontStyle]::Regular }
    $font = [System.Drawing.Font]::new('Segoe UI', $Size, $style, [System.Drawing.GraphicsUnit]::Pixel)
    $brush = [System.Drawing.SolidBrush]::new((Get-CardColor $Color))
    try { $graphics.DrawString($Text, $font, $brush, $X, $Y) } finally { $brush.Dispose(); $font.Dispose() }
}
try {
    $background = [System.Drawing.Drawing2D.LinearGradientBrush]::new(
        [System.Drawing.Rectangle]::new(0, 0, 1200, 630), (Get-CardColor '#101725'),
        (Get-CardColor '#20364A'), 20.0)
    try { $graphics.FillRectangle($background, 0, 0, 1200, 630) } finally { $background.Dispose() }
    $accent = [System.Drawing.SolidBrush]::new((Get-CardColor '#83E6C5'))
    try { $graphics.FillRectangle($accent, 66, 70, 48, 5) } finally { $accent.Dispose() }
    Draw-CardText 'WORKFLOW PILOT' 22 '#83E6C5' 65 91 $true
    Draw-CardText 'Reviewable' 72 '#EDF3FF' 60 157 $true
    Draw-CardText 'follow-ups' 72 '#EDF3FF' 60 240 $true
    Draw-CardText 'Intake, approval and delivery simulation' 26 '#AABBD1' 66 353
    Draw-CardText 'Interactive n8n + Python example' 22 '#AABBD1' 66 535
    $border = [System.Drawing.Pen]::new((Get-CardColor '#34445C'), 2)
    $panel = [System.Drawing.SolidBrush]::new((Get-CardColor '#192437'))
    try {
        foreach ($top in @(126, 258, 390)) {
            $graphics.FillRectangle($panel, 785, $top, 340, 96)
            $graphics.DrawRectangle($border, 785, $top, 340, 96)
        }
        $graphics.DrawLine($border, 955, 222, 955, 258)
        $graphics.DrawLine($border, 955, 354, 955, 390)
    } finally { $panel.Dispose(); $border.Dispose() }
    Draw-CardText '01   Intake' 27 '#83E6C5' 809 155 $true
    Draw-CardText '02   Human review' 27 '#83E6C5' 809 287 $true
    Draw-CardText '03   Simulate' 27 '#83E6C5' 809 419 $true
    $bitmap.Save($OutputPath, [System.Drawing.Imaging.ImageFormat]::Png)
} finally { $graphics.Dispose(); $bitmap.Dispose() }
