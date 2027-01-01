#include <stddef.h>
#include <openssl/sha.h>
int pebble_sha_native(const unsigned char *data, size_t length, unsigned char *out, size_t out_length){
    if (out_length != SHA256_DIGEST_LENGTH) return 0;
    return SHA256(data,length,out) != NULL;
}
