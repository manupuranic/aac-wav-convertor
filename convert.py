import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import av
from tqdm import tqdm


def convert(src: Path, dst: Path, sample_rate: int | None = None) -> tuple[Path, bool, str]:
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        # Open via file object — strips filename extension hint so libavformat
        # probes actual container format (fixes M4A files stored with .aac extension)
        with open(src, "rb") as f:
            with av.open(f) as inp:
                in_stream = inp.streams.audio[0]
                rate = sample_rate or in_stream.codec_context.sample_rate
                # Resample to s16 interleaved — pcm_s16le encoder requires this format
                resampler = av.AudioResampler(format="s16", layout=in_stream.layout.name, rate=rate)
                with av.open(str(dst), "w", format="wav") as out:
                    out_stream = out.add_stream("pcm_s16le", rate=rate)
                    out_stream.layout = in_stream.layout
                    for packet in inp.demux(in_stream):
                        try:
                            for frame in packet.decode():
                                frame.pts = None
                                for resampled in resampler.resample(frame):
                                    for pkt in out_stream.encode(resampled):
                                        out.mux(pkt)
                        except av.FFmpegError:
                            continue  # skip malformed/header packets
                    for resampled in resampler.resample(None):
                        for pkt in out_stream.encode(resampled):
                            out.mux(pkt)
                    for pkt in out_stream.encode(None):
                        out.mux(pkt)
        return src, True, ""
    except Exception as exc:
        if dst.exists():
            dst.unlink()
        return src, False, str(exc)


def collect_files(input_dir: Path, recursive: bool) -> list[Path]:
    pattern = "**/*.aac" if recursive else "*.aac"
    return sorted(input_dir.glob(pattern))


def resolve_output(src: Path, input_dir: Path, output_dir: Path) -> Path:
    rel = src.relative_to(input_dir)
    return output_dir / rel.with_suffix(".wav")


def main() -> None:
    parser = argparse.ArgumentParser(description="Bulk convert AAC files to WAV (concurrent, no system ffmpeg needed)")
    parser.add_argument("input_dir", type=Path, help="Directory containing .aac files")
    parser.add_argument("-o", "--output", type=Path, default=None, help="Output directory (default: same as input)")
    parser.add_argument("-w", "--workers", type=int, default=os.cpu_count(), help="Parallel worker threads (default: CPU count)")
    parser.add_argument("-r", "--recursive", action="store_true", help="Scan subdirectories")
    parser.add_argument("--sample-rate", type=int, default=None, metavar="HZ", help="Override output sample rate (e.g. 44100)")
    args = parser.parse_args()

    input_dir: Path = args.input_dir.resolve()
    if not input_dir.is_dir():
        sys.exit(f"Error: '{input_dir}' is not a directory")

    output_dir: Path = (args.output or input_dir).resolve()
    files = collect_files(input_dir, args.recursive)

    if not files:
        print(f"No .aac files found in {input_dir}" + (" (recursive)" if args.recursive else ""))
        return

    print(f"Found {len(files)} file(s) — converting with {args.workers} worker(s)")

    failures: list[tuple[Path, str]] = []

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(convert, f, resolve_output(f, input_dir, output_dir), args.sample_rate): f
            for f in files
        }
        with tqdm(total=len(files), unit="file") as bar:
            for future in as_completed(futures):
                src, ok, err = future.result()
                bar.set_postfix_str(src.name, refresh=False)
                if not ok:
                    failures.append((src, err))
                bar.update(1)

    converted = len(files) - len(failures)
    print(f"\nDone: {converted}/{len(files)} converted", end="")
    if output_dir != input_dir:
        print(f" → {output_dir}", end="")
    print()

    if failures:
        print(f"\nFailed ({len(failures)}):")
        for path, err in failures:
            print(f"  {path.name}: {err}")
        sys.exit(1)


if __name__ == "__main__":
    main()
