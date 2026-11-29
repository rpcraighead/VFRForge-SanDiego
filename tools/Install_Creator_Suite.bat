@echo off
title Install Creator Suite (FreeCAD, KiCad, OBS Studio, ArtCraft Suite)
echo ============================================================================
echo   Installing FreeCAD, KiCad, OBS Studio, and the ArtCraft Suite via winget
echo ============================================================================
echo.

for %%P in (
    FreeCAD.FreeCAD
    KiCad.KiCad
    OBSProject.OBSStudio
    ArtCraft.ArtCraft
    ArtCraft.MaterialCraft
    ArtCraft.TextureCraft
    ArtCraft.CraftAnything
    ArtCraft.CadCraft
    ArtCraft.PhotoCraft
    ArtCraft.VectorCraft
    ArtCraft.LightCraft
    ArtCraft.DesignCraft
    ArtCraft.EffectCraft
    ArtCraft.FilmCraft
    ArtCraft.SoundCraft
) do (
    echo --- Installing %%P ---
    winget install --id %%P --exact --accept-package-agreements --accept-source-agreements
    echo.
)

echo ============================================================================
echo   All requested packages processed! Press any key to close.
echo ============================================================================
pause
