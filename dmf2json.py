import struct
import zlib
import json
import argparse
import sys
import os

# Constants for DMF v24
DMF_MAGIC = b'DMF'
DMF_VERSION = 0x18

SYSTEMS = {
    0x02: "YAMAHA_YM2612",
    0x03: "SMS",
    0x04: "GAMEBOY",
    0x05: "PCE",
    0x06: "NES",
    0x07: "C64",
    0x08: "YM2151"
}

NOTES = ["C-", "C#", "D-", "D#", "E-", "F-", "F#", "G-", "G#", "A-", "A#", "B-"]

def get_note_name(note_val, octave_val):
    if note_val == 0: return "Empty"
    if note_val == 100: return "OFF"
    if note_val == 101: return "REL"
    note_idx = (note_val - 1) % 12
    return f"{NOTES[note_idx]}{octave_val}"

class DMFParser:
    def __init__(self, data):
        self.data = data
        self.offset = 0
    def read(self, n):
        res = self.data[self.offset:self.offset+n]
        self.offset += n
        return res
    def read_byte(self):
        b = self.read(1)
        return struct.unpack('B', b)[0] if b else 0
    def read_string(self):
        length = self.read_byte()
        return self.read(length).decode('utf-8', errors='ignore')
    def read_uint16(self):
        return struct.unpack('<H', self.read(2))[0]
    def read_uint32(self):
        return struct.unpack('<I', self.read(4))[0]

def dmf2json(input_path, output_path):
    with open(input_path, 'rb') as f: raw_data = f.read()
    p = DMFParser(raw_data)
    magic = p.read(3)
    if magic != DMF_MAGIC:
        p.offset = 0
        if b'DefleMask' not in p.read(16): raise ValueError("Invalid DMF magic")
    version = p.read_byte()
    system_id = p.read_byte()
    system_name = SYSTEMS.get(system_id, "UNKNOWN")
    song_name = p.read_string()
    author = p.read_string()
    h1, h2 = p.read_byte(), p.read_byte()
    time_base, t1, t2, f_mode = p.read_byte(), p.read_byte(), p.read_byte(), p.read_byte()
    custom_hz = 0
    if f_mode == 1: custom_hz = p.read_byte() << 16 | p.read_byte() << 8 | p.read_byte()
    
    total_rows = p.read_uint32()
    matrix_rows = p.read_byte()
    num_channels = {0x02: 10, 0x03: 4, 0x04: 4, 0x05: 6, 0x06: 5, 0x07: 3, 0x08: 8}.get(system_id, 8)
    
    order_matrix = [[p.read_byte() for _ in range(matrix_rows)] for _ in range(num_channels)]
    
    num_instruments = p.read_byte()
    instruments = []
    for i in range(num_instruments):
        name, mode = p.read_string(), p.read_byte()
        inst = {"id": i, "name": name, "type": "FM" if mode == 0 else "Standard"}
        if mode == 0:
            inst.update({"algorithm": p.read_byte(), "feedback": p.read_byte(), "lfo": p.read_byte(), "lfo_freq": p.read_byte(), "ams": p.read_byte(), "fms": p.read_byte()})
            inst["operators"] = [{k: p.read_byte() for k in ["mult", "tl", "ar", "dr", "sl", "rr", "ssg_eg", "rs", "dt", "am", "d2r"]} for _ in range(4)]
        else:
            for m in ["volume", "arpeggio", "duty", "wavetable"]:
                length = p.read_byte()
                macro = {"data": [p.read_byte() for _ in range(length)]}
                if m == "arpeggio": macro["mode"] = p.read_byte()
                inst[f"{m}_macro"] = macro
        instruments.append(inst)
    
    num_wavetables = p.read_byte()
    wavetables = [{"id": p.read_byte(), "data": [p.read_uint32() for _ in range(p.read_uint32())]} for _ in range(num_wavetables)]

    u_size, c_size = p.read_uint32(), p.read_uint32()
    pp = DMFParser(zlib.decompress(p.read(c_size)))
    rows_per_pattern = total_rows // matrix_rows if matrix_rows > 0 else 64
    
    channel_patterns = []
    for c in range(num_channels):
        max_p = max(order_matrix[c]) if order_matrix[c] else -1
        unique_patterns = {}
        for p_idx in range(max_p + 1):
            rows = []
            for r in range(rows_per_pattern):
                note, octave, vol, inst_id, n_eff = pp.read_uint16(), pp.read_uint16(), pp.read_uint16(), pp.read_uint16(), pp.read_byte()
                rows.append((note, octave, vol, inst_id, [(pp.read_uint16(), pp.read_uint16()) for _ in range(n_eff)]))
            unique_patterns[p_idx] = rows
        channel_patterns.append(unique_patterns)

    patterns_json = []
    for r_idx in range(matrix_rows):
        matrix_json = []
        for r in range(rows_per_pattern):
            row_entry = {"row": r, "channels": []}
            for c in range(num_channels):
                p_idx = order_matrix[c][r_idx]
                note, octave, vol, inst_id, effects = channel_patterns[c][p_idx][r]
                row_entry["channels"].append({
                    "channel_id": c, "note": get_note_name(note, octave), "octave": octave,
                    "volume": vol if vol != 0xFFFF else None, "instrument_id": inst_id if inst_id != 0xFFFF else None,
                    "effect_code": f"{effects[0][0]:02X}" if effects else "00",
                    "effect_value": f"{effects[0][1]:02X}" if effects else "00",
                    "_extra_effects": [{"code": f"{e[0]:02X}", "value": f"{e[1]:02X}"} for e in effects[1:]] if len(effects) > 1 else []
                })
            matrix_json.append(row_entry)
        patterns_json.append({"pattern_id": r_idx, "matrix": matrix_json})

    num_samples = p.read_byte()
    samples = [{"id": p.read_byte(), "name": p.read_string(), "rate": p.read_uint32(), "bits": p.read_byte(), "data": p.read(p.read_uint32()).hex()} for _ in range(num_samples)]

    output = {
        "metadata": {"format_version": version, "system": system_name, "title": song_name, "author": author, "bpm": 150, "ticks_per_row": t1},
        "raw_settings": {"highlight1": h1, "highlight2": h2, "time_base": time_base, "tick_time1": t1, "tick_time2": t2, "frames_mode": f_mode, "custom_hz": custom_hz},
        "instruments": instruments, "wavetables": wavetables, "patterns": patterns_json, "order_matrix": order_matrix, "samples": samples
    }
    with open(output_path, 'w') as f_out: json.dump(output, f_out, indent=2)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('-i', '--input', required=True)
    parser.add_argument('-o', '--output', required=True)
    args = parser.parse_args()
    dmf2json(args.input, args.output)

if __name__ == "__main__": main()
