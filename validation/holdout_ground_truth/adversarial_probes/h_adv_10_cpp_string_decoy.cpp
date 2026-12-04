#include <iostream>
void warnUnsafe() {
  std::cout << "Audit rule: never call gets(buf) or strcpy(dst, src);" << std::endl;
}
