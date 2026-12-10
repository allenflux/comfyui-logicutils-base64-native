#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <zlib.h>

#define API __attribute__((visibility("default")))
#define TEXT_LIMIT ((size_t)16 << 20)
#define TRANSPORT_LIMIT ((size_t)24 << 20)
#define GZIP_LIMIT ((size_t)18 << 20)

enum result {
    SUCCESS = 0,
    LIMIT = 1,
    INVALID_DATA = 2,
    INTERNAL_ERROR = 3,
    NO_MEMORY = 4
};

static const uint8_t alphabet[] =
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

API uint32_t textcodec_abi(void)
{
    return 1;
}

API int textcodec_b64_encode(const uint8_t *data, size_t length,
                            uint8_t *output, size_t capacity, size_t *size)
{
    if (length > GZIP_LIMIT || capacity > TRANSPORT_LIMIT)
        return LIMIT;
    size_t required = ((length + 2) / 3) * 4;
    if (required > capacity)
        return LIMIT;
    size_t read_pos = 0;
    size_t write_pos = 0;
    while (read_pos < length) {
        size_t remaining = length - read_pos;
        uint32_t word = (uint32_t)data[read_pos++] << 16;
        if (remaining > 1)
            word |= (uint32_t)data[read_pos++] << 8;
        if (remaining > 2)
            word |= data[read_pos++];
        output[write_pos++] = alphabet[word >> 18];
        output[write_pos++] = alphabet[(word >> 12) & 63];
        output[write_pos++] = remaining > 1 ? alphabet[(word >> 6) & 63] : '=';
        output[write_pos++] = remaining > 2 ? alphabet[word & 63] : '=';
    }
    *size = write_pos;
    return SUCCESS;
}

static int digit(uint8_t value)
{
    if (value >= 'A' && value <= 'Z')
        return value - 'A';
    if (value >= 'a' && value <= 'z')
        return value - 'a' + 26;
    if (value >= '0' && value <= '9')
        return value - '0' + 52;
    if (value == '+')
        return 62;
    if (value == '/')
        return 63;
    return -1;
}

API int textcodec_b64_decode(const uint8_t *data, size_t length,
                            uint8_t *output, size_t capacity, size_t *size)
{
    if (length > TRANSPORT_LIMIT || capacity > GZIP_LIMIT)
        return LIMIT;
    unsigned pending = 0;
    unsigned accumulator = 0;
    unsigned padding = 0;
    size_t written = 0;
    for (size_t offset = 0; offset < length; ++offset) {
        uint8_t character = data[offset];
        if (character == '=' && pending > 0 && pending < 6) {
            if (++padding == pending / 2) {
                pending = 0;
                break;
            }
            continue;
        }
        int sextet = digit(character);
        if (sextet < 0)
            continue;
        padding = 0;
        accumulator = (accumulator << 6) | (unsigned)sextet;
        pending += 6;
        if (pending >= 8) {
            pending -= 8;
            if (written == capacity)
                return LIMIT;
            output[written++] = (uint8_t)(accumulator >> pending);
        }
    }
    if (pending != 0)
        return INVALID_DATA;
    *size = written;
    return SUCCESS;
}

API int textcodec_gzip_encode(const uint8_t *data, size_t length, uint32_t mtime,
                             uint8_t *output, size_t capacity, size_t *size)
{
    if (length > TEXT_LIMIT || capacity > GZIP_LIMIT)
        return LIMIT;
    z_stream stream = {0};
    int result = deflateInit2(&stream, Z_BEST_COMPRESSION, Z_DEFLATED,
                              16 + MAX_WBITS, 8, Z_DEFAULT_STRATEGY);
    if (result != Z_OK)
        return result == Z_MEM_ERROR ? NO_MEMORY : INTERNAL_ERROR;
    gz_header header = {.time = mtime, .os = 255};
    if (deflateSetHeader(&stream, &header) != Z_OK) {
        deflateEnd(&stream);
        return INTERNAL_ERROR;
    }

    stream.next_in = (Bytef *)data;
    stream.avail_in = (uInt)length;
    stream.next_out = output;
    stream.avail_out = (uInt)capacity;
    result = deflate(&stream, Z_FINISH);
    *size = stream.total_out;
    deflateEnd(&stream);
    if (result == Z_STREAM_END)
        return SUCCESS;
    return result == Z_MEM_ERROR ? NO_MEMORY : LIMIT;
}

/* When output is NULL the same bounded loop measures and validates only.
   The total cap spans all gzip members, not just the current member. */
API int textcodec_gzip_decode(const uint8_t *data, size_t length,
                             uint8_t *output, size_t capacity, size_t *size)
{
    if (length > GZIP_LIMIT || capacity > TEXT_LIMIT)
        return LIMIT;
    z_stream stream = {0};
    int current = inflateInit2(&stream, 16 + MAX_WBITS);
    if (current != Z_OK)
        return current == Z_MEM_ERROR ? NO_MEMORY : INTERNAL_ERROR;
    stream.next_in = (Bytef *)data;
    stream.avail_in = (uInt)length;
    size_t written = 0;
    int status = INVALID_DATA;
    uint8_t scratch[32768];
    for (;;) {
        stream.next_out = scratch;
        stream.avail_out = sizeof(scratch);
        current = inflate(&stream, Z_NO_FLUSH);
        size_t produced = sizeof(scratch) - stream.avail_out;
        if (produced > capacity - written) {
            status = LIMIT;
            break;
        }
        if (output && produced)
            memcpy(output + written, scratch, produced);
        written += produced;
        if (current == Z_STREAM_END) {
            while (stream.avail_in && stream.next_in[0] == 0) {
                --stream.avail_in;
                ++stream.next_in;
            }
            if (stream.avail_in == 0) {
                *size = written;
                status = SUCCESS;
                break;
            }
            Bytef *next = stream.next_in;
            uInt left = stream.avail_in;
            if (inflateReset(&stream) != Z_OK) {
                status = INTERNAL_ERROR;
                break;
            }
            stream.next_in = next;
            stream.avail_in = left;
        } else if (current != Z_OK) {
            if (current == Z_MEM_ERROR)
                status = NO_MEMORY;
            break;
        }
    }
    inflateEnd(&stream);
    return status;
}
