"""Native offline subset of the text codecs from ComfyUI-LogicUtils."""

import binascii
import ctypes
from functools import cache
import gzip
from pathlib import Path
import platform
import time

from ._offline_memory import check_allocation

_TEXT_LIMIT = 16 * 1024**2
_TRANSPORT_LIMIT = 24 * 1024**2
_GZIP_LIMIT = 18 * 1024**2
_ZLIB_WORKSPACE = 512 * 1024
# UTF-8 decoding can widen the underlying Unicode representation before the
# previous buffer is released. Account for two four-byte representations.
_UTF8_DECODE_WORKSPACE_PER_BYTE = 8


@cache
def _codec():
    system = platform.system(), platform.machine()
    if system != ("Linux", "x86_64"):
        raise RuntimeError(f"LogicUtils Base64 requires Linux x86_64, found {' '.join(system)}.")
    path = Path(__file__).with_name("_textcodec.so")
    try:
        lib = ctypes.CDLL(str(path))
        lib.textcodec_abi.argtypes = []
        lib.textcodec_abi.restype = ctypes.c_uint32
        if lib.textcodec_abi() != 1:
            raise RuntimeError("LogicUtils Base64 native library ABI mismatch. Reinstall the node pack.")
        args = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        for function in (lib.textcodec_b64_encode, lib.textcodec_b64_decode, lib.textcodec_gzip_decode):
            function.argtypes = args
            function.restype = ctypes.c_int
        lib.textcodec_gzip_encode.argtypes = args[:2] + [ctypes.c_uint32] + args[2:]
        lib.textcodec_gzip_encode.restype = ctypes.c_int
    except (OSError, AttributeError) as exc:
        raise RuntimeError(f"LogicUtils Base64 could not load {path.name}. Check the Linux x86_64 package and libz.so.1.") from exc
    return lib


def _check_result(status, operation, invalid_error=ValueError):
    if status == 0:
        return
    if status == 1:
        raise ValueError(f"{operation} exceeds its byte limit. Split the input into smaller pieces.")
    if status == 2:
        raise invalid_error(f"{operation} received invalid data.")
    if status == 4:
        raise MemoryError(f"{operation} could not allocate the zlib workspace. Try a smaller input.")
    raise RuntimeError(f"{operation} could not complete in the native library.")


def _utf8(text):
    characters = len(text)
    if characters > _TEXT_LIMIT:
        raise ValueError("LogicUtils Base64 accepts up to 16 MiB of UTF-8 text.")
    upper = characters if text.isascii() else characters * 4
    if upper > _TEXT_LIMIT:
        upper = 0
        for char in text:
            point = ord(char)
            upper += 1 + (point >= 0x80) + (point >= 0x800) + (point >= 0x10000)
            if upper > _TEXT_LIMIT:
                raise ValueError("LogicUtils Base64 accepts up to 16 MiB of UTF-8 text.")
    check_allocation(2 * upper + 256, "cpu", "LogicUtils Base64 encode UTF-8")
    return text.encode("utf-8")


def _encode(text, compress):
    data = _utf8(text)
    size = ctypes.c_size_t()
    codec = _codec()
    if compress:
        # This bounds zlib's default deflate strategy and gzip framing for the
        # maximum supported text size, including incompressible input.
        capacity = len(data) + len(data) // 16 + 1024
        check_allocation(capacity + _ZLIB_WORKSPACE, "cpu", "LogicUtils Base64 gzip compression")
        compressed = ctypes.create_string_buffer(capacity)
        mtime = int(time.time()) & 0xffffffff
        status = codec.textcodec_gzip_encode(data, len(data), mtime, compressed, capacity, ctypes.byref(size))
        _check_result(status, "LogicUtils Base64 gzip compression")
        data, length = compressed, size.value
    else:
        length = len(data)
    capacity = ((length + 2) // 3) * 4
    operation = "LogicUtils Base64 encode output"
    check_allocation(2 * capacity + 256, "cpu", operation)
    output = ctypes.create_string_buffer(capacity)
    status = codec.textcodec_b64_encode(data, length, output, capacity, ctypes.byref(size))
    _check_result(status, operation)
    return str(memoryview(output).cast("B")[:size.value], "ascii")


def _decode(text):
    length = len(text)
    if length > _TRANSPORT_LIMIT:
        raise ValueError("LogicUtils Base64 accepts up to 24 MiB of encoded text.")
    capacity = min(((length + 3) // 4) * 3, _GZIP_LIMIT)
    operation = "LogicUtils Base64 decode transport"
    check_allocation(length + capacity + 256, "cpu", operation)
    try:
        encoded = text.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError("string argument should contain only ASCII characters") from exc
    intermediate = ctypes.create_string_buffer(capacity)
    size = ctypes.c_size_t()
    codec = _codec()
    status = codec.textcodec_b64_decode(encoded, length, intermediate, capacity, ctypes.byref(size))
    _check_result(status, operation, binascii.Error)
    decoded_size = size.value
    del encoded

    if decoded_size >= 2 and intermediate[:2] == b"\x1f\x8b":
        operation = "LogicUtils Base64 gzip validation"
        check_allocation(_ZLIB_WORKSPACE, "cpu", operation)
        status = codec.textcodec_gzip_decode(intermediate, decoded_size, None, _TEXT_LIMIT, ctypes.byref(size))
        _check_result(status, operation, gzip.BadGzipFile)

        operation = "LogicUtils Base64 gzip output"
        expanded_size = size.value
        required = (1 + _UTF8_DECODE_WORKSPACE_PER_BYTE) * expanded_size + _ZLIB_WORKSPACE
        check_allocation(required, "cpu", operation)
        output = ctypes.create_string_buffer(expanded_size)
        status = codec.textcodec_gzip_decode(intermediate, decoded_size, output, expanded_size, ctypes.byref(size))
        _check_result(status, operation, gzip.BadGzipFile)
    else:
        if decoded_size > _TEXT_LIMIT:
            raise ValueError("LogicUtils Base64 accepts up to 16 MiB of decoded text.")
        output = intermediate
        required = _UTF8_DECODE_WORKSPACE_PER_BYTE * decoded_size + 256
        check_allocation(required, "cpu", "LogicUtils Base64 decode UTF-8")
    return str(memoryview(output).cast("B")[:size.value], "utf-8")


class StringToBase64Node:
    FUNCTION = "string_to_base64"
    RETURN_TYPES = ("STRING",)
    CATEGORY = "image"

    @staticmethod
    def string_to_base64(string, gzip_compress=False):
        return (_encode(string, gzip_compress),)

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"string": ("STRING",)},
            "optional": {"gzip_compress": ("BOOLEAN", {"default": False})},
        }


class Base64ToStringNode:
    FUNCTION = "base64_to_string"
    RETURN_TYPES = ("STRING",)
    CATEGORY = "image"

    @staticmethod
    def base64_to_string(base64_string):
        return (_decode(base64_string),)

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"base64_string": ("STRING",)}}


NODE_CLASS_MAPPINGS = {
    "StringToBase64Node": StringToBase64Node,
    "Base64ToStringNode": Base64ToStringNode,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "StringToBase64Node": "String to Base64 Encode",
    "Base64ToStringNode": "Base64 to String Decode",
}
