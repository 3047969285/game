using AimForge.Core.Combat;
using AimForge.Core.Settings;
using AimForge.Core.Training;
using AimForge.Core.Training.Modes;

namespace AimForge.Tests;

public class YawTests
{
    private static TrainingFrameInput Input(WeaponKind weapon, float dt) => new()
    {
        SelectedWeapon = weapon, DeltaSeconds = dt, CameraYaw = 90, CameraPitch = 0,
        PrimaryFireDown = true, PrimaryFirePressed = false,
        Settings = new AimSettings(), HorizontalGuide = true
    };

    [Theory]
    [InlineData(6)]
    [InlineData(8)]
    public void ProtectedRoundsChanceAndTimedTransition(int count)
    {
        var yaw = new YawGuide();
        yaw.Start(true);
        for (int i = 0; i < count; i++) yaw.Roll(i, count, i * .1, 0);
        Assert.Equal(2, yaw.Offset(2, 1));
        yaw.Roll(count, count, 1, .10);
        Assert.True(yaw.CanSwitch(count + 1, count, 1.1));
        yaw.Roll(count + 1, count, 1.1, .099);
        Assert.Equal(2, yaw.Offset(2, 1.1));
        Assert.Equal(0, yaw.Offset(2, 1.4), 5);
        Assert.False(yaw.CanSwitch(count + 2, count, 1.69));
        Assert.True(yaw.CanSwitch(count + 2, count, 1.7));
        Assert.Equal(-2, yaw.Offset(2, 1.7), 5);
    }

    [Theory]
    [InlineData(WeaponKind.Ak47, 2.43f)]
    [InlineData(WeaponKind.M4A4, 3.07f)]
    [InlineData(WeaponKind.Vandal, 2.50f)]
    [InlineData(WeaponKind.Phantom, 2.50f)]
    public void ReloadBlocksThenResumes(WeaponKind weapon, float seconds)
    {
        var mode = new RecoilTrainingMode();
        mode.Update(Input(weapon, 0));
        var before = mode.Update(Input(weapon, .34f)).Scene.Shots;
        mode.Update(Input(weapon, 0) with { ReloadPressed = true });
        var during = mode.Update(Input(weapon, seconds - .01f));
        Assert.Equal(before, during.Scene.Shots);
        Assert.InRange(during.Scene.ReloadProgress, .99f, 1);
        var ready = mode.Update(Input(weapon, .011f));
        Assert.Equal(1, ready.Scene.Shots);
        Assert.Equal(0, ready.Scene.ReloadProgress);
        Assert.Equal(0, ready.Scene.TraceOffset.Length(), 4);
    }

    [Theory]
    [InlineData(WeaponKind.Phantom)]
    [InlineData(WeaponKind.Vandal)]
    public void LateralGuideUsesTableUntilProtectionEndsAndRecovers(WeaponKind weapon)
    {
        var mode = new RecoilTrainingMode();
        var dt = 4 * RecoilPatternLibrary.Get(weapon).SecondsPerShot;
        mode.Update(Input(weapon, 0));
        var s = mode.Update(Input(weapon, dt)).Scene;
        Assert.Equal(ValorantCurve.For(weapon).Sample(4, false).YawMagnitude, Math.Abs(s.TraceOffset.X), 5);
        Assert.Empty(s.BulletMarks);
        mode.Update(Input(weapon, 0) with { PrimaryFireDown = false });
        Assert.Equal(0, mode.Update(Input(weapon, .5f) with { PrimaryFireDown = false }).Scene.TraceOffset.Length());
        mode.Reset();
        mode.Update(Input(weapon, 0) with { HorizontalGuide = false });
        Assert.Equal(0, mode.Update(Input(weapon, dt) with { HorizontalGuide = false }).Scene.TraceOffset.X);
    }
}
