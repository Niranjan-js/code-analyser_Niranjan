#include <json/json.h>
#include <json/diff_merge.h>
#include <cstdio>

#define TF_CHECK(cond) do { if (!(cond)) { std::fprintf(stderr, "FAILED: %s (line %d)\n", #cond, __LINE__); return 1; } } while (0)

int main() {
  Json::Value src;
  src["title"] = "old";
  src["meta"]["author"] = "bob";
  src["meta"]["drop"] = "gone";

  Json::Value target;
  target["title"] = "new";
  target["meta"]["author"] = "bob";
  target["added"] = 99;

  Json::Value patch = Json::computeMergePatch(src, target);
  TF_CHECK(patch["title"].asString() == "new");
  TF_CHECK(patch["meta"].isMember("drop") && patch["meta"]["drop"].isNull());
  TF_CHECK(!patch["meta"].isMember("author"));
  TF_CHECK(patch["added"].asInt() == 99);

  Json::Value applied = src;
  Json::applyMergePatch(applied, patch);
  TF_CHECK(applied == target);

  Json::applyMergePatch(applied, Json::Value(42));
  TF_CHECK(applied.asInt() == 42);
  return 0;
}
