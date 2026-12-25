namespace AimForge.Core.Training;

public readonly struct TrainingFrameResult
{
    public required TrainingSceneState Scene { get; init; }
    public required TrainingHudState Hud { get; init; }
}
