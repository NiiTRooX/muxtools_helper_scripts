from fractions import Fraction

import soundfile as sf
from muxtools import AudioFile, PathLike, TimeScale, TimeType, get_executable, info, make_output, resolve_timesource_and_scale
from muxtools.audio._sox import _run
from muxtools.utils.types import TimeScaleT, TimeSourceT

__all__ = ["insert_silence"]


def insert_silence(fileIn: AudioFile | PathLike, num_frames: int, startpoint: int, preserve_delay: bool = True, timesource: TimeSourceT = Fraction(24000, 1001), timescale: TimeScaleT = TimeScale.MKV, output: PathLike | None = None, quiet: bool = True) -> AudioFile:
    """
    Uses sox to insert silence.

    Meant to be used with FLAC audio.
    Args:
        fileIn (AudioFile | PathLike): The audio file to be processed.
        num_frames (int): The length of the silence in video frames.
        startpoint (int): The start frame.
    """
    if not isinstance(fileIn, AudioFile):
        fileIn = AudioFile.from_file(fileIn, caller=insert_silence)
    out = make_output(fileIn.file, "flac", "padded", output)
    resolved_ts = resolve_timesource_and_scale(timesource, timescale, caller=insert_silence)
    samplerate = sf.info(fileIn.file).samplerate
    start = resolved_ts.frame_to_time(abs(startpoint), TimeType.EXACT).__float__()
    duration = resolved_ts.frame_to_time(abs(num_frames), TimeType.EXACT).__float__()
    samples = round(samplerate * duration)
    executable = get_executable("sox")
    args = [str(fileIn.file.resolve()), str(out.resolve()), "pad", f"{samples:d}s@{start:f}"]
    info(f"Generating padded track for '{fileIn.file.stem}'...", insert_silence)
    _run(executable, args, quiet, "pad")

    return AudioFile(out.resolve(), fileIn.container_delay if preserve_delay else 0, fileIn.source)
