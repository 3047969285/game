namespace AimForge.App.UI;

public readonly struct Vector4(float x, float y, float z, float w)
{
    public float X { get; } = x;
    public float Y { get; } = y;
    public float Z { get; } = z;
    public float W { get; } = w;

    public static Vector4 White => new(1f, 1f, 1f, 1f);
    public static Vector4 Green => new(0.35f, 1f, 0.55f, 1f);
    public static Vector4 Dim => new(0.72f, 0.76f, 0.82f, 1f);
    public static Vector4 Panel => new(0.14f, 0.16f, 0.20f, 0.98f);
    public static Vector4 PanelHeader => new(0.10f, 0.38f, 0.28f, 1f);
    public static Vector4 PanelBorder => new(0.30f, 0.95f, 0.55f, 1f);
    public static Vector4 Button => new(0.20f, 0.24f, 0.30f, 1f);
    public static Vector4 ButtonHover => new(0.26f, 0.32f, 0.40f, 1f);
    public static Vector4 ButtonActive => new(0.15f, 0.72f, 0.45f, 1f);
    public static Vector4 Accent => new(0.20f, 0.85f, 0.55f, 1f);
    public static Vector4 MenuBg => new(0.07f, 0.09f, 0.12f, 1f);
    public static Vector4 Red => new(1f, 0.45f, 0.35f, 1f);
    public static Vector4 Yellow => new(1f, 0.85f, 0.35f, 1f);
}
