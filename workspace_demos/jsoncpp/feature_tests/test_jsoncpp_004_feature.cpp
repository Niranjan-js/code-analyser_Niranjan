#include <json/json.h>
#include <json/flatten.h>
#include <cstdio>

#define TF_CHECK(cond) do { if (!(cond)) { std::fprintf(stderr, "FAILED: %s (line %d)\n", #cond, __LINE__); return 1; } } while (0)

int main() {
  Json::Value root;
  root["cfg"]["port"] = 8080;
  root["items"][0]["id"] = "x1";
  root["items"][1]["id"] = "x2";
  root["emptyObj"] = Json::Value(Json::objectValue);
  root["emptyArr"] = Json::Value(Json::arrayValue);

  std::map<Json::String, Json::Value> flat = Json::flattenJson(root);
  TF_CHECK(flat.at("cfg.port").asInt() == 8080);
  TF_CHECK(flat.at("items[0].id").asString() == "x1");
  TF_CHECK(flat.at("items[1].id").asString() == "x2");
  TF_CHECK(flat.at("emptyObj").isObject());
  TF_CHECK(flat.at("emptyArr").isArray());
  TF_CHECK(Json::flattenJson(Json::Value(Json::objectValue)).empty());
  TF_CHECK(Json::countJsonLeaves(root) == 5);
  return 0;
}
