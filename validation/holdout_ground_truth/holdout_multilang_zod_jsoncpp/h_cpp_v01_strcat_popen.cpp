#include <cstdio>
#include <cstring>
void appendAndRun(char* dst, const char* untrusted, const char* cmd) {
  strcat(dst, untrusted);
  FILE* f = popen(cmd, "r");
  if (f) pclose(f);
}
