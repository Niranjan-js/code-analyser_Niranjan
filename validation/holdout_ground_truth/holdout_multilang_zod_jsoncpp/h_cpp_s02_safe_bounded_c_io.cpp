#include <cstdio>
#include <cstring>
void copySafe(char* dst, size_t n, const char* src) {
  strncpy(dst, src, n - 1);
  dst[n - 1] = '\0';
  char line[64];
  fgets(line, sizeof(line), stdin);
}
