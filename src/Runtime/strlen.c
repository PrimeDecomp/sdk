#include <string.h>

__declspec(weak) size_t strlen(const char* str) {
  const unsigned char* p = (const unsigned char*)str - 1;
  size_t len = -1;
  do {
    ++len;
  } while (*++p);
  return len;
}
