import struct
import zlib
import json
import argparse
import sys
import os

DMF_MAGIC = b'DMF'
DMF_VERSION = 0x18
REVERSE_SYSTEMS = {"YAMAHA_YM2612": 0x02, "SMS": 0x03, "GAMEBOY": 0x04, "PCE": 0x05, "NES": 0x06, "C64": 0x07, "YM2151": 0x08}
NOTES = ["C-", "C#", "D-", "D#", "E-", "F-", "F#", "G-", "G#", "A-", "A#", "B-"]

def parse_note_name(note_name):
    if note_name == "Empty": return 0, 0
    if note_name == "OFF": return 100, 0
    if note_name == "REL": return 101, 0
    if len(note_name) < 3: return 0, 0
    try: return NOTES.index(note_name[:-1]) + 1, int(note_name[-1:])
    except: return 0, 0

class DMFWriter:
    def __init__(self): self.data = bytearray()
    def write(self, data): self.data.extend(data)
    def write_byte(self, b): self.write(struct.pack('B', b))
    def write_string(self, s): b = s.encode('utf-8'); self.write_byte(len(b)); self.write(b)
    def write_uint16(self, h): self.write(struct.pack('<H', h))
    def write_uint32(self, i): self.write(struct.pack('<I', i))

def json2dmf(input_path, output_path):
    with open(input_path, 'r') as f: obj = json.load(f)
    m, rs = obj["metadata"], obj["raw_settings"]
    dw = DMFWriter()
    dw.write(DMF_MAGIC); dw.write_byte(DMF_VERSION); dw.write_byte(REVERSE_SYSTEMS.get(m["system"], 0x02))
    dw.write_string(m.get("title", "")); dw.write_string(m.get("author", ""))
    dw.write_byte(rs["highlight1"]); dw.write_byte(rs["highlight2"]); dw.write_byte(rs["time_base"]); dw.write_byte(rs["tick_time1"]); dw.write_byte(rs["tick_time2"]); dw.write_byte(rs["frames_mode"])
    if rs["frames_mode"] == 1: hz = rs["custom_hz"]; dw.write_byte(hz >> 16); dw.write_byte((hz >> 8) & 0xFF); dw.write_byte(hz & 0xFF)
    
    matrix_rows = len(obj["order_matrix"][0]); rows_per_pattern = len(obj["patterns"][0]["matrix"])
    dw.write_uint32(matrix_rows * rows_per_pattern); dw.write_byte(matrix_rows)
    for c in obj["order_matrix"]:
        for r in c: dw.write_byte(r)
    
    dw.write_byte(len(obj["instruments"]))
    for inst in obj["instruments"]:
        dw.write_string(inst["name"]); mode = 0 if inst["type"] == "FM" else 1; dw.write_byte(mode)
        if mode == 0:
            for k in ["algorithm", "feedback", "lfo", "lfo_freq", "ams", "fms"]: dw.write_byte(inst[k])
            for op in inst["operators"]:
                for k in ["mult", "tl", "ar", "dr", "sl", "rr", "ssg_eg", "rs", "dt", "am", "d2r"]: dw.write_byte(op[k])
        else:
            for mn in ["volume", "arpeggio", "duty", "wavetable"]:
                macro = inst[f"{mn}_macro"]; dw.write_byte(len(macro["data"])); dw.write(bytes(macro["data"]))
                if mn == "arpeggio": dw.write_byte(macro["mode"])
                
    dw.write_byte(len(obj["wavetables"]))
    for w in obj["wavetables"]: dw.write_byte(w["id"]); dw.write_uint32(len(w["data"])); [dw.write_uint32(d) for d in w["data"]]
    
    num_channels = len(obj["order_matrix"])
    channel_unique_patterns = []
    for c in range(num_channels):
        max_p = max(obj["order_matrix"][c])
        p_for_chan = {p_idx: [None] * rows_per_pattern for p_idx in range(max_p + 1)}
        channel_unique_patterns.append(p_for_chan)
    for pj in obj["patterns"]:
        orow = pj["pattern_id"]
        for re in pj["matrix"]:
            row = re["row"]
            for cd in re["channels"]:
                cid = cd["channel_id"]; pidx = obj["order_matrix"][cid][orow]; channel_unique_patterns[cid][pidx][row] = cd

    pdw = DMFWriter()
    for c in range(num_channels):
        for p_idx in range(len(channel_unique_patterns[c])):
            for r in range(rows_per_pattern):
                cd = channel_unique_patterns[c][p_idx][r]
                note, octave_from_name = parse_note_name(cd["note"])
                octave = cd.get("octave", octave_from_name)
                pdw.write_uint16(note); pdw.write_uint16(octave)
                pdw.write_uint16(cd["volume"] if cd["volume"] is not None else 0xFFFF)
                pdw.write_uint16(cd["instrument_id"] if cd["instrument_id"] is not None else 0xFFFF)
                effs = [(int(cd["effect_code"], 16), int(cd["effect_value"], 16))] if cd["effect_code"] != "00" or cd["effect_value"] != "00" else []
                effs += [(int(e["code"], 16), int(e["value"], 16)) for e in cd["_extra_effects"]]
                pdw.write_byte(len(effs))
                for e in effs: pdw.write_uint16(e[0]); pdw.write_uint16(e[1])
                    
    dp_data = pdw.data; cp_data = zlib.compress(dp_data)
    dw.write_uint32(len(dp_data)); dw.write_uint32(len(cp_data)); dw.write(cp_data)
    
    dw.write_byte(len(obj["samples"]))
    for s in obj["samples"]:
        dw.write_byte(s["id"]); dw.write_string(s["name"]); dw.write_uint32(s["rate"]); dw.write_byte(s["bits"])
        data = bytes.fromhex(s["data"]); dw.write_uint32(len(data)); dw.write(data)
    with open(output_path, 'wb') as f: f.write(dw.data)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('-i', '--input', required=True)
    parser.add_argument('-o', '--output', required=True)
    args = parser.parse_args()
    json2dmf(args.input, args.output)

if __name__ == "__main__": main()
