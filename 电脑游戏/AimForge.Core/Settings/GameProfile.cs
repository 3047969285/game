namespace AimForge.Core.Settings;

public enum GameProfileKind
{
    Csgo,
    Valorant
}

public sealed class GameProfile
{
    public GameProfileKind Kind { get; init; }
    public string DisplayName { get; init; } = string.Empty;
    public float DefaultHorizontalFov { get; init; }
    public float DefaultSensitivity { get; init; }
    public float YawMultiplier { get; init; }

    public static GameProfile Csgo { get; } = new()
    {
        Kind = GameProfileKind.Csgo,
        DisplayName = "CS:GO Profile",
        DefaultHorizontalFov = 90f,
        DefaultSensitivity = 1.0f,
        YawMultiplier = 0.022f
    };

    public static GameProfile Valorant { get; } = new()
    {
        Kind = GameProfileKind.Valorant,
        DisplayName = "Valorant Profile",
        DefaultHorizontalFov = 103f,
        DefaultSensitivity = 0.4f,
        YawMultiplier = 0.07f
    };

    public static IReadOnlyList<GameProfile> All { get; } = [Csgo, Valorant];
}
