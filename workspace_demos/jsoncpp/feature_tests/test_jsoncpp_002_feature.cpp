#include <json/json.h>
#include <json/canonical_writer.h>
#include <cstdio>

#define TF_CHECK(cond) do { if (!(cond)) { std::fprintf(stderr, "FAILED: %s (line %d)\n", #cond, __LINE__); return 1; } } while (0)

int main() {
  Json::Value a;
  a["z"] = 1;
  a["a"]["d"] = true;
  a["a"]["b"] = "line\nbreak";

  Json::Value b;
  b["a"]["b"] = "line\nbreak";
  b["a"]["d"] = true;
  b["z"] = 1;

  Json::CanonicalWriter cw;
  TF_CHECK(!cw.uppercaseHex());
  TF_CHECK(Json::writeCanonical(a) == Json::writeCanonical(b));
  TF_CHECK(Json::writeCanonical(a) == "{\"a\":{\"b\":\"line\\nbreak\",\"d\":true},\"z\":1}");

  Json::CanonicalWriter cwHex(true);
  TF_CHECK(cwHex.uppercaseHex());
  TF_CHECK(cwHex.write(Json::Value(std::string(1, static_cast<char>(0x1f)))) == "\"\\u001F\"");
  TF_CHECK(cw.write(Json::Value(std::string(1, static_cast<char>(0x1f)))) == "\"\\u001f\"");

  Json::Value arr(Json::arrayValue);
  arr.append(Json::Value::nullSingleton());
  arr.append(false);
  TF_CHECK(Json::writeCanonical(arr) == "[null,false]");
  return 0;
}
