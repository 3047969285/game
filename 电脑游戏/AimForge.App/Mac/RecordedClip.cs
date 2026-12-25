using System.Runtime.InteropServices;

namespace AimForge.App;

internal sealed class RecordedClip : IDisposable
{
    private IntPtr _player;

    public unsafe RecordedClip(string name)
    {
        using var stream = typeof(RecordedClip).Assembly.GetManifestResourceStream($"AimForge.App.Assets.{name}.wav")!;
        var data = new byte[stream.Length];
        stream.ReadExactly(data);
        fixed (byte* p = data)
            _player = af_pcm(p + 44, (data.Length - 44) / 2);
        if (_player == 0 && Storage.SmokeTest) throw new InvalidOperationException("音频缓冲初始化失败");
    }

    public RecordedClip(byte[] data) => _player = af_load(data, data.Length);
    public void Play() => af_play(_player);
    public void Stop() => af_stop(_player);

    public void Dispose()
    {
        af_free(_player);
        _player = 0;
    }

    [DllImport("AimMac")] private static extern unsafe IntPtr af_pcm(byte* data, int count);
    [DllImport("AimMac", EntryPoint = "af_silence")] public static extern void Silence();
    [DllImport("AimMac")] private static extern IntPtr af_load(byte[] data, int count);
    [DllImport("AimMac")] private static extern void af_play(IntPtr player);
    [DllImport("AimMac")] private static extern void af_stop(IntPtr player);
    [DllImport("AimMac")] private static extern void af_free(IntPtr player);
}
