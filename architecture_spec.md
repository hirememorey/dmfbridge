# ARCHITECTURE SPEC: The "YesAnd" DMF-to-JSON Semantic Bridge

## 1. Executive Summary & The "Job to be Done"
We are building a bi-directional data bridge between the Furnace music tracker and the Gemini CLI (via Python). Large Language Models cannot read binary files (`.fur`, `.vgm`, `.dmf`). They require structured, semantic text. 

Your objective is to build the "Interpreter Layer": a Python CLI toolset that unpacks a DefleMask (`.dmf`) binary file into a clean, human-readable JSON payload, and packs that JSON payload back into a valid, playable `.dmf` binary file. 

**This is a data-engineering task, not a music-theory task. Do not over-engineer this.**

## 2. Rules of Engagement (Constraints)
*   **No UI / No Frontend:** This is a strictly headless CLI tool. 
*   **Target Format:** Target DefleMask module format version 24 (DMF v24). Furnace natively imports and exports this format. Do not attempt to parse `.fur` files directly; the spec changes too rapidly.
*   **Lossless Round-Tripping is the P0 Metric:** If you unpack `test_song.dmf` to `test_song.json`, and immediately repack it to `output.dmf`, the resulting file must open and play perfectly in Furnace without a single byte of corruption. *This is your only acceptance criteria for Phase 1.*
*   **Zero "Human Middleware":** The scripts must accept input/output file paths via standard CLI arguments (e.g., `python dmf2json.py -i input.dmf -o output.json`).

## 3. System Architecture & Deliverables

You will deliver a single Python repository containing three primary artifacts:

### Artifact A: `dmf2json.py` (The Unpacker)
A Python script that reads a binary `.dmf` file and serializes it into a JSON structure. 
*   You will need to reference the public DMF format specifications (readily available on GitHub) to parse the byte-order correctly (strings are typically length-prefixed, integers are standard little-endian).
*   *Deflation:* Be aware that DMF files compress pattern matrix data using zlib/deflate. Your script must decompress this block before converting it to JSON.

### Artifact B: `json2dmf.py` (The Packer)
A Python script that reads the JSON schema and compiles it back into a valid `.dmf` binary.
*   This must correctly re-compress the pattern matrix data via zlib before writing the binary file.
*   It must recalculate and write any necessary file headers or checksums required by the DMF format.

### Artifact C: The JSON Schema Definition
The JSON output must be strictly structured so an LLM can understand the grid. Use the following hierarchy. **Do not deviate without approval.**

```json
{
  "metadata": {
    "format_version": 24,
    "system": "YAMAHA_YM2612",
    "title": "Song Name",
    "author": "Artist Name",
    "bpm": 150,
    "ticks_per_row": 6
  },
  "instruments":[
    {
      "id": 0,
      "name": "Bass",
      "type": "FM"
      // Detailed instrument envelope/register data goes here
    }
  ],
  "patterns":[
    {
      "pattern_id": 0,
      "matrix":[
        // The matrix must be an array of Rows. 
        // Each Row is an array of Channels.
        {
          "row": 0,
          "channels":[
            {
              "channel_id": 0,
              "note": "C-4",       // Use string representation for LLM clarity (C-4, D#4, OFF, Empty)
              "octave": 4,
              "volume": 15,
              "instrument_id": 0,
              "effect_code": "00", // Hex string
              "effect_value": "00" // Hex string
            }
            // ... remaining channels for this row
          ]
        }
        // ... remaining rows (usually 64 or 128 per pattern)
      ]
    }
  ],
  "order_matrix":[
    // The sequence in which patterns are played
    [0, 1, 1, 2] // Channel 0 plays pattern 0, then 1, etc.
  ]
}
```

## 4. The Testing Protocol (The "Truth Sandwich")
Before submitting a Pull Request, you must execute the following test and include the terminal output in your PR notes:

1. Create a simple 4-channel, 1-pattern song in Furnace. Export as `baseline.dmf`.
2. Run `python dmf2json.py -i baseline.dmf -o baseline.json`
3. Open `baseline.json` and manually change the note on Row 0, Channel 0 from "C-4" to "D-4".
4. Run `python json2dmf.py -i baseline.json -o test_output.dmf`
5. Open `test_output.dmf` in Furnace. 

If the song plays and the first note is a D-4, you have succeeded. If it crashes, do not submit the code. 

## 5. Next Steps / Handoff
Once Artifacts A and B are stable, I will take ownership of wrapping them into an MCP (Model Context Protocol) Server so the Gemini CLI can interact with them dynamically. Your sole focus is the integrity of the binary-to-JSON bridge.