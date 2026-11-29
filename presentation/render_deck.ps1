# Renders presentation/slides.json into a .pptx through PowerPoint COM automation.
# Usage: powershell -ExecutionPolicy Bypass -File presentation/render_deck.ps1 <slides.json> <out.pptx> [pngDir]
# All text lives in the UTF-8 JSON; this file stays ASCII on purpose (Windows PowerShell 5.1).
param([string]$Spec, [string]$Out, [string]$PngDir = "")

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName "Microsoft.Office.Interop.PowerPoint"
$PP = "Microsoft.Office.Interop.PowerPoint"

function Get-Rgb([string]$hex) {
    $r = [Convert]::ToInt32($hex.Substring(0, 2), 16)
    $g = [Convert]::ToInt32($hex.Substring(2, 2), 16)
    $b = [Convert]::ToInt32($hex.Substring(4, 2), 16)
    return $r + 256 * $g + 65536 * $b
}

function Get-Prop($obj, [string]$name, $default) {
    $v = $default
    if ($obj.PSObject.Properties.Name -contains $name -and $null -ne $obj.$name) { $v = $obj.$name }
    if ($v -is [decimal]) { $v = [double]$v }
    return $v
}

function Set-TextStyle($range, $el, $deck) {
    $range.Font.Name = Get-Prop $el "font" $deck.body_font
    $range.Font.Size = Get-Prop $el "size" 16
    $range.Font.Color.RGB = Get-Rgb (Get-Prop $el "color" "1D2433")
    $range.Font.Bold = [int][bool](Get-Prop $el "bold" $false)
    $range.Font.Italic = [int][bool](Get-Prop $el "italic" $false)
    $align = @{ left = 1; center = 2; right = 3 }[(Get-Prop $el "align" "left")]
    $range.ParagraphFormat.Alignment = $align
    $range.ParagraphFormat.SpaceAfter = Get-Prop $el "space_after" 0
}

function Add-Paras($shape, $el, $deck) {
    $tf = $shape.TextFrame
    $tf.WordWrap = -1
    $tf.AutoSize = 0
    $m = Get-Prop $el "margin" 0
    $tf.MarginLeft = $m; $tf.MarginRight = $m; $tf.MarginTop = $m; $tf.MarginBottom = $m
    $tf.VerticalAnchor = @{ top = 1; middle = 3; bottom = 4 }[(Get-Prop $el "valign" "top")]
    $paras = Get-Prop $el "paras" $null
    if ($null -eq $paras) { $paras = @([pscustomobject]@{ text = (Get-Prop $el "text" "") }) }
    $texts = @()
    foreach ($p in $paras) { $texts += [string](Get-Prop $p "text" "") }
    $tf.TextRange.Text = ($texts -join "`r")
    Set-TextStyle $tf.TextRange $el $deck
    $i = 1
    foreach ($p in $paras) {
        $pr = $tf.TextRange.Paragraphs($i)
        foreach ($k in @("size", "color", "bold", "italic", "font", "align", "space_after")) {
            if ($p.PSObject.Properties.Name -contains $k) {
                switch ($k) {
                    "size" { $pr.Font.Size = $p.size }
                    "color" { $pr.Font.Color.RGB = Get-Rgb $p.color }
                    "bold" { $pr.Font.Bold = [int][bool]$p.bold }
                    "italic" { $pr.Font.Italic = [int][bool]$p.italic }
                    "font" { $pr.Font.Name = $p.font }
                    "align" { $pr.ParagraphFormat.Alignment = @{ left = 1; center = 2; right = 3 }[$p.align] }
                    "space_after" { $pr.ParagraphFormat.SpaceAfter = $p.space_after }
                }
            }
        }
        if ((Get-Prop $p "bullet" $false) -or (Get-Prop $el "bullets" $false)) {
            $pr.ParagraphFormat.Bullet.Visible = -1
            $pr.ParagraphFormat.Bullet.Character = 8226
            $pr.ParagraphFormat.Bullet.Font.Color.RGB = Get-Rgb (Get-Prop $el "bullet_color" "FCA311")
            $pr.IndentLevel = 1
            $shape.TextFrame.Ruler.Levels(1).FirstMargin = 0
            $shape.TextFrame.Ruler.Levels(1).LeftMargin = 16
        }
        $i++
    }
}

$shapeTypes = @{ rect = 1; round = 5; oval = 9; chevron = 52; pentagon = 51; arrow = 33; triangle = 7 }

$data = Get-Content -Raw -Encoding UTF8 $Spec | ConvertFrom-Json
$deck = $data.deck
$app = New-Object -ComObject PowerPoint.Application
$pres = $app.Presentations.Add(0)
$pres.PageSetup.SlideWidth = 960
$pres.PageSetup.SlideHeight = 540

