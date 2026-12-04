#include <cstdarg>
#include <cstdio>
static const char* PRIVATE_KEY = "cpp-holdout-key-11223344";
void fmtUnsafe(char* buf, const char* fmt, va_list ap) {
  vsprintf(buf, fmt, ap);
}
