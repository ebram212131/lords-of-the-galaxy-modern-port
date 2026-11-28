#!/usr/bin/env python3
"""
VGZ Audio Decoder
==================

Decodes .vgz audio files from the original Lords of the Galaxy game
to standard .wav files.

Format discovered by reverse engineering lords.exe with rea + Ghidra:
  The .vgz format is simply a standard WAV file where each byte has
  been incremented by 0x7d (mod 256). To decode: subtract 0x7d from
  each byte.

The decoding function was found at address 0x440d40 in lords.exe:
  do {
    buffer[i] = buffer[i] - 0x7d;  // subtract 0x7d from each byte
    i++;
  } while (i < file_size);

Usage:
    python decode_vgz.py <input.vgz> [output.wav]
    python decode_vgz.py --batch <input_dir> <output_dir>
    python decode_vgz.py --batch . ../audio_wav
"""

import os
import sys
import argparse


def decode_vgz(data: bytes) -> bytes:
    """Decode a .vgz file (subtract 0x7d from each byte)."""
    return bytes((b - 0x7d) & 0xFF for b in data)


def decode_file(input_path: str, output_path: str) -> bool:
    """Decode a single .vgz file to .wav."""
    try:
        with open(input_path, 'rb') as f:
            data = f.read()
        decoded = decode_vgz(data)
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        with open(output_path, 'wb') as f:
            f.write(decoded)
        return True
    except Exception as e:
        print(f"Error decoding {input_path}: {e}")
        return False


def batch_decode(input_dir: str, output_dir: str):
    """Decode all .vgz files in a directory tree."""
    count = 0
    fail = 0
    for root, dirs, files in os.walk(input_dir):
        for fname in files:
            if fname.lower().endswith('.vgz'):
                in_path = os.path.join(root, fname)
                rel = os.path.relpath(in_path, input_dir)
                out_path = os.path.join(output_dir, rel[:-4] + '.wav')
                if decode_file(in_path, out_path):
                    count += 1
                else:
                    fail += 1
    print(f"Decoded {count} files, failed: {fail}")
    return count, fail


def main():
    parser = argparse.ArgumentParser(description="Decode .vgz audio files to .wav")
    parser.add_argument('input', help='Input file or directory')
    parser.add_argument('output', nargs='?', help='Output file or directory')
    parser.add_argument('--batch', action='store_true',
                        help='Batch decode all .vgz files in a directory')
    args = parser.parse_args()

    if args.batch:
        output = args.output or './audio_wav'
        batch_decode(args.input, output)
    else:
        if not args.output:
            args.output = args.input.replace('.vgz', '.wav')
        decode_file(args.input, args.output)
        print(f"Decoded {args.input} -> {args.output}")


if __name__ == "__main__":
    main()
