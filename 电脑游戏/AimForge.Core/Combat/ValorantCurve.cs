namespace AimForge.Core.Combat;

// Hip-fire data from valorant.gs/weapons/{vandal,phantom}. Index zero is the first round.
// The yaw curve gives magnitude only. Never turn it into a deterministic left/right pattern.
public readonly record struct SprayGuide(float Pitch, float YawMagnitude, float Spread);

public sealed class ValorantCurve
{
    private readonly (float X, float Y)[] _pitch, _yaw, _spread;
    public int ProtectedShots { get; }
    public double Recovery { get; }

    private ValorantCurve(int protectedShots, double recovery, (float,float)[] pitch, (float,float)[] yaw, (float,float)[] spread)
    {
        ProtectedShots = protectedShots;
        Recovery = recovery;
        (_pitch, _yaw, _spread) = (pitch, yaw, spread);
    }

    private static readonly ValorantCurve Vandal = new(6, .38,
        [(0,0),(1,.4f),(2,.9f),(7,7.6f),(8.77f,7.455f),(10.49f,8.084f),(12.8f,7.535f),
         (14.87f,8.163f),(17.61f,7.773f),(19.82f,8.362f),(22.2f,7.931f)],
        [(0,0),(3,.15f),(12.35f,2),(14.95f,1.938f),(17.17f,2.081f),(19.31f,1.938f),
         (21.81f,2.119f),(24.05f,1.92f)],
        [(0,.25f),(1,.3f),(2,.35f),(5,1)]);

    private static readonly ValorantCurve Phantom = new(8, .35,
        [(0,0),(1,.3f),(2,.7f),(7,6.4f),(9.08f,6.767f),(12.3f,6.474f),(15.28f,6.963f),
         (18.2f,6.673f),(21.13f,7.124f),(24.75f,6.705f),(27.91f,7.092f)],
        [(0,0),(3.16f,.092f),(13,1.8f),(15.56f,1.737f),(18.19f,1.835f),(20.34f,1.703f),
         (22.01f,1.805f),(24.02f,1.699f),(26.21f,1.825f),(28.09f,1.714f)],
        [(0,.2f),(1,.28f),(2,.36f),(4,.9f)]);

    public static ValorantCurve For(WeaponKind weapon) => weapon switch
    {
        WeaponKind.Vandal => Vandal,
        WeaponKind.Phantom => Phantom,
        _ => throw new ArgumentOutOfRangeException(nameof(weapon))
    };

    public SprayGuide Sample(float index, bool crouched)
    {
        float scale = crouched ? .85f : 1f;
        return new(At(_pitch, index) * scale, At(_yaw, index) * scale, At(_spread, index) * scale);
    }

    private static float At((float X, float Y)[] points, float index)
    {
        if (index <= 0) return points[0].Y;
        for (int i = 1; i < points.Length; i++)
        {
            var (x, y) = points[i];
            if (index > x) continue;
            var (start, value) = points[i - 1];
            return value + (y - value) * ((index - start) / (x - start));
        }
        return points[^1].Y;
    }
}
