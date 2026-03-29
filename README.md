# DefleMask-to-JSON Semantic Bridge (DMF v24)

This toolset provides a bi-directional data bridge between DefleMask (`.dmf`) binary files (specifically version 24) and structured, semantic JSON payloads. It is designed for use with Large Language Models (LLMs) to allow them to "read" and "write" tracker modules.

## Features
- **Unpack (.dmf to .json):** Converts binary DMF v24 files into human-readable JSON.
- **Pack (.json to .dmf):** Compiles JSON back into valid, playable DMF v24 binary files.
- **Lossless Round-Tripping:** Ensures that data is preserved exactly through the conversion cycle.
- **Semantic Notes:** Maps raw note bytes to strings (e.g., `C-4`, `D#4`, `OFF`, `Empty`).
- **Zlib Compression:** Handles the internal zlib compression used by DMF v24 for pattern data.
- **YM2612 Support:** Includes full parameter mapping for the YM2612 (Sega Genesis) sound chip.

## Usage

### Unpacking
```bash
python3 dmf2json.py -i input.dmf -o output.json
```

### Packing
```bash
python3 json2dmf.py -i input.json -o output.dmf
```

## JSON Structure
The output JSON follows a hierarchical structure:
- `metadata`: Format version, system, title, author, BPM, and timing settings.
- `instruments`: Full parameters for FM (YM2612) and Standard instruments.
- `wavetables`: Raw wavetable data.
- `patterns`: A list of order rows, each containing a matrix of channels and rows with semantic notes, volume, instruments, and effects.
- `order_matrix`: The sequence of patterns per channel.
- `samples`: PCM sample data (hex encoded).

## Requirements
- Python 3.6+
- `zlib` (built-in)
- `struct` (built-in)
- `json` (built-in)
