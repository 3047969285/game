using System.Diagnostics;

namespace AimForge.App.Diagnostics;

// Opt-in smoke runs only. Render callback time excludes presentation and OS input.
internal sealed class FrameProbe
{
    private readonly double[] _interval = new double[100000];
    private readonly double[] _work = new double[100000];
    private long _previous, _start, _bytes, _allocated;
    private int _count;

    public void Begin()
    {
        _previous = _start;
        _start = Stopwatch.GetTimestamp();
        _bytes = GC.GetAllocatedBytesForCurrentThread();
    }

    public void End()
    {
        if (_count == _work.Length) return;
        _allocated += GC.GetAllocatedBytesForCurrentThread() - _bytes;
        _interval[_count] = Stopwatch.GetElapsedTime(_previous, _start).TotalMilliseconds;
        _work[_count++] = Stopwatch.GetElapsedTime(_start).TotalMilliseconds;
    }

    public void Report()
    {
        Console.WriteLine($"{_count} samples, {_allocated / (double)_count:F1} allocated B/frame");
        double t = .5;
        for (int i = 0; i < _count; i++)
        {
            t += _interval[i] / 1000;
            if (_work[i] > 1) Console.WriteLine($"callback at {t:F3}s = {_work[i]:F3}ms");
        }
        Print("interval", _interval);
        Print("callback", _work);
    }

    private void Print(string label, double[] values)
    {
        var samples = values.AsSpan(0, _count);
        samples.Sort();
        Console.WriteLine($"{label} ms P50={samples[_count/2]:F3} P95={samples[(int)(_count*.95)]:F3} " +
            $"P99={samples[(int)(_count*.99)]:F3} max={samples[^1]:F3}");
    }
}
