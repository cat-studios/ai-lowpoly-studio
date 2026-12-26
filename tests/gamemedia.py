"""Made-up recordings for the gameplay tests (ffmpeg's own test pictures and tones, never real footage)."""
import subprocess


def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-nostdin", "-v", "error", *map(str, args)], check=True, stdin=subprocess.DEVNULL)


def clip(path, seconds=60, burst=(30, 33), sound=True, size="640x360", black=None, tracks=1):
    """Grey and quiet, moving and loud in `burst`, black in `black`; a keyframe every second. Track n is a tone of
    440 * (n + 1) Hz. Returns path."""
    def during(span):
        return f"gte(t,{span[0]})*lt(t,{span[1]})"
    pics = [f"color=gray:s={size}:r=30[g]", f"testsrc2=s={size}:r=30[m]",
            f"[g][m]overlay=enable='{during(burst)}'"
            + (f",drawbox=c=black:t=fill:enable='{during(black)}'" if black else "") + ",format=yuv420p[v]"]
    n = tracks if sound else 0
    tones = [f"sine=f={440 * (k + 1)}:r=48000,volume='if({during(burst)},1,0.02)':eval=frame[a{k}]" for k in range(n)]
    ff("-filter_complex", ";".join(pics + tones), "-map", "[v]", *[x for k in range(n) for x in ("-map", f"[a{k}]")],
       "-t", seconds, "-c:v", "libx264", "-preset", "ultrafast", "-g", 30, "-c:a", "aac", path)
    return path
