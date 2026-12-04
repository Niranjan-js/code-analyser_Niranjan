#include <json/json.h>
#include <json/validator.h>
#include <cstdio>

#define TF_CHECK(cond) do { if (!(cond)) { std::fprintf(stderr, "FAILED: %s (line %d)\n", #cond, __LINE__); return 1; } } while (0)

int main() {
  std::vector<Json::SchemaFieldRule> rules = {
      {"host", Json::stringValue, true},
      {"port", Json::intValue, true},
      {"ratio", Json::realValue, false},
  };

  Json::Value good;
  good["host"] = "localhost";
  good["port"] = 8000;
  good["ratio"] = 2;
  TF_CHECK(Json::JsonShapeValidator::validate(good, rules, true).empty());

  Json::Value bad;
  bad["port"] = "not-int";
  bad["extra"] = 1;
  auto errs = Json::JsonShapeValidator::validate(bad, rules, true);
  TF_CHECK(errs.size() == 3);

  auto nonObjErrs = Json::JsonShapeValidator::validate(Json::Value(123), rules, false);
  TF_CHECK(nonObjErrs.size() == 1);
  return 0;
}
