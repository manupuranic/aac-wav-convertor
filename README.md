# aac-wav

Bulk concurrent AAC → WAV converter. No system ffmpeg required — PyAV bundles its own FFmpeg libraries.

## Install

```
pip install -r requirements.txt
```

## Usage

```
python convert.py <input_dir> [options]
```

| Option | Default | Description |
|--------|---------|-------------|
| `-o, --output <dir>` | same as input | Output directory |
| `-w, --workers <n>` | CPU count | Parallel threads |
| `-r, --recursive` | off | Scan subdirectories |
| `--sample-rate <hz>` | source rate | Override output sample rate |

### Examples

```bash
# Convert all .aac in a folder (WAV written alongside source)
python convert.py C:\Music\aac

# Separate output dir, 8 threads, include subfolders
python convert.py C:\Music\aac -o C:\Music\wav -w 8 -r

# Force 44100 Hz output
python convert.py C:\Music\aac --sample-rate 44100
```

## Output format

PCM signed 16-bit little-endian (pcm_s16le), same channel layout and sample rate as source unless overridden.

## Notes

- Files that fail individually are reported at the end; the batch continues
- Partial output files are deleted on error
- Works with ADTS AAC and M4A files regardless of extension
