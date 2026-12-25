namespace AimForge.Core.Combat;

// PC 11.08 specifies 10%, 0.6 s and the initial protected rounds.
// A fair starting side, one draw per eligible shot outside a transition and
// linear motion are trainer conventions. No claim about the game's RNG.
public sealed class YawGuide
{
    public const double Chance = .10;
    public const double Duration = .60;
    private double _start;
    private int _side;

    public void Start(bool positive)
    {
        _side = positive ? 1 : -1;
        _start = double.NegativeInfinity;
    }

    public bool CanSwitch(int index, int protectedCount, double time) =>
        index >= protectedCount && time - _start >= Duration - 1e-7;

    public void Roll(int index, int protectedCount, double time, double draw)
    {
        if (!CanSwitch(index, protectedCount, time) || draw >= Chance) return;
        _side = -_side;
        _start = time;
    }

    public float Offset(float magnitude, double time)
    {
        var t = Math.Clamp((time - _start) / Duration, 0, 1);
        return magnitude * _side * (float)(2 * t - 1);
    }
}
