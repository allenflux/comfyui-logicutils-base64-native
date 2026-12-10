# ComfyUI LogicUtils Base64 (Native)

- **String to Base64 Encode** converts text to Base64. Enable gzip for compression before encoding.
- **Base64 to String Decode** converts Base64 to UTF-8 text and recognizes gzip automatically.

This package includes the two text Base64 nodes from ComfyUI-LogicUtils. Install it in a
Linux x86_64 ComfyUI image with the bundled native library and system zlib.
The original pack defines the same two node IDs, so install one provider in each instance.

Use at most 16 MiB of UTF-8 payload or decompressed data and 24 MiB of Base64 input.
Split larger payloads into smaller records. Gzip output includes a timestamp, as in upstream.
