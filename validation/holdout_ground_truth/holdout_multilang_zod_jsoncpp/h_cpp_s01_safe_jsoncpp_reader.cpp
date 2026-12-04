#include <cstdio>
#include <cstdlib>
void readJsonConfig(const char* src) {
  const char* tok = std::getenv("JSON_TOKEN");
  char buf[256];
  if (tok && src) { snprintf(buf, sizeof(buf), "%s", src); }
}
