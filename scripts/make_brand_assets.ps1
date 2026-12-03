param(
    [string]$AssetsDir = (Join-Path $PSScriptRoot '..\app\bot\assets')
)

Add-Type -AssemblyName System.Drawing

$gold = [System.Drawing.Color]::FromArgb(220, 205, 168, 96)
$goldSoft = [System.Drawing.Color]::FromArgb(150, 205, 168, 96)
$goldPale = [System.Drawing.Color]::FromArgb(245, 232, 196)

function New-Canvas {
    param([int]$Width, [int]$Height)
    $bitmap = [System.Drawing.Bitmap]::new($Width, $Height)
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $graphics.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $graphics.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $rect = [System.Drawing.Rectangle]::new(0, 0, $Width, $Height)
    $brush = [System.Drawing.Drawing2D.LinearGradientBrush]::new(
        $rect,
        [System.Drawing.Color]::FromArgb(8, 8, 10),
        [System.Drawing.Color]::FromArgb(32, 28, 22),
        35
    )
    $graphics.FillRectangle($brush, $rect)
    $brush.Dispose()
    return @($bitmap, $graphics)
}

function Add-Glow {
    param($Graphics, [int]$X, [int]$Y, [int]$Size)
    $path = [System.Drawing.Drawing2D.GraphicsPath]::new()
    $path.AddEllipse($X, $Y, $Size, $Size)
    $glow = [System.Drawing.Drawing2D.PathGradientBrush]::new($path)
    $glow.CenterColor = [System.Drawing.Color]::FromArgb(80, 198, 155, 82)
    $glow.SurroundColors = [System.Drawing.Color[]]@([System.Drawing.Color]::FromArgb(0, 0, 0, 0))
    $Graphics.FillPath($glow, $path)
    $glow.Dispose()
    $path.Dispose()
}

function Save-Png {
    param($Bitmap, [string]$Path)
    $dir = Split-Path -Parent $Path
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    $Bitmap.Save($Path, [System.Drawing.Imaging.ImageFormat]::Png)
    $Bitmap.Dispose()
}

# ---------- Wide banner ----------
$width = 1280
$height = 720
$banner, $g = New-Canvas -Width $width -Height $height
Add-Glow -Graphics $g -X 100 -Y -180 -Size 1080

$linePen = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(20, 212, 175, 55), 1)
for ($i = -220; $i -lt 1400; $i += 90) {
    $g.DrawLine($linePen, $i, 0, $i + 260, $height)
}
$linePen.Dispose()

$framePen = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(80, 198, 155, 82), 1)
$g.DrawRectangle($framePen, 44, 44, $width - 88, $height - 88)
$framePen.Dispose()

$emblemPen = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(70, 205, 168, 96), 1)
$g.DrawEllipse($emblemPen, 880, 170, 300, 380)
$emblemPen.Dispose()

$scissorPen = [System.Drawing.Pen]::new($gold, 5)
$scissorPen.StartCap = [System.Drawing.Drawing2D.LineCap]::Round
$scissorPen.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
$g.DrawLine($scissorPen, 985, 255, 1115, 405)
$g.DrawLine($scissorPen, 1115, 255, 985, 405)
$g.DrawEllipse($scissorPen, 940, 395, 72, 72)
$g.DrawEllipse($scissorPen, 1088, 395, 72, 72)
$scissorPen.Dispose()

$pivot = [System.Drawing.SolidBrush]::new($gold)
$g.FillEllipse($pivot, 1042, 326, 16, 16)
$pivot.Dispose()

$titleFont = [System.Drawing.Font]::new('Georgia', 112, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$subFont = [System.Drawing.Font]::new('Segoe UI', 18, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$smallFont = [System.Drawing.Font]::new('Segoe UI', 12, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$titleBrush = [System.Drawing.SolidBrush]::new($goldPale)
$subBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(190, 205, 168, 96))
$smallBrush = [System.Drawing.SolidBrush]::new([System.Drawing.Color]::FromArgb(140, 200, 190, 175))

$format = [System.Drawing.StringFormat]::new()
$format.Alignment = [System.Drawing.StringAlignment]::Center
$format.LineAlignment = [System.Drawing.StringAlignment]::Center

$g.DrawString('VEYRO', $titleFont, $titleBrush, [System.Drawing.RectangleF]::new(80, 250, 760, 160), $format)
$g.DrawString('B A R B E R S H O P', $subFont, $subBrush, [System.Drawing.RectangleF]::new(80, 405, 760, 40), $format)
$g.DrawString('PREMIUM GROOMING  •  MOSCOW', $smallFont, $smallBrush, [System.Drawing.RectangleF]::new(80, 460, 760, 30), $format)

$decoPen = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(120, 205, 168, 96), 1)
$g.DrawLine($decoPen, 180, 425, 330, 425)
$g.DrawLine($decoPen, 590, 425, 740, 425)
$decoPen.Dispose()

$g.Dispose()
$bannerPath = Join-Path $AssetsDir 'banner.png'
Save-Png -Bitmap $banner -Path $bannerPath

# ---------- Square logo ----------
$logoSize = 512
$logo, $lg = New-Canvas -Width $logoSize -Height $logoSize
Add-Glow -Graphics $lg -X 20 -Y 20 -Size 472

$logoFrame = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(90, 198, 155, 82), 1)
$lg.DrawRectangle($logoFrame, 18, 18, $logoSize - 36, $logoSize - 36)
$lg.DrawEllipse($logoFrame, 56, 56, $logoSize - 112, $logoSize - 112)
$logoFrame.Dispose()

$vFont = [System.Drawing.Font]::new('Georgia', 230, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$brandFont = [System.Drawing.Font]::new('Segoe UI', 20, [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)
$vBrush = [System.Drawing.SolidBrush]::new($goldPale)
$brandBrush = [System.Drawing.SolidBrush]::new($goldSoft)

$lg.DrawString('V', $vFont, $vBrush, [System.Drawing.RectangleF]::new(0, 120, $logoSize, 240), $format)
$lg.DrawString('V E Y R O', $brandFont, $brandBrush, [System.Drawing.RectangleF]::new(0, 360, $logoSize, 40), $format)

$lg.Dispose()
$logoPath = Join-Path $AssetsDir 'logo.png'
Save-Png -Bitmap $logo -Path $logoPath

Write-Output "Saved: $bannerPath"
Write-Output "Saved: $logoPath"
