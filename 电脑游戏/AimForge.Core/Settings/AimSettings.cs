namespace AimForge.Core.Settings;

public sealed class AimSettings
{
    public GameProfile Profile { get; set; } = GameProfile.Csgo;
    public int MouseDpi { get; set; } = 800;
    public float InGameSensitivity { get; set; } = 1.0f;
    public float HorizontalFov { get; set; } = 90f;

    public float Edpi => MouseDpi * InGameSensitivity;

    /// <summary>Centimeters per 360° turn (horizontal).</summary>
    public float CmPer360 =>
        Edpi <= 0f
            ? 0f
            : 2.54f * 360f / (Edpi * Profile.YawMultiplier);

    public float ViewFov(float aspect)
    {
        if (Profile.Kind == GameProfileKind.Valorant) return HorizontalFov;
        var half = MathF.Tan(HorizontalFov * MathF.PI / 360f);
        return MathF.Atan(half * aspect * 0.75f) * 360f / MathF.PI;
    }

    public void ApplyProfileDefaults(GameProfile profile)
    {
        Profile = profile;
        HorizontalFov = profile.DefaultHorizontalFov;
        InGameSensitivity = profile.DefaultSensitivity;
    }

    public float DegreesPerMouseCount(float deltaCounts)
    {
        if (MouseDpi <= 0)
        {
            return 0f;
        }

        return deltaCounts * InGameSensitivity * Profile.YawMultiplier;
    }
}
