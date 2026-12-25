namespace AimForge.App;

internal static class Storage
{
    public static readonly bool SmokeTest = Environment.GetCommandLineArgs().Contains("--smoke-test");
    public static readonly string Root = SmokeTest
        ? Directory.CreateTempSubdirectory("AimForge-test-").FullName
        : OperatingSystem.IsMacOS()
        ? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),
            "Library", "Application Support", "AimForge")
        : AppContext.BaseDirectory;
}
