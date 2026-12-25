using AimForge.Core.Combat;
using AimForge.Core.Settings;
using AimForge.Core.Training;
using AimForge.Core.Training.Modes;
using System.Numerics;

namespace AimForge.Tests;

public class RangeTests
{
    private static TrainingFrameInput Frame(float dt, WeaponKind gun = WeaponKind.Ak47,
        float yaw = 90, float pitch = 0, bool down = true, bool pressed = false) => new()
    {
        CameraYaw = yaw, CameraPitch = pitch, DeltaSeconds = dt,
        PrimaryFireDown = down, PrimaryFirePressed = pressed,
        Settings = new AimSettings(), SelectedWeapon = gun
    };

    [Theory]
    [InlineData(30)]
    [InlineData(60)]
    [InlineData(144)]
    [InlineData(240)]
    [InlineData(1000)]
    public void SpraysMeetEveryTickDeadline(int fps)
    {
        foreach (var gun in new[] { WeaponKind.Ak47, WeaponKind.M4A4 })
        {
            var mode = new RecoilTrainingMode();
            var pattern = RecoilPatternLibrary.Get(gun);
            var period = gun == WeaponKind.Ak47 ? 0.1 : 0.09;
            var total = 0;
            for (var i = 0; i <= fps * 4; i++)
            {
                var result = mode.Update(Frame(1f / fps, gun));
                while (total < 30 && Math.Ceiling(total * period * 64) / 64 <= i / (double)fps)
                    total++;
                Assert.Equal(total, result.Scene.Shots);
                Assert.Equal(total, result.Hud.Hits + result.Hud.Misses);
                Assert.Equal(0, result.Hud.LastMetricMs);
            }
            Assert.Equal(30, total);
            var marks = mode.Update(Frame(0, gun)).Scene.BulletMarks;
            Assert.Equal(30, marks.Count);
            Assert.Equal(Enumerable.Range(1, 30), marks.Select(mark => mark.Shot));
            Assert.Equal(8, marks[29].Position.Z, 4);
            Assert.Equal(0, marks[0].Position.X, 4);
            Assert.Equal(1.65f, marks[0].Position.Y, 4);
            Assert.Equal(30, pattern.Steps.Count);
        }
    }

    [Fact]
    public void TracesHaveCorrectAxisAndReferenceSamples()
    {
        var ak = RecoilPatternLibrary.Get(WeaponKind.Ak47);
        var m4 = RecoilPatternLibrary.Get(WeaponKind.M4A4);
        Assert.Equal(0.204522f, ak.Steps[1].YawDegrees);
        Assert.Equal(10.522459f, ak.Steps[29].PitchDegrees);
        Assert.Equal(-0.078207f, m4.Steps[1].YawDegrees);
        Assert.Equal(0.357958f, m4.Steps[1].PitchDegrees);
    }

    [Fact]
    public void NoOriginOffWallAndNoPhantomMarkOnReturn()
    {
        var mode = new RecoilTrainingMode();
        var away = mode.Update(Frame(0, yaw: -90));
        Assert.Empty(away.Scene.BulletMarks);
        Assert.Equal(0, away.Scene.Shots);
        var back = mode.Update(Frame(0.5f));
        Assert.Equal(1, back.Scene.Shots);
        Assert.Single(back.Scene.BulletMarks);
    }

    [Fact]
    public void HorizontalErrorMattersAndOffWallShotsDoNotStickToEdges()
    {
        var mode = new RecoilTrainingMode();
        mode.Update(Frame(0));
        var result = mode.Update(Frame(7f / 64, yaw: 160));
        Assert.Single(result.Scene.BulletMarks);
        Assert.Equal(1, result.Hud.Misses);
        Assert.Equal(1, result.Hud.Hits);
    }