try {
$index = 0
foreach ($s in $data.slides) {
    $index++
    $slide = $pres.Slides.Add($index, 12)
    $slide.FollowMasterBackground = 0
    $slide.Background.Fill.Solid()
    $slide.Background.Fill.ForeColor.RGB = Get-Rgb $s.bg
    $animated = @()
    $n = 0
    foreach ($el in $s.elements) {
        $n++
        $shape = $null
        switch ($el.type) {
            "text" {
                $shape = $slide.Shapes.AddTextbox(1, $el.x, $el.y, $el.w, $el.h)
                Add-Paras $shape $el $deck
            }
            "box" {
                $shape = $slide.Shapes.AddShape($shapeTypes[(Get-Prop $el "shape" "round")], $el.x, $el.y, $el.w, $el.h)
                $fill = Get-Prop $el "fill" $null
                if ($null -eq $fill) { $shape.Fill.Visible = 0 } else {
                    $shape.Fill.Solid(); $shape.Fill.ForeColor.RGB = Get-Rgb $fill
                    $shape.Fill.Transparency = (Get-Prop $el "transparency" 0) / 100.0
                }
                $line = Get-Prop $el "line" $null
                if ($null -eq $line) { $shape.Line.Visible = 0 } else {
                    $shape.Line.ForeColor.RGB = Get-Rgb $line; $shape.Line.Weight = [single](Get-Prop $el "line_w" 1.5)
                }
                if ((Get-Prop $el "shape" "round") -eq "round") { $shape.Adjustments.Item(1) = Get-Prop $el "radius" 0.12 }
                if (Get-Prop $el "shadow" $false) {
                    $shape.Shadow.Visible = -1; $shape.Shadow.Blur = 14; $shape.Shadow.OffsetX = 0; $shape.Shadow.OffsetY = 4
                    $shape.Shadow.ForeColor.RGB = 0; $shape.Shadow.Transparency = 0.82
                } else { $shape.Shadow.Visible = 0 }
                if ($el.PSObject.Properties.Name -contains "text" -or $el.PSObject.Properties.Name -contains "paras") {
                    if (-not ($el.PSObject.Properties.Name -contains "valign")) { $el | Add-Member valign "middle" }
                    if (-not ($el.PSObject.Properties.Name -contains "margin")) { $el | Add-Member margin 8 }
                    Add-Paras $shape $el $deck
                }
            }
            "image" {
                $shape = $slide.Shapes.AddPicture($el.path, 0, -1, $el.x, $el.y)
                $shape.LockAspectRatio = -1
                if ($el.PSObject.Properties.Name -contains "w") { $shape.Width = $el.w }
                if ($el.PSObject.Properties.Name -contains "h" -and -not ($el.PSObject.Properties.Name -contains "w")) { $shape.Height = $el.h }
                if ($el.PSObject.Properties.Name -contains "crop_bottom") { $shape.PictureFormat.CropBottom = $el.crop_bottom }
                if (Get-Prop $el "shadow" $false) {
                    $shape.Shadow.Visible = -1; $shape.Shadow.Blur = 18; $shape.Shadow.OffsetX = 0; $shape.Shadow.OffsetY = 6
                    $shape.Shadow.ForeColor.RGB = 0; $shape.Shadow.Transparency = 0.7
                }
            }
            "line" {
                $shape = $slide.Shapes.AddLine($el.x1, $el.y1, $el.x2, $el.y2)
                $shape.Line.ForeColor.RGB = Get-Rgb (Get-Prop $el "color" "5C677D")
                $shape.Line.Weight = [single](Get-Prop $el "weight" 2)
                if (Get-Prop $el "dash" $false) { $shape.Line.DashStyle = 4 }
                if (Get-Prop $el "arrow" $false) { $shape.Line.EndArrowheadStyle = 2 }
            }
            "polyline" {
                $pts = $el.points
                $ff = $slide.Shapes.BuildFreeform(0, $pts[0][0], $pts[0][1])
                for ($k = 1; $k -lt $pts.Count; $k++) { $ff.AddNodes(0, 0, $pts[$k][0], $pts[$k][1]) }
                $shape = $ff.ConvertToShape()
                $shape.Fill.Visible = 0
                $shape.Line.ForeColor.RGB = Get-Rgb (Get-Prop $el "color" "FCA311")
                $shape.Line.Weight = [single](Get-Prop $el "weight" 3)
            }
        }
        $shape.Name = Get-Prop $el "name" ("el" + $n)
        if ($el.PSObject.Properties.Name -contains "anim") { $animated += , @($shape, $el.anim) }
    }

    foreach ($pair in $animated) {
        $shape = $pair[0]; $a = $pair[1]
        $effect = [int]((Get-Prop $a "effect" "Fade") | ForEach-Object { [Enum]::Parse([Type]"$PP.MsoAnimEffect", "msoAnimEffect$_") })
        $trigger = @{ click = 1; with = 2; after = 3 }[(Get-Prop $a "trigger" "after")]
        $fx = $slide.TimeLine.MainSequence.AddEffect($shape, $effect, 0, $trigger)
        $fx.Timing.Duration = Get-Prop $a "dur" 0.5
        $fx.Timing.TriggerDelayTime = Get-Prop $a "delay" 0
        $dir = Get-Prop $a "dir" $null
        if ($null -ne $dir) { $fx.EffectParameters.Direction = [int][Enum]::Parse([Type]"$PP.MsoAnimDirection", "msoAnimDirection$dir") }
    }

    $tr = [int][Enum]::Parse([Type]"$PP.PpEntryEffect", "ppEffect" + $s.transition)
    $slide.SlideShowTransition.EntryEffect = $tr
    $slide.SlideShowTransition.Duration = Get-Prop $s "transition_dur" 1.0
    $slide.NotesPage.Shapes.Placeholders(2).TextFrame.TextRange.Text = $s.notes
    Write-Output ("slide " + $index + " ok (" + $s.elements.Count + " elements, " + $animated.Count + " animations)")
}

$pres.SaveAs($Out)
if ($PngDir -ne "") {
    New-Item -ItemType Directory -Force $PngDir | Out-Null
    Get-ChildItem $PngDir -Filter "*.png" | Remove-Item
    $i = 0
    foreach ($sl in $pres.Slides) { $i++; $sl.Export((Join-Path $PngDir ("slide-{0:D2}.png" -f $i)), "PNG", 1600, 900) }
}
} finally {
    if ($pres) { $pres.Close() }
    if ($app.Presentations.Count -eq 0) { $app.Quit() }
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
}
Write-Output "saved $Out"
