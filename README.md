# ComfyUI LogicUtils Base64 (Native)

- **String to Base64 Encode** converts text to Base64. Enable gzip for compression before encoding.
- **Base64 to String Decode** converts Base64 to UTF-8 text and recognizes gzip automatically.

This package includes the two text Base64 nodes from ComfyUI-LogicUtils. Install it in a
Linux x86_64 ComfyUI image with the bundled native library and system zlib.
The original pack defines the same two node IDs, so install one provider in each instance.

Use at most 16 MiB of UTF-8 payload or decompressed data and 24 MiB of Base64 input.
Split larger payloads into smaller records. Gzip output includes a timestamp, as in upstream.

The workflow IDs are `StringToBase64Node` and `Base64ToStringNode`. Both nodes come from [ComfyUI LogicUtils](https://github.com/aria1th/ComfyUI-LogicUtils) 1.8.0.

## Linux installation

The prebuilt package targets **Linux x86-64**. It was verified on Ubuntu 24.04 using `nvidia/cuda:13.0.2-base-ubuntu24.04`, Python 3.12, and CPU PyTorch 2.14.1. The native kernels run on the CPU. The runtime needs the system library `libz.so.1`.

Use a ComfyUI build that provides `comfy.memory_management.check_cpu_allocation`. The library is bundled in the ZIP and loads when a workflow runs the node. Installation works offline with the host dependencies already installed.

1. Download `comfyui-logicutils-base64-native-1.0.0.zip` and its `.sha256` file from the [versioned ZIP directory](https://github.com/allenflux/comfyui-logicutils-base64-native/tree/linux-amd64-v1.0.0/dist). From the download directory, run `sha256sum -c comfyui-logicutils-base64-native-1.0.0.zip.sha256`.
2. From the ComfyUI root, extract the ZIP so that `__init__.py` is directly inside the node folder.

   ```sh
   mkdir -p custom_nodes/comfyui-logicutils-base64-native
   unzip /path/to/comfyui-logicutils-base64-native-1.0.0.zip -d custom_nodes/comfyui-logicutils-base64-native
   ```

3. Restart ComfyUI. Use a single provider for the listed workflow IDs if the upstream pack is also installed.

## Build the shared library

From the repository root on Linux x86-64, run `sh native/build.sh` with GCC and zlib development headers. On Ubuntu, the headers are provided by `zlib1g-dev`. The output is `_textcodec.so`.

See [PACKAGING.md](PACKAGING.md) for the upstream revision, toolchain and ABI details. The code is distributed under the [MIT license](LICENSE).
