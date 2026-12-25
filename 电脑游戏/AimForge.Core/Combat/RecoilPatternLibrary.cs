using System.Globalization;

namespace AimForge.Core.Combat;

public static class RecoilPatternLibrary
{
    public static IReadOnlyList<WeaponKind> SupportedWeapons { get; } =
        [WeaponKind.Ak47, WeaponKind.M4A4, WeaponKind.Vandal, WeaponKind.Phantom];

    private static readonly Dictionary<WeaponKind, RecoilPattern> Patterns = new()
    {
        [WeaponKind.Ak47] = ReadCsgo(WeaponKind.Ak47, 0.1f),
        [WeaponKind.M4A4] = ReadCsgo(WeaponKind.M4A4, 0.09f),
        [WeaponKind.Vandal] = new(WeaponKind.Vandal, [], 1f / 9.75f, 25),
        [WeaponKind.Phantom] = new(WeaponKind.Phantom, [], 1f / 11f, 30)
    };

    public static RecoilPattern Get(WeaponKind weapon) => Patterns[weapon];

    private static RecoilPattern ReadCsgo(WeaponKind weapon, float period)
    {
        var assembly = typeof(RecoilPatternLibrary).Assembly;
        using var stream = assembly.GetManifestResourceStream($"AimForge.Core.Combat.Data.{weapon}.csv")
            ?? throw new InvalidDataException($"Missing {weapon} reference");
        using var reader = new StreamReader(stream);
        var steps = new List<RecoilStep>(30);
        if (reader.ReadLine() != "shot,x,y") throw new InvalidDataException();
        while (reader.ReadLine() is { } line)
        {
            var row = line.Split(',');
            if (row.Length != 3 || int.Parse(row[0], CultureInfo.InvariantCulture) != steps.Count)
                throw new InvalidDataException(line);
            // CSV x is positive left. AimForge yaw increases to the right.
            var yaw = -float.Parse(row[1], CultureInfo.InvariantCulture);
            var pitch = float.Parse(row[2], CultureInfo.InvariantCulture);
            if (!float.IsFinite(yaw) || !float.IsFinite(pitch)) throw new InvalidDataException(line);
            steps.Add(new RecoilStep(yaw, pitch));
        }
        if (steps.Count != 30) throw new InvalidDataException();
        return new RecoilPattern(weapon, steps.AsReadOnly(), period, steps.Count);
    }
}
