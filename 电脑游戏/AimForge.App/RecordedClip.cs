using System.Runtime.InteropServices;

namespace AimForge.App;

// Each built-in sample has an independent prepared buffer. Only bundled PCM enters waveOut.
internal sealed class RecordedClip : IDisposable
{
    [StructLayout(LayoutKind.Sequential, Pack = 2)]
    private struct Format
    {
        public ushort Type, Channels;
        public uint Rate, BytesPerSecond;
        public ushort Block, Bits, Extra;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct Header
    {
        public IntPtr Data;
        public uint Length, Recorded;
        public IntPtr User;
        public uint Flags, Loops;
        public IntPtr Next, Reserved;
    }

    private static readonly uint Size = (uint)Marshal.SizeOf<Header>();
    private static readonly int FlagsOffset = (int)Marshal.OffsetOf<Header>(nameof(Header.Flags));
    private IntPtr _device, _header;
    private GCHandle _wav;

    public RecordedClip(string name)
    {
        using var stream = typeof(RecordedClip).Assembly.GetManifestResourceStream($"AimForge.App.Assets.{name}.wav")!;
        var data = new byte[stream.Length];
        stream.ReadExactly(data);
        _wav = GCHandle.Alloc(data, GCHandleType.Pinned);
        var format = new Format { Type = 1, Channels = 1, Rate = 44100, BytesPerSecond = 88200, Block = 2, Bits = 16 };
        if (waveOutOpen(out var device, uint.MaxValue, ref format, 0, 0, 0) != 0) return;
        _device = device;
        _header = Marshal.AllocHGlobal((int)Size);
        var header = new Header { Data = _wav.AddrOfPinnedObject() + 44, Length = (uint)data.Length - 44 };
        Marshal.StructureToPtr(header, _header, false);
        if (waveOutPrepareHeader(device, _header, Size) == 0) return;
        waveOutClose(device);
        _device = 0;
        Marshal.FreeHGlobal(_header);
        _header = 0;
    }

    public void Play()
    {
        if (_device != 0)
        {
            const int inQueue = 16;
            if ((Marshal.ReadInt32(_header, FlagsOffset) & inQueue) != 0) waveOutReset(_device);
            if (waveOutWrite(_device, _header, Size) == 0) return;
        }
        PlaySoundW(_wav.AddrOfPinnedObject(), 0, 7);
    }

    public void Stop()
    {
        if (_device != 0) waveOutReset(_device);
    }

    public void Dispose()
    {
        if (_device != 0)
        {
            Stop();
            if (waveOutUnprepareHeader(_device, _header, Size) != 0) return;
            waveOutClose(_device);
            _device = 0;
            Marshal.FreeHGlobal(_header);
        }
        if (_wav.IsAllocated) _wav.Free();
    }

    [DllImport("winmm.dll")] private static extern uint waveOutOpen(out IntPtr handle, uint id,
        ref Format format, IntPtr callback, IntPtr context, uint flags);
    [DllImport("winmm.dll")] private static extern uint waveOutPrepareHeader(IntPtr h, IntPtr p, uint size);
    [DllImport("winmm.dll")] private static extern uint waveOutWrite(IntPtr h, IntPtr p, uint size);
    [DllImport("winmm.dll")] private static extern uint waveOutReset(IntPtr h);
    [DllImport("winmm.dll")] private static extern uint waveOutUnprepareHeader(IntPtr h, IntPtr p, uint size);
    [DllImport("winmm.dll")] private static extern uint waveOutClose(IntPtr h);
    [DllImport("winmm.dll", ExactSpelling = true)] private static extern bool PlaySoundW(IntPtr p, IntPtr m, uint f);
}