    [Fact]
    public void CompensationCancelsReferenceAndFinishDoesNotLeak()
    {
        var mode = new RecoilTrainingMode();
        var pattern = RecoilPatternLibrary.Get(WeaponKind.Ak47);
        var last = 0d;
        for (var i = 0; i < 30; i++)
        {
            var step = pattern.Steps[i];
            var t = RecoilTrainingMode.Deadline(pattern, i);
            var r = mode.Update(Frame((float)(t - last), yaw: 90 - step.YawDegrees, pitch: -step.PitchDegrees));
            Assert.Equal(i + 1, r.Hud.Hits);
            last = t;
        }
        Assert.Equal(Vector2.Zero, mode.Update(Frame(0)).Scene.TraceOffset);
        mode.Reset();
        var empty = mode.Update(Frame(0, down: false));
        Assert.Empty(empty.Scene.BulletMarks);
        Assert.Equal(0, empty.Hud.Hits);
    }

    [Theory]
    [InlineData(WeaponKind.Vandal, 25, 9.75)]
    [InlineData(WeaponKind.Phantom, 30, 11)]
    public void RhythmHasActualAmmoButNeverInferredHits(WeaponKind gun, int count, double rate)
    {
        var mode = new RecoilTrainingMode();
        mode.Update(Frame(0, gun));
        Assert.Equal(1, mode.Update(Frame((float)(1 / rate - 0.001), gun)).Scene.Shots);
        Assert.Equal(2, mode.Update(Frame(0.002f, gun)).Scene.Shots);
        var result = mode.Update(Frame((float)((count - 2) / rate - 0.001 + 0.000001), gun));
        Assert.Equal(count, result.Scene.Shots);
        Assert.Equal(0, result.Hud.Misses + result.Hud.Hits);
        Assert.Empty(result.Scene.BulletMarks);
        Assert.Equal(count, mode.Update(Frame(2.49f, gun)).Scene.Shots);
        Assert.Equal(1, mode.Update(Frame(0.011f, gun)).Scene.Shots);
    }

    [Fact]
    public void DroppedFrameInterpolatesMouseAndReleaseFreezesGroup()
    {
        var mode = new RecoilTrainingMode();
        mode.Update(Frame(0));
        var r = mode.Update(Frame(0.5f, yaw: 95));
        Assert.Equal(6, r.Scene.Shots);
        Assert.True(r.Scene.BulletMarks[1].Position.X > r.Scene.BulletMarks[2].Position.X);
        mode.Update(Frame(0.01f, down: false));
        Assert.Equal(6, mode.Update(Frame(0.5f)).Scene.Shots);
        var changed = mode.Update(Frame(0.5f, WeaponKind.Phantom, down: false));
        Assert.Empty(changed.Scene.BulletMarks);
        Assert.Equal(0, changed.Hud.Hits);
    }

    [Fact]
    public void DpiChangesDistanceNotCountAndFovMatchesAspect()
    {
        var s = new AimSettings();
        Assert.Equal(2.2f, s.DegreesPerMouseCount(100), 4);
        Assert.Equal(51.954545f, s.CmPer360, 5);
        Assert.Equal(90, s.ViewFov(4f / 3), 3);
        Assert.Equal(106.2602f, s.ViewFov(16f / 9), 3);
        s.MouseDpi = 1600;
        Assert.Equal(2.2f, s.DegreesPerMouseCount(100), 4);
        Assert.Equal(25.977272f, s.CmPer360, 5);
        s.ApplyProfileDefaults(GameProfile.Valorant);
        Assert.Equal(2.8f, s.DegreesPerMouseCount(100), 4);
        Assert.Equal(103, s.ViewFov(16f / 9));
    }

    [Fact]
    public void ReactionPenalizesEarlyPressAndRegistryCanReset()
    {
        var r = new ReactionTrainingMode().Update(Frame(0.01f, pressed: true));
        Assert.Equal(1, r.Hud.Misses);
        foreach (var mode in new TrainingModeRegistry().All)
        {
            mode.Update(Frame(.01f, pressed: true));
            mode.Reset();
            var clean = mode.Update(Frame(.01f, down: false));
            Assert.Equal(0, clean.Hud.Hits + clean.Hud.Misses);
        }
    }
}
