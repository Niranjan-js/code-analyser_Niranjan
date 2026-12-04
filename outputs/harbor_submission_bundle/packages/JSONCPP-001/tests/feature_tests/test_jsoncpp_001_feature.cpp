#include <json/json.h>
#include <json/pointer.h>
#include <cstdio>

#define TF_CHECK(cond) do { if (!(cond)) { std::fprintf(stderr, "FAILED: %s (line %d)\n", #cond, __LINE__); return 1; } } while (0)

int main() {
  Json::Value root;
  root["a"]["b/c"] = 42;
  root["t~key"]["items"][0] = "alpha";
  root["t~key"]["items"][1] = "beta";

  const Json::Value* out = nullptr;
  TF_CHECK(Json::resolvePointer(root, "", out) && out == &root);
  TF_CHECK(Json::resolvePointer(root, "/a/b~1c", out) && out->asInt() == 42);
  TF_CHECK(Json::resolvePointer(root, "/t~0key/items/1", out) && out->asString() == "beta");
  TF_CHECK(!Json::resolvePointer(root, "no-leading-slash", out));
  TF_CHECK(!Json::resolvePointer(root, "/t~0key/items/99", out));
  TF_CHECK(!Json::resolvePointer(root, "/a~", out));
  TF_CHECK(!Json::resolvePointer(root, "/missing/sub", out));

  TF_CHECK(Json::setPointer(root, "/a/nested", "ok"));
  TF_CHECK(Json::setPointer(root, "/t~0key/items/-", "gamma"));
  TF_CHECK(Json::resolvePointer(root, "/t~0key/items/2", out) && out->asString() == "gamma");
  TF_CHECK(!Json::setPointer(root, "/bad~2esc", 1));
  return 0;
}
