#define _GNU_SOURCE
#include <stdio.h>
#include <string.h>
#include <sys/resource.h>
#include <openssl/crypto.h>
#include <openssl/evp.h>

enum { SALT_SIZE = 32, HASH_SIZE = 32, ROUNDS = 600000, INPUT_LIMIT = 512 };

static int verify(const char *path)
{
    unsigned char record[SALT_SIZE + HASH_SIZE + 1];
    unsigned char input[INPUT_LIMIT + 1], hash[HASH_SIZE];
    int result = 2;
    FILE *file = fopen(path, "rb");
    if (!file)
        return result;
    size_t length = fread(record, 1, sizeof record, file);
    int valid = !ferror(file) && length == SALT_SIZE + HASH_SIZE;
    fclose(file);
    if (!valid)
        return result;

    length = fread(input, 1, sizeof input, stdin);
    if (!ferror(stdin) && length > 0 && length < INPUT_LIMIT &&
        PKCS5_PBKDF2_HMAC((char *)input, (int)length, record, SALT_SIZE,
                         ROUNDS, EVP_sha256(), HASH_SIZE, hash) == 1)
        result = CRYPTO_memcmp(hash, record + SALT_SIZE, HASH_SIZE) != 0;

    OPENSSL_cleanse(input, sizeof input);
    OPENSSL_cleanse(hash, sizeof hash);
    return result;
}

int main(int argc, char **argv)
{
    const struct rlimit no_core = {0, 0};
    if (setrlimit(RLIMIT_CORE, &no_core))
        return 2;
    if (argc == 3 && strcmp(argv[1], "verify") == 0)
        return verify(argv[2]);
    return 2;
}
