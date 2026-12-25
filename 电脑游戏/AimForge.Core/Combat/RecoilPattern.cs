namespace AimForge.Core.Combat;

public readonly struct RecoilStep
{
    public RecoilStep(float yawDegrees, float pitchDegrees)
    {
        YawDegrees = yawDegrees;
        PitchDegrees = pitchDegrees;
    }

    public float YawDegrees { get; }
    public float PitchDegrees { get; }
}

public sealed class RecoilPattern
{
    public RecoilPattern(WeaponKind weapon, IReadOnlyList<RecoilStep> steps, float secondsPerShot, int capacity)
    {
        Capacity = capacity;
        Weapon = weapon;
        Steps = steps;
        SecondsPerShot = secondsPerShot;
    }

    public int Capacity { get; }
    public bool HasTrace => Steps.Count == Capacity;
    public WeaponKind Weapon { get; }
    public IReadOnlyList<RecoilStep> Steps { get; }
    public float SecondsPerShot { get; }
}
