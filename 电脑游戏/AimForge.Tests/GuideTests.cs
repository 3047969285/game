using AimForge.Core.Combat;
using AimForge.Core.Settings;
using AimForge.Core.Training;
using AimForge.Core.Training.Modes;

namespace AimForge.Tests;

public class GuideTests
{
    private static TrainingFrameInput Frame(WeaponKind gun, float dt, float pitch = 0, bool down = true) => new()
    {
        CameraYaw = 90, CameraPitch = pitch, DeltaSeconds = dt,
        PrimaryFireDown = down, PrimaryFirePressed = false,
        Settings = new AimSettings(), SelectedWeapon = gun
    };

    [Theory]
    [InlineData(WeaponKind.Vandal, 7.6f, .25f, 12.35f, 2f, 7.931f)]
    [InlineData(WeaponKind.Phantom, 6.4f, .2f, 13f, 1.8f, 7.092f)]
    public void HipFireKeysAndCrouch(WeaponKind gun, float pitch, float spread, float key, float yaw, float end)
    {
        var c = ValorantCurve.For(gun);
        Assert.Equal(spread, c.Sample(0, false).Spread);
        Assert.Equal(pitch, c.Sample(7, false).Pitch, 4);
        Assert.Equal(pitch * .85f, c.Sample(7, true).Pitch, 4);
        Assert.Equal(yaw * .85f, c.Sample(key, true).YawMagnitude, 4);
        Assert.Equal(spread * .85f, c.Sample(0, true).Spread, 4);
        Assert.Equal(end, c.Sample(29, false).Pitch, 4);
    }

    [Theory]
    [InlineData(30)]
    [InlineData(60)]
    [InlineData(144)]
    [InlineData(240)]
    public void BurstAtDifferentFrameRates(int fps)
    {
        foreach (var gun in new[] { WeaponKind.Vandal, WeaponKind.Phantom })
        {
            var mode = new RecoilTrainingMode();
            var period = RecoilPatternLibrary.Get(gun).SecondsPerShot;
            mode.Update(Frame(gun, 0));
            for (int i = 1; i <= fps; i++)
            {
                var scene = mode.Update(Frame(gun, 1f / fps));
                Assert.Equal((int)Math.Floor((i / (double)fps + 1e-7) / period) + 1, scene.Scene.Shots);
                Assert.Equal(scene.Scene.Shots, scene.Scene.GuideTicks.Count);
                Assert.Empty(scene.Scene.BulletMarks);
                Assert.Equal(0, scene.Hud.Hits + scene.Hud.Misses);
            }
            mode.Update(Frame(gun, .01f, down: false));
            var rest = mode.Update(Frame(gun, .4f, down: false));
            Assert.Equal(0, rest.Scene.TraceOffset.Y);
            int ammoUsed = rest.Scene.Shots;
            var next = mode.Update(Frame(gun, .01f));
            Assert.Equal(ammoUsed + 1, next.Scene.Shots);
            Assert.Single(next.Scene.GuideTicks);
            Assert.Equal(0, next.Scene.TraceOffset.Y, 4);
        }
    }

    [Theory]
    [InlineData(WeaponKind.Vandal, 6)]
    [InlineData(WeaponKind.Phantom, 8)]
    public void ProtectionEndsAfterLastProtectedShotAndReloadReturnsSmoothly(WeaponKind gun, int count)
    {
        var mode = new RecoilTrainingMode();
        var pattern = RecoilPatternLibrary.Get(gun);
        float dt = pattern.SecondsPerShot;
        mode.Update(Frame(gun, 0));
        Assert.Contains("换向保护", mode.Update(Frame(gun, dt * (count - 1))).Hud.StatusLine);
        Assert.Contains("可换向", mode.Update(Frame(gun, dt)).Hud.StatusLine);
        var last = mode.Update(Frame(gun, dt * (pattern.Capacity - count - 1) + .00001f));
        Assert.True(last.Scene.TraceOffset.Y > 6);
        Assert.Equal(0, mode.Update(Frame(gun, .4f)).Scene.TraceOffset.Y);
        var fresh = mode.Update(Frame(gun, 2.11f));
        Assert.Single(fresh.Scene.GuideTicks);
        Assert.Equal(1, fresh.Scene.Shots);
    }

    [Fact]
    public void VerticalCompensationReturnsLastTickToOrigin()
    {
        var mode = new RecoilTrainingMode();
        var gun = WeaponKind.Vandal;
        mode.Update(Frame(gun, 0));
        var result = mode.Update(Frame(gun, 7 / 9.75f, -7.6f));
        Assert.Equal(8, result.Scene.Shots);
        Assert.Equal(7.6f, result.Scene.TraceOffset.Y, 4);
        Assert.Equal(1.65f, result.Scene.GuideTicks[^1].Y, 4);
        Assert.Empty(mode.Update(Frame(WeaponKind.Phantom, 0, down: false)).Scene.GuideTicks);
    }
}
