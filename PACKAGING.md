# Packaging and attribution

- ComfyUI-LogicUtils by aria1th is published as `comfyui-logicutils` 1.8.0. [Pinned GitHub source](https://github.com/aria1th/ComfyUI-LogicUtils/tree/f77c699543b8f9977b24581af66ad026d340b663)
- The pinned `pyproject.toml` and official Registry metadata declare MIT. The adapter includes the MIT terms and upstream attribution.
- `StringToBase64Node` and `Base64ToStringNode` retain their existing fields, node IDs, outputs, category and display names. Use a single provider of these two node IDs in a ComfyUI process.

The original conversion used Python Base64 and gzip. The adapter sends counted byte buffers to an independently implemented C codec for Base64 and to system zlib for gzip. Python handles node registration, UTF-8 conversion and CPU allocation budgets. It uses `ctypes.CDLL` to open `_textcodec.so` adjacent to the entry module, on first use.

### Native ABI and build

Run `sh native/build.sh` with GCC and zlib development headers on Linux x86_64 before packaging. The compiled artifact in this ZIP was built with GCC 13.3.0 on Ubuntu 24.04, libc 2.39, zlib 1.3. The ELF has an x86-64 SYSV ABI, with direct dependencies `libz.so.1` and `libc.so.6`. Its highest referenced glibc symbol version is 2.14. The target image must provide these two system libraries. The artifact SHA-256 is `997b2a59e353864f6bbacb705e40e7e0d20da39147ee342fef5a3e0c6acecb3c`.

The ABI version function returns 1. Data pointers carry explicit lengths, including buffers containing NUL. Python owns the caller-provided buffers. The codec writes at most the provided capacity. Callers must hold buffers until return and cannot overlap input and output. A null output is supported only for gzip size validation. All zlib streams are call-local and released on return. Status codes are 0 success, 1 size limit, 2 invalid data, 3 internal error, and 4 native allocation failure.

### Memory behavior

The node preflights each CPU allocation phase with ComfyUI’s available-memory checks. The transport is capped at 24 MiB of Base64 input. UTF-8 and decompression results are capped at 16 MiB. Gzip expansion scans a 32 KiB scratch chunk at a time, verifies all streams under the combined byte cap, then checks available RAM before allocating the measured output. UTF-8 budgets account for temporary copies when the Unicode representation widens. Out-of-range requests get an error and can be retried with smaller inputs. The codecs allocate on CPU. The ZIP contains the built library. ComfyUI loads it through the bundled Python entry point.
